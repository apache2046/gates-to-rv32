"""把几方的网表都做成版图，再比一遍：同一份布局布线脚本，摆放和布线全由工具做。

    python3 layout.py run NAME [J [哪几方…]]   每一方挑几份网表，每份用好几种设置（几十次布局布线，J 个进程；要 LibreLane）
    python3 layout.py show NAME           成绩单：每个时间以内，每一方最小的一块
    python3 layout.py check NAME          最好的那几块再做 DRC、LVS，换到慢的和快的工艺角再量一次

NAME：sbox crc32 tick。面积是整块的（单元加上填不满的空），延迟算上了提取出来的连线。功耗要算毛刺，另外量，见 glitch.py。
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import compare as K  # noqa: E402
import judge as J  # noqa: E402
import pnr  # noqa: E402
import toolside as T  # noqa: E402

# 名字: (网表没有连线时的延迟在这个范围里的才拿来做, 比哪几个时间, 前沿上隔开取几份网表, 填充率从松到紧, 从第几档开始, 给工具的时间目标是网表延迟的几倍)
PLAN = {"sbox": ((1000, 2600), (1400, 1600, 1800, 2000, 2400, 3000), 4, (0.3, 0.4, 0.5, 0.62, 0.74, 0.86), 3, (1.3,)),
        "crc32": ((1000, 2600), (1650, 1800, 2000, 2400, 3000), 4, (0.3, 0.4, 0.5, 0.62, 0.74, 0.86), 3, (1.3,)),
        "tick": ((600, 1600), (1000, 1200, 1500, 2000), 4, (0.62, 0.74, 0.86), 0, (1.15, 1.5))}
LOOK = {"sbox": 2000, "crc32": 1650, "tick": 1500}           # 画出来、做 DRC 和 LVS 的，是这个时间以内最好的几块
HOPELESS = 1500                                             # 布线器来回三遍以后还有这么多处短路，这一档就不等了；布得通的，多半十遍以内到零
SIDES = {"tool_old": "原来的写法，工具综合", "pol_old": "原来的写法，打磨过的网表", "tool_new": "换过的结构写成 RTL，工具综合", "pol_new": "换过的结构，打磨过的网表"}
SHORT = {"tool_old": "原来的写法→工具", "pol_old": "…→打磨", "tool_new": "换过的结构→工具", "pol_new": "…→打磨"}


SLOWER = {"sbox": (1.15, 1.3, 1.6), "crc32": (1.15, 1.3), "tick": (1.15, 1.3)}          # 加上连线以后，延迟大约是原来的几倍。照表做的 S 盒线最多，慢得也最多


def nets(name: str) -> list[tuple[str, str, dict, float]]:
    """拿哪几份网表去做版图：(哪一方, "面积@延迟", 网表, 没有连线时的延迟)。"""
    title, top, old, new, _, _ = K.STORIES[name]
    out = []
    for side, files in (("tool_old", old), ("tool_new", new)):
        rows = [r for f in files.values() for r in T.sweep(f, K.R + f + ".sv", top, params={"N": K.N} if name == "tick" and "lfsr" not in f else None)]
        out += [(side, r) for r in pick(name, rows)]
    if name == "crc32":                                     # 只有这一个，原来的写法打磨以后小了很多，要知道布线以后还剩多少
        out += [("pol_old", r) for r in pick(name, K.load(name)["old"])]
    out += [("pol_new", r) for r in pick(name, K.load(name)["new"])]
    return [(side, f"{r['area']:.0f}@{r['delay']:.0f}", {**r["net"], "top": top}, r["delay"]) for side, r in out]


def pick(name: str, rows: list[dict]) -> list[dict]:
    """帕累托前沿上隔开取几份；再给每个时间限制各挑几份：没有连线时快出 SLOWER 那么多的里面，最小的那份。"""
    (lo, hi), times, most = PLAN[name][:3]
    f = [r for r in J.front(rows) if lo <= r["delay"] <= hi]
    some = f if len(f) <= most else [f[round(i * (len(f) - 1) / (most - 1))] for i in range(most)]
    some += [r for t in times for k in SLOWER[name] for r in [K.at(rows, t / k)] if r]
    return list({(round(r["area"]), round(r["delay"])): r for r in some}.values())


# 共用的脚本里有一步 improve_placement：把单元往一起拉，线会短；可是它不看挤不挤，线多的电路被它拉成一团，就布不通。
# 所以试两种：照原样；去掉这一步，摆的时候让工具看着布线的拥挤程度，把挤的地方撑开。
WAYS = {"pull": {}, "spread": {"improve": False, "routable": True}}


def one(case: dict) -> dict:
    try:
        r = pnr.run({**case, "iters": 2, "limit": 1200})
        if 0 < r.get("drc", 0) <= HOPELESS:
            r = pnr.run({**case, "iters": 64, "limit": 7200})
    except subprocess.TimeoutExpired:
        r = {"name": case["name"], "error": "时间到了，还没有布完线"}
    print(pnr.line(r), file=sys.stderr, flush=True)
    return {**{k: v for k, v in case.items() if k != "net"}, **r}


def climb(job: tuple[dict, tuple, int]) -> list[dict]:
    """同一份网表、同一组设置，从中间一档开始：布得通就往紧里走，直到布不通；布不通就从最松的一档走起，直到布不通。"""
    case, steps, k = job
    os.nice(5)
    todo = lambda u: one({**case, "util": u, "name": f"{case['name']}_u{u:g}"})             # noqa: E731
    clean = lambda r: not r.get("drc", 1)                                                    # noqa: E731
    out = [todo(steps[k])]
    for u in steps[k + 1:] if clean(out[0]) else steps[:k]:
        out.append(todo(u))
        if not clean(out[-1]):
            break
    return out


def hopeful(name: str, rows: list[dict], side: str, m: dict, d: float) -> list[float]:
    """哪几档填充率还值得试。整块多大，摆之前就知道；延迟只会比没有连线时长。这一方在每个时间以内都已经有不比它大的，就不用做了。"""
    times = [t for t in PLAN[name][1] if t >= d]
    size = lambda u: C.area(m) / u                                                           # noqa: E731
    return [u for u in PLAN[name][3] if not all((r := best(rows, side, t)) and r["core"] <= size(u) for t in times)]


def run(name: str, jobs: int, only: list[str]) -> None:
    f = HERE / f"data/layout_{name}.json"
    d0 = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"nets": {}, "tried": {}, "rows": []}
    todo = [n for n in nets(name) if n[0] in only and n[1] not in d0["nets"].get(n[0], [])]                    # 做过的不再做；想重来，先删掉那份 JSON
    with cf.ProcessPoolExecutor(jobs) as ex:
        for side, tag, m, d in sorted(todo, key=lambda n: C.area(n[2])):
            steps = hopeful(name, d0["rows"], side, m, d)
            print(f"── {side} {tag}：填充率试 {steps}", file=sys.stderr, flush=True)
            first = PLAN[name][3][PLAN[name][4]]
            k = next((i for i, u in enumerate(steps) if u >= first), len(steps) - 1)
            base = f"structure_{name}_{side}_{tag.replace('@', '_')}"
            chains = [({"name": f"{base}_{way}_{rc}_{slower:g}", "side": side, "net": m, "rc": rc, "way": way, **option, "period": round(d * slower), "repair": True, "threads": 1,
                        **({"clock": "clk", "cts": None} if name == "tick" else {})}, steps, k)              # 十只触发器，用不着时钟树：几方都当成理想时钟
                      for way, option in WAYS.items() for rc in ("lef", "real") for slower in PLAN[name][5]] if steps else []
            rows = [r for c in ex.map(climb, chains) for r in c]
            d0["nets"].setdefault(side, []).append(tag)
            d0["tried"][side] = d0["tried"].get(side, 0) + len(rows)
            d0["rows"] += [{k: r[k] for k in ("name", "side", "util", "rc", "way", "period", "cells", "cell_area", "core", "delay", "power", "wire", "drc") if k in r} for r in rows if not r.get("drc", 1)]
            f.parent.mkdir(exist_ok=True)
            f.write_text(json.dumps(d0, indent=0) + "\n", encoding="utf-8")                  # 做完一份存一份，中途停下也不白做
    show(name)


def best(rows: list[dict], side: str, t: float) -> dict | None:
    fit = [r for r in rows if r["side"] == side and r["delay"] <= t and not r["drc"]]
    return min(fit, key=lambda r: (round(r["core"]), r["delay"])) if fit else None


def show(name: str) -> None:
    d = json.loads((HERE / f"data/layout_{name}.json").read_text(encoding="utf-8"))
    sides = [s for s in SIDES if any(r["side"] == s for r in d["rows"])]
    runs, bad = sum(d["tried"].values()), sum(d["tried"].values()) - len(d["rows"])
    print(f"{K.STORIES[name][0]}，布完线以后。{runs} 次布局布线，每一方取最好的" + (f"；{bad} 次没有做成，塞不下或者线布不通" if bad else ""))
    print("整块的面积 µm² @ 延迟 ps（— 做不到）")
    wide = lambda s: sum(2 if ord(c) > 0x2e80 else 1 for c in s)                             # noqa: E731
    print("  时间以内   " + "".join(SHORT[s] + " " * (17 - wide(SHORT[s])) for s in sides) + "末列比首列")
    for t in PLAN[name][1]:
        r = {s: best(d["rows"], s, t) for s in sides}
        if not any(r.values()):
            continue
        cell = "".join(f"{x['core']:>5.0f} @{x['delay']:<10.0f}" if x else f"{'—':>5}" + " " * 12 for x in r.values())
        a, b = r["tool_old"], r["pol_new"]
        print(f"  {t:>7}    {cell}{100 * (b['core'] / a['core'] - 1):+.0f}%" if a and b else f"  {t:>7}    {cell}".rstrip())


def picture(name: str) -> None:
    """最好的几块里每个单元摆在哪里，存成很小的 JSON，网页照着画。"""
    d, out = json.loads((HERE / f"data/layout_{name}.json").read_text(encoding="utf-8")), {}
    for side in ("tool_old", "tool_new", "pol_new"):
        r = best(d["rows"], side, LOOK[name])
        if r and not (pnr.OUT / r["name"] / "out.def").exists():
            sys.exit(f"{r['name']} 的版图不在这台机器上，图没有重画")
        if r:
            text = (pnr.OUT / r["name"] / "out.def").read_text(encoding="utf-8")
            wid = pnr.widths()
            cells = [(c, int(x), int(y)) for c, x, y in re.findall(r"^\s*- \S+ (\S+) .*?(?:PLACED|FIXED) \( (-?\d+) (-?\d+) \)", text, re.M)]
            out[side] = {**{k: r[k] for k in ("core", "delay", "cells")}, "rects": [[c.split("__")[1], round(x / 1000 - pnr.EX, 2), round(y / 1000 - pnr.EDGE, 2), round(wid[c] * pnr.SITE, 2)] for c, x, y in cells if c in wid]}
    (HERE / f"data/pic_{name}.json").write_text(json.dumps(out) + "\n", encoding="utf-8")
    print({k: len(v["rects"]) for k, v in out.items()})


def check(name: str) -> int:
    import signoff
    d = json.loads((HERE / f"data/layout_{name}.json").read_text(encoding="utf-8"))
    t = LOOK[name]
    good = True
    print(f"{t} ps 以内最好的几块：")
    for side in SIDES:
        r = best(d["rows"], side, t)
        if not r:
            continue
        s = signoff.check(r["name"])
        ck = "clk" if name == "tick" else None
        slow = {c: J.sta_run(pnr.OUT / r["name"], "out.v", K.STORIES[name][1], "net.spef", corner=c, clock=ck)["delay"] for c in ("ss", "tt", "ff")}
        m = C.read(pnr.OUT / r["name"] / "out.v", K.STORIES[name][1])
        m["ports"] = {k: p for k, p in m["ports"].items() if k not in ("VPWR", "VGND")}           # 版图的网表多出两个电源脚
        ok = not C.faults(m) and K.STORIES[name][4](m)[0]                            # 布线时工具换过单元、插过缓冲器，功能要重新检查
        good &= not s["drc"] and bool(s["lvs"]) and ok
        print(f"{SIDES[side]}：单元占 {100 * r['cell_area'] / r['core']:.0f}%，线长 {r['wire'] / 1000:.1f} mm")
        print(f"    DRC {s['drc']} 处，LVS {'相同' if s['lvs'] else '不同'}，功能{'对' if ok else '不对'}；延迟 " + "，".join(f"{c} {v:.0f} ps" for c, v in slow.items()))
    print("PASS" if good else "FAIL")
    return 0 if good else 1


def main() -> int:
    a = sys.argv[1:]
    if len(a) < 2 or a[1] not in PLAN:
        sys.exit(__doc__)
    if a[0] == "run":
        run(a[1], int(a[2]) if len(a) > 2 else 2, a[3:] or list(SIDES))
        picture(a[1])
    elif a[0] == "picture":
        picture(a[1])
    elif a[0] == "check":
        return check(a[1])
    else:
        show(a[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
