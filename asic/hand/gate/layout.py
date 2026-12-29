"""布局布线以后再比一遍：工具的网表和手工的网表，由同一份 OpenROAD 脚本来摆、来布，再提取真实的连线。

    python3 layout.py adder            三方各拿几份调到不同快慢的网表，每份从松到紧一路试到布不通为止，全部结果写进 data/layout_adder.json
    python3 layout.py adder 1100       只布 1100 ps 的那几份；再加一个数（表里的第几方，从 0 数起）只布这一方；都跑完以后 python3 layout.py join adder
    python3 layout.py fine alu_core 1600  布得通和布不通的界线再找细一些，到两个百分点；然后也用 join 合起来
    python3 layout.py show adder       每一方没有被自己人比下去的结果
    python3 layout.py sign adder       每一方最小的一份做签核：设计规则、版图和网表一致、布完线的网表和 RTL 等价
    python3 layout.py picture alu_core 每一方最小的一份里，单元各摆在哪里，记进 data/place_….json，网页上的图就是它

每份网表先照“每根线大约多重”（WIRE）重新调一遍大小号，再交给布局工具。同一份网表布好几次：
    填充率从中间开始，布得通就一级一级收紧，走到第一次布不通为止；一上来就布不通，就一级一级放松，走到第一次布通为止（八成五以上用 tight，不许工具把单元撑开）；
    布线先返工 8 遍。还有 300 处以上规则没过的，再多遍也没有用，放弃；剩得少的接着返工，最多 40 遍，要一处不剩才算布通；
    工具可以再换大小号、插缓冲器（repair），连线估值有两种（rc）：LEF 里的值偏小一半，OpenROAD 的作者给这个库配的值接近提取的结果；也可以让它原样不动；
    单元可以尽量往一起拉（improve），也可以哪里线多就在哪里撑开（routable）。前一种线短，后一种布得通。
哪一种都不总是最好，所以都试，每一方取自己最好的。工具有好几种写法时，见 worth。
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import bench as B  # noqa: E402
import cellnet as C  # noqa: E402
import compare as K  # noqa: E402
import pnr  # noqa: E402
import tune as T  # noqa: E402

DATA = HERE / "data"
WIRE = (0.3, 0.9)                                    # 每根线 0.3 fF，每接一个输入再加 0.9 fF：wirecap.py 从三份布好线的 32 位加法器里拟合出来的
PLAN = {                                             # 每一块取哪几个目标延迟的网表，试哪些填充率
    "adder": {"at": (1100, 2000, 6000), "util": (0.54, 0.62, 0.70, 0.78, 0.86, 0.93), "start": 2},
    "shift": {"at": (1200, 1500), "util": (0.38, 0.46, 0.54, 0.62, 0.70, 0.78, 0.86, 0.93), "start": 4, "ways": ("lef_open", "asis_open"), "near": 1.015},      # 横穿的线多，布一次要几分钟到十几分钟：每一方只试两种布法，工具的几方差不到 2%，只布最小的
    "lt": {"at": (700, 1000), "util": (0.38, 0.46, 0.54, 0.62, 0.70, 0.78, 0.86, 0.93), "start": 4},
    "branch": {"at": (1200,), "util": (0.38, 0.46, 0.54, 0.62, 0.70, 0.78, 0.86, 0.93), "start": 4},
    "alu_core": {"at": (1600,), "plain": True, "util": (0.38, 0.46, 0.54, 0.62, 0.70, 0.78, 0.86, 0.93), "start": 3, "sdc": "set_input_delay -1.1 -clock c [get_ports {op[*]}]"},      # 操作码早到 1.1 ns
}


def net_of(block: str, side: int, target: int) -> Path:
    sides = list(dict.fromkeys(r["side"] for r in json.loads((DATA / f"{block}.json").read_text(encoding="utf-8"))["rows"]))
    return (HERE / "nets" / f"{block}_hand_{target}.v") if sides[side] == "手工" else HERE / "build" / "best" / f"{block}_tool{side}_{target}.v"


def worth(block: str, side: str, at: int) -> bool:
    """布哪几方：手工的，和工具里单元面积比最好的一份大不到一成二的（PLAN 里的 near 可以另定）。ALU 另外布课程的 RTL，给人看差多少。"""
    every = json.loads((DATA / f"{block}.json").read_text(encoding="utf-8"))["rows"]
    rows = {r["side"]: r["area"] for r in every if r["target"] == at}
    return side == "手工" or side in rows and (rows[side] <= PLAN[block].get("near", 1.12) * min(a for s, a in rows.items() if s != "手工") or PLAN[block].get("plain") and side == every[0]["side"])


def tag(block: str, k: int, at: int, side: str) -> str:
    """布局的目录名。第几方会随着表里多一方少一方而变，手工的固定叫 hand。"""
    return f"hg_{block}_{'hand' if side == '手工' else k}_{at}"


# 名字: 连线估值（None：网表原样不动，不换大小号也不插缓冲器），往一起拉，哪里线多就撑开
WAYS = {"real_open": ("real", False, True), "lef_open": ("lef", False, True), "asis_open": (None, False, True), "real": ("real", True, False)}


def ways(block: str) -> tuple:
    return PLAN[block].get("ways", tuple(WAYS))


def lay(name: str, m: dict, u: float, period: int, way: str, who: dict, sdc: str) -> dict:
    """布一次。"""
    rc, improve, routable = WAYS[way]
    case = {"name": f"{name}_u{round(100 * u)}_{way}", "net": m, "util": u, "period": period, "rc": rc or "lef", "repair": rc is not None, "tight": u > 0.85,
            "improve": improve, "routable": routable, "sdc": sdc, "threads": 2, "limit": 3000}
    try:
        r = pnr.run({**case, "iters": 8})
        if "error" not in r and 0 < r["drc"] <= 300:
            r = pnr.run({**case, "iters": 40})
    except Exception as e:                                                  # noqa: BLE001
        r = {"name": case["name"], "error": repr(e)[:200]}
    return {**r, **who, "util_asked": u, "period": period, "way": way}


def good(r: dict) -> bool:
    return "error" not in r and not r["drc"]


def halve(a) -> list[dict]:
    """已经知道 low 布得通、high 布不通：在中间再试，直到两头只差两个百分点。"""
    os.nice(10)
    name, m, low, high, *rest = a
    out = []
    while high - low > 0.0201:
        out.append(lay(name, m, round((low + high) / 2 + 1e-6, 2), *rest))
        low, high = (out[-1]["util_asked"], high) if good(out[-1]) else (low, out[-1]["util_asked"])
    return out


def climb(a) -> list[dict]:
    """一份网表、一种布法。中间那一级布得通就往紧走，布不通就往松走，结果一翻转就停。"""
    os.nice(10)
    name, m, utils, start, *rest = a
    out, k = [lay(name, m, utils[start], *rest)], start
    up = good(out[0])
    while 0 <= (k := k + (1 if up else -1)) < len(utils):
        out.append(lay(name, m, utils[k], *rest))
        if good(out[-1]) != up:
            break
    return out


def ready(block: str, k: int, at: int) -> dict | None:
    """这一方在这个目标延迟上的赢家，照布线以后每根线大约多重再调一遍大小号。算上线以后同样的电路要慢一些，所以目标放宽一成半。"""
    m = C.read(net_of(block, k, at), K.BLOCKS[block]["top"])
    goal, early = 1.15 * at, {"arrive": K.BLOCKS[block]["arrive"](m)} if "arrive" in K.BLOCKS[block] else {}
    rows = T.tune(m, [goal, 1.1 * goal, 1.3 * goal], moves=K.BLOCKS[block]["moves"] / 2, wire=WIRE, **early)
    return rows[0]["net"] if rows else None


def fine(block: str, at: int, lone: int = -1) -> None:
    """一级一级走，每级差七八个百分点，和各方的差距一样宽。这里把界线找细：每一方离自己最好成绩一成以内的布法，都在布得通和布不通之间对半试，直到只差两个百分点。"""
    parts = [DATA / f"layout_{block}.json"] if (DATA / f"layout_{block}.json").exists() else sorted(DATA.glob(f"layout_{block}_{at}*.json"))
    rows = [r for p in parts for r in json.loads(p.read_text(encoding="utf-8")) if r["at"] == at]
    sides = list(dict.fromkeys(r["side"] for r in json.loads((DATA / f"{block}.json").read_text(encoding="utf-8"))["rows"]))
    jobs, t0 = [], time.time()
    for k, side in enumerate(sides):
        mine = [r for r in rows if r["side"] == side]
        if lone not in (-1, k) or not any(map(good, mine)):
            continue
        best, m = min(r["core"] for r in mine if good(r)), ready(block, k, at)
        for way in ways(block):
            ok = [r for r in mine if r["way"] == way and good(r)]
            if not ok or min(r["core"] for r in ok) > 1.1 * best:
                continue
            low = max(r["util_asked"] for r in ok)
            high = min([r["util_asked"] for r in mine if r["way"] == way and r["util_asked"] > low], default=0.99)
            print(f"{side}，{way}：{100 * low:.0f}% 布得通，{100 * high:.0f}% {'没有试过' if high == 0.99 else '布不通'}", flush=True)
            jobs.append((tag(block, k, at, side), m, low, high, round(1.2 * at), way, {"side": side, "at": at}, PLAN[block].get("sdc", "")))
    if not jobs:
        sys.exit(f"没有可以找细的：{', '.join(p.name for p in parts) or '一份布局的结果也没有'} 里没有 {at} ps 布得通的")
    out = []
    for got in B.work(halve, jobs):
        for r in got:
            out.append({k: v for k, v in r.items() if k != "layers"})
            print(pnr.line(r), f"  {time.time() - t0:.0f} 秒", flush=True)
        if out:                                             # 再跑一遍、已经没有可试的了，别把上一遍的结果冲掉
            (DATA / f"layout_{block}_{at}_fine{lone if lone >= 0 else ''}.json").write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")


def sweep(block: str, only: int = 0, lone: int = -1) -> None:
    """only：只布这一个目标延迟；lone：只布表里的第几方。结果另存一份，最后用 join 合起来（可以在几台机器上分头跑）。"""
    plan, t0 = PLAN[block], time.time()
    sides = list(dict.fromkeys(r["side"] for r in json.loads((DATA / f"{block}.json").read_text(encoding="utf-8"))["rows"]))
    odd = set(plan["at"]) - set(K.BLOCKS[block]["targets"])
    if odd:
        sys.exit(f"PLAN 里的目标 {sorted(odd)} 不在 compare.py 的 targets 里，没有这样的网表")
    jobs = []
    for k, side in enumerate(sides):
        if lone not in (-1, k):
            continue
        for at in [only] if only else plan["at"]:
            if not net_of(block, k, at).exists() or not worth(block, side, at) or not (m := ready(block, k, at)):
                continue
            for way in ways(block):
                jobs.append((tag(block, k, at, side), m, plan["util"], plan["start"], round(1.2 * at), way, {"side": side, "at": at}, plan.get("sdc", "")))
    print(f"{len(jobs)} 份网表和布法，每份从 {100 * plan['util'][plan['start']]:.0f}% 开始", flush=True)
    save = DATA / f"layout_{block}{f'_{only}' if only else ''}{f'_{lone}' if lone >= 0 else ''}.json"
    out = []
    for got in B.work(climb, jobs):
        for r in got:
            out.append({k: v for k, v in r.items() if k != "layers"})
            print(pnr.line(r), f"  {time.time() - t0:.0f} 秒", flush=True)
        save.write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    if not only:
        show(block)


def join(block: str) -> None:
    """把分头跑的几份合成一份，次序照 compare.py 的表。"""
    parts = sorted(DATA.glob(f"layout_{block}_[0-9]*.json"))
    rows = [r for p in [DATA / f"layout_{block}.json", *parts] if p.exists() for r in json.loads(p.read_text(encoding="utf-8"))]
    sides = list(dict.fromkeys(r["side"] for r in json.loads((DATA / f"{block}.json").read_text(encoding="utf-8"))["rows"]))
    want = {(s, at, way) for k, s in enumerate(sides) for at in PLAN[block]["at"] for way in ways(block) if net_of(block, k, at).exists() and worth(block, s, at)}
    miss = want - {(r["side"], r["at"], r["way"]) for r in rows}
    if miss:
        sys.exit(f"还缺 {len(miss)} 份，例如 {sorted(miss)[:3]}")
    rows = list({(r["side"], r["at"], r["way"], r["util_asked"]): r for r in rows}.values())
    rows.sort(key=lambda r: (sides.index(r["side"]), r["at"], list(WAYS).index(r["way"]), r["util_asked"]))
    (DATA / f"layout_{block}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    for p in parts:
        p.unlink()
    show(block)


def clean(block: str) -> tuple[list[dict], dict[str, list[dict]]]:
    rows = json.loads((DATA / f"layout_{block}.json").read_text(encoding="utf-8"))
    good = [r for r in rows if "error" not in r and r["drc"] == 0]
    return rows, {s: sorted([r for r in good if r["side"] == s and not any(q["side"] == s and q["core"] <= r["core"] and q["delay"] <= r["delay"] and q is not r for q in good)], key=lambda r: r["delay"])
                  for s in dict.fromkeys(r["side"] for r in rows)}


def show(block: str) -> None:
    rows, front = clean(block)
    bad = sum("error" in r for r in rows), sum("error" not in r and r["drc"] > 0 for r in rows)
    print(f"{len(rows)} 次，{bad[0]} 次摆不下，{bad[1]} 次布完线还有规则没过；下面是每一方剩下的里面没有被自己人比下去的")
    for s, f in front.items():
        print(f"\n{s}（{sum(r['side'] == s for r in rows)} 次）\n{'延迟 ps':>8}{'核心面积 µm²':>12}{'单元 µm²':>9}{'填充':>6}{'功耗 µW':>9}{'线长 µm':>9}")
        for r in f:
            print(f"{r['delay']:>9.0f}{r['core']:>13.0f}{r['cell_area']:>12.0f}{100 * r['util']:>7.0f}%{r['power']:>10.1f}{r['wire']:>11.0f}")


def routed(name: str, top: str) -> dict:
    """布完线的网表，去掉电源和地两个端口：RTL 里没有它们，接得对不对由“版图和网表一致”那一项查。"""
    m = C.read(pnr.OUT / name / "out.v", top)
    return {**m, "ports": {k: p for k, p in m["ports"].items() if k not in ("VPWR", "VGND")}}


def sign(block: str) -> None:
    """每一方最小的一份：两套设计规则检查（Magic 和 KLayout），版图和网表一致，布完线的网表（工具可能换过大小号、插过缓冲器）再和 RTL 证明一遍。"""
    import judge as J
    import signoff
    b, out, bad = K.BLOCKS[block], {}, 0
    for s, f in clean(block)[1].items():
        if not f:
            continue
        r = min(f, key=lambda r: r["core"])
        q = signoff.check(r["name"])
        same = J.prove(routed(r["name"], b["top"]), K.rtl_of(b), b["top"])[0]
        ok = q["drc"] == 0 and q["lvs"] and same
        bad += not ok
        out[s] = {"name": r["name"], "drc": q["drc"], "lvs": q["lvs"], "same": same, "devices": q["devices"]}
        print(f"{'PASS' if ok else 'FAIL'}  {s}：{r['core']:.0f} µm²，规则没过的 {q['drc']} 处，版图和网表{'一致' if q['lvs'] else '不一致'}，布完线的网表和 RTL {'等价' if same else '不等价'}", flush=True)
    (DATA / f"sign_{block}.json").write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    sys.exit(bool(bad))

def family(short: str) -> int:
    """画图用的分类：o22ai、异或、与非或非、其他复合门、反相器和缓冲器。"""
    if short.startswith("o22ai"):
        return 0
    if short.startswith(("xor", "xnor")):
        return 1
    if short.startswith(("nand", "nor")):
        return 2
    return 4 if short.startswith(("inv", "buf", "clk")) else 3


def picture(block: str) -> None:
    """单元的位置从布好线的 DEF 里读。单位：格（0.46 µm）和行（2.72 µm）。"""
    import re
    wid, out = pnr.widths(), {}
    for s, f in clean(block)[1].items():
        r = min(f, key=lambda r: r["core"])
        text = (pnr.OUT / r["name"] / "out.def").read_text(encoding="utf-8")
        cells = []
        for t, x, y in re.findall(r"^\s*- \S+ (sky130_fd_sc_hd__\w+).*?\( (-?\d+) (-?\d+) \)", text, re.M):
            short = t.split("__")[1]
            if not short.startswith(("fill", "tapvpwrvgnd", "decap")):
                cells.append([round((int(x) / 1000 - pnr.EX) / pnr.SITE), round((int(y) / 1000 - pnr.EDGE) / pnr.ROW), wid[t], family(short)])
        out[s] = {k: r[k] for k in ("core", "delay", "util", "width", "height", "wire")} | {"cells": cells}
        print(f"{s}：{len(cells)} 个单元，{r['core']:.0f} µm²，{r['delay']:.0f} ps")
    (DATA / f"place_{block}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    a = sys.argv[1:]
    what = {"show": show, "sign": sign, "picture": picture, "join": join}.get(a[0] if a else "", None)
    if len(a) == 2 and what and a[1] in PLAN:
        what(a[1])
    elif len(a) in (3, 4) and a[0] == "fine" and a[1] in PLAN and all(x.isdigit() for x in a[2:]):
        fine(a[1], *map(int, a[2:]))
    elif len(a) in (1, 2, 3) and a[0] in PLAN and all(x.isdigit() for x in a[1:]) and (len(a) == 1 or int(a[1]) in PLAN[a[0]]["at"]):
        sweep(a[0], *map(int, a[1:]))
    else:
        sys.exit(__doc__)
