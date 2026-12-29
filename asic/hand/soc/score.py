"""成绩单：做完的版图各有多大、多快、多费电，哪一块占多少。数都存在 data/ 里，是 collect 从 build/flow/ 收来的。

    python3 score.py                  做完并且查过的版图，一行一个
    python3 score.py corners 名字     九个 corner 各剩多少，边沿超过 0.75、1.2、1.5 ns 的脚各几只
    python3 score.py where 甲 [乙]    面积花在哪里
    python3 score.py wires 甲 [乙]    线花在哪里：同一份网表，寄存器堆由工具摆和照坐标钉死，差在哪几种线上
    python3 score.py steps            一刀一刀，每一刀单独省多少
    python3 score.py front            工具这一边试过的设置，和它做得到的边界
    python3 score.py lost             没有做成、没有省到的
收结果（要有 build/flow/ 里的版图）：
    python3 score.py collect 名字 build里的名字 [说明]
    python3 score.py collect_flow 名字 设置 [说明]           LibreLane 完整跑的（tool.py full）
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
D = HERE / "data"
PART = {"regs": "寄存器堆的存储", "read": "寄存器堆的读出", "pipe": "PC、流水线寄存器", "csr": "CSR、计数器", "alu": "ALU", "logic": "其余的逻辑", "clk": "时钟树", "extra": "修时序加的单元", "tap": "井抽头"}


def table(rows: list[list[str]], left: int = 1, gap: str = "  ") -> None:
    """对齐了打印：中文字占两格。前 left 列靠左，其余靠右。"""
    import unicodedata
    wide = lambda s: sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)                              # noqa: E731
    w = [max(wide(r[i]) for r in rows) for i in range(len(rows[0]))]
    for r in rows:
        print(gap.join(x + " " * (w[i] - wide(x)) if i < left else " " * (w[i] - wide(x)) + x for i, x in enumerate(r)).rstrip())


def load(name: str) -> dict:
    f = D / f"{name}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def save(name: str, d) -> None:
    D.mkdir(exist_ok=True)
    (D / f"{name}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


WIRE = {"strobe": "写脉冲", "wdata": "写数据", "store": "存的值，到读口第一级", "select": "读口的选择线", "read": "读口里面", "rest": "寄存器堆以外"}


def wires(lay) -> dict[str, list[int]]:
    """线按它是干什么的分开，各有几根、一共多长，µm。看接在寄存器堆哪一只脚上，工具插进去的缓冲器也就跟着归了类。
    长度是布完线以后真的走了多长。不用引脚外框的半周长：脚多的线，半周长会少算一半还不止，而选择线正好每根几十只脚。"""
    import pnr
    d, out = lay.d, {k: [0, 0.0] for k in WIRE}
    long = {k.replace("\\", ""): v for k, v in pnr.wires(lay.dir)[0].items()}
    for name, n in d.nets.items():
        pins = [(i, q) for i, q in n.pins if i in d.insts]
        rf = [(i.rsplit(".rf.", 1)[1], q) for i, q in pins if ".rf." in i]
        cell = [(i, q) for i, q in rf if re.match(r"[nq]_w", i)]
        k = "strobe" if any(q == "A2" for _, q in cell) else "wdata" if any(q == "A1" for _, q in cell) else "store" if cell \
            else "select" if any(i.startswith("r1_") and q != "Y" for i, q in rf) else "read" if any(i.startswith(("r1_", "r2_")) for i, _ in rf) else "rest"
        out[k][0] += 1
        out[k][1] += long.pop(name.replace("\\", ""), 0.0)
    if long:                                                   # 名字里带反斜杠的线最容易漏：一根也不许剩下
        raise RuntimeError(f"{len(long)} 根线没有归类，例如 {next(iter(long))}")
    return {k: [a, round(b)] for k, (a, b) in out.items()}


def slews(d: Path) -> dict[str, list[int]]:
    """每个 corner 里，边沿慢过 0.75、1.2、1.5 ns 的脚各有几只。0.75 是流程自己定的，1.5 是库里写的上限。"""
    out = {}
    for f in sorted(d.glob("sta_*_*.log")):
        t = f.read_text(encoding="utf-8", errors="replace").split("=== slew")[1].split("=== skew")[0].split("max capacitance")[0].split("max fanout")[0]
        v = [float(x) for x in re.findall(r"^\S+/\S+\s+[\d.]+\s+([\d.]+)\s+-[\d.]+ \(VIOLATED\)", t, re.M)]
        out[f.stem[4:]] = [sum(x > k for x in v) for k in (0.75, 1.2, 1.5)]
    return out


def caps(d: Path) -> int:
    """输出带的电容超过上限的单元有几个，九个 corner 里最多的一次。上限是库里写的和流程自己的 0.2 pF 里小的那个。"""
    n = 0
    for f in d.glob("sta_*_*.log"):
        t = f.read_text(encoding="utf-8", errors="replace").split("=== slew")[1].split("=== skew")[0]
        t = t.split("max capacitance")[1].split("max fanout")[0] if "max capacitance" in t else ""
        n = max(n, len(re.findall(r"\(VIOLATED\)", t)))
    return n


def milliwatts(name: str) -> dict:
    """功耗量两遍：带着单元和线的延迟仿真，毛刺也数进去，这是写进表里的数；再量一遍没有延迟的，差多少就是毛刺。"""
    import power
    real, quiet = power.measure(name, sdf=True), power.measure(name)
    return {"mw": {k: round(v, 3) for k, v in real["real"].items() if k in ("clock", "sequential", "combinational", "total")}, "mw_quiet": round(quiet["real"]["total"], 3), "mw_default": round(quiet["default"]["total"], 3)}


def collect(key: str, name: str, label: str = "") -> dict:
    sys.path[:0] = [str(HERE), str(ROOT / "asic/hand/lib"), str(ROOT / "asic/power")]
    import flow as F
    import pictures
    d = F.OUT / name
    r = json.loads((d / "route.json").read_text(encoding="utf-8"))
    case = json.loads((d / "case.json").read_text(encoding="utf-8"))
    lay = pictures.Lay(name)
    part: dict[str, list] = {}
    for x0, y0, x1, y1, p in lay.cells:
        q = part.setdefault(p, [0, 0.0])
        q[0] += 1
        q[1] += (x1 - x0) * (y1 - y0)
    part["tap"] = [len(lay.taps), sum(lay.taps)]
    soc = case.get("top") == "soc_top"
    row = {"label": label or name, "from": name, "period": r["period"], "cells": r["count"]["cells"], "area": r["count"]["area"], "core": round(r["core"]), "die": [round(lay.w, 2), round(lay.h, 2)], "wire": r["wire"], "vias": r["vias"],
           "corners": {k: [round(v["setup"], 3), round(v["hold"], 3)] for k, v in r["corners"].items()}, "slews": slews(d), "caps": caps(d), "checks": {"router": r["route_drc"], "antenna": r["antenna"], "drc": r.get("magic_drc"), "lvs": r.get("lvs")},
           "parts": {k: [n, round(a)] for k, (n, a) in part.items()}}
    if any(".rf.n_w" in i for i in lay.d.insts):
        row["wires"] = wires(lay)
    if not soc:
        row |= milliwatts(name)
    db = load("layouts")
    db[key] = {**db.get(key, {}), **row}
    save("layouts", db)
    if lay.hand:                                               # 手工的那几份，网表也留下：读者不用重做版图，就能证明它没有做错
        (D / "nets").mkdir(exist_ok=True)
        for a, b in ((F.OUT / f"{name}_gpl/from.v", f"{key}.from.v.gz"), (d / "out.v", f"{key}.v.gz")):
            (D / "nets" / b).write_bytes(gzip.compress(a.read_bytes(), 9, mtime=0))
        import pickle
        c = pickle.loads((F.OUT / f"{name}.pickle").read_bytes())                            # 摆在哪里也留下：core.py shuffle 用
        w = {"rows": c.rows, "sites": c.sites, "blocked": c.blocked, "pins": c.pins, "at": {i: [*v, int(i in c.fixed)] for i, v in sorted(c.at.items())}}
        (D / "nets" / f"{key}.at.json.gz").write_bytes(gzip.compress(json.dumps(w, separators=(",", ":")).encode(), 9, mtime=0))
    return db[key]


def collect_flow(key: str, tag: str, label: str, sdc: str = "") -> dict:
    """LibreLane 完整跑出来的一份（tool.py full）。九个 corner、检查都是它自己报的，功耗用同一个程序重新量。"""
    sys.path[:0] = [str(HERE), str(ROOT / "asic/hand/lib"), str(ROOT / "asic/power")]
    import pictures
    r = json.loads((HERE / "results.json").read_text(encoding="utf-8"))[tag]["final"]
    lay = pictures.Lay(str(HERE / "build/core" / tag / "final/def/rv32_top.def"))
    part: dict[str, list] = {"tap": [len(lay.taps), sum(lay.taps)]}
    for x0, y0, x1, y1, p in lay.cells:
        q = part.setdefault(p, [0, 0.0])
        q[0] += 1
        q[1] += (x1 - x0) * (y1 - y0)
    import flow as F
    src, d = HERE / "build/core" / tag / "final", F.OUT / f"flow_{tag}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "out.v").write_bytes((src / "nl/rv32_top.nl.v").read_bytes())
    for w in ("nom", "min", "max"):
        (d / f"{w}.spef").write_bytes((src / f"spef/{w}/rv32_top.{w}.spef").read_bytes())
    case = {"name": f"flow_{tag}", "period": r["period"], "sdc": sdc}
    (d / "core.sdc").write_text(F.sdc(case), encoding="utf-8")
    own = F.timing(d, case)                                    # 用这边的尺子重新量一遍九个 corner，和它自己报的对一对
    for k, v in r["corners"].items():
        q = own["_".join(k.split("_")[:2])]
        if abs(q["setup"] - v[0]) > 0.02 or abs(q["hold"] - v[1]) > 0.02:
            print(f"注意：{k} 两边量得不一样：setup {v[0]:.3f} / {q['setup']:.3f}，hold {v[1]:.3f} / {q['hold']:.3f}")
    row = {"label": label, "from": tag, "period": r["period"], "cells": r["cells"], "area": r["cell_area"], "core": r["core_area"], "die": [round(lay.w, 2), round(lay.h, 2)], "wire": round(r["wire"]), "vias": r["vias"],
           "corners": {k: [round(v["setup"], 3), round(v["hold"], 3)] for k, v in own.items()}, "slews": slews(d), "caps": caps(d),
           "checks": {"router": r["drc_route"], "antenna": r["antenna"], "drc": r["drc_magic"], "lvs": r["lvs"] == 0}, "parts": {k: [n, round(a)] for k, (n, a) in part.items()},
           **milliwatts(f"flow_{tag}")}
    db = load("layouts")
    db[key] = {**db.get(key, {}), **row}
    save("layouts", db)
    return db[key]


def worst(r: dict) -> tuple[float, float]:
    return min(v[0] for v in r["corners"].values()), min(v[1] for v in r["corners"].values())


def show() -> None:
    rows = [["", "周期 20 ns", "单元", "单元 µm²", "核心 µm²", "占", "线 mm", "setup", "hold", "mW", ">1.5", "检查"]]
    for k, r in load("layouts").items():
        s, h = worst(r)
        c = r["checks"]
        why = [n for n, v in (("布线", c["router"]), ("天线", c["antenna"]), ("DRC", c["drc"] != 0), ("LVS", c["lvs"] is not True), ("setup", s < 0), ("hold", h < 0)) if v]
        rows.append([k, r["label"], f"{r['cells']:,}", f"{r['area']:,}", f"{r['core']:,}", f"{100 * r['area'] / r['core']:.0f}%", f"{r['wire'] / 1000:.0f}", f"{s:+.2f}", f"{h:+.3f}",
                     f"{(r.get('mw') or {}).get('total', 0):.2f}", str(max(v[2] for v in r["slews"].values())), "★ " + "、".join(why) if why else "全过"])
    table(rows, 2)


def corners(key: str) -> None:
    r = load("layouts")[key]
    print(f"{r['label']}：周期 {r['period']:.0f} ns，输出带得太重的单元 {r['caps']} 个")
    rows = [["连线", "管子", "setup", "hold", ">0.75 ns 的脚", ">1.2", ">1.5", ""]]
    for k, (s, h) in r["corners"].items():
        rows.append([*k.split("_"), f"{s:+.3f}", f"{h:+.3f}", *map(str, r["slews"][k]), "← 最差" if s == worst(r)[0] or h == worst(r)[1] else ""])
    table(rows, 2)


def where(keys: list[str]) -> None:
    db = load("layouts")
    rows = [["", *(x for k in keys for x in ("个数", db[k]["label"]))]]
    for p, n in PART.items():
        v = [db[k]["parts"].get(p, [0, 0]) for k in keys]
        if any(x[0] for x in v):
            rows.append([n, *(f"{x:,}" for y in v for x in y)])
    table([*rows, ["合计，µm²", *(x for k in keys for x in ("", f"{sum(b for _, b in db[k]['parts'].values()):,}"))]])


def spread(keys: list[str]) -> None:
    """线花在哪里。"""
    db = load("layouts")
    if no := [k for k in keys if "wires" not in db[k]]:
        sys.exit(f"{'、'.join(no)}：这一份的寄存器堆由工具综合，分不出哪根线是干什么的。能分的有 {' '.join(k for k in db if 'wires' in db[k])}")
    rows = [["", *(x for k in keys for x in ("几根", db[k]["label"]))]]
    rows += [[n, *(x for k in keys for x in (f"{db[k]['wires'][p][0]:,}", f"{db[k]['wires'][p][1] / 1000:.1f}"))] for p, n in WIRE.items()]
    table([*rows, ["合计，mm", *(x for k in keys for x in ("", f"{sum(b for _, b in db[k]['wires'].values()) / 1000:.1f}"))]])


def steps() -> None:
    d = load("steps")
    if not d:
        sys.exit("还没有收过 steps")
    rows, last = [["", "综合后 µm²", "省", "哪一类", "照 RTL 给工具，它拿得到吗"]], None
    for s in d["steps"]:
        rows.append([s["what"], f"{s['area']:,}", "" if last is None else format(s["area"] - last, "+,"), s["kind"], s["given"].split("：")[0]])
        last = s["area"]
    table(rows)


def front() -> None:
    d = load("front")
    print(f"试过 {d['tried']} 种设置，{d['made']} 种走到了全局布线，{len(d['routed'])} 种布完线。周期 20 ns，setup 估出来不欠账、走线排得下的里面，核心最小的几种：")
    table([["网表", "占用率", "核心 µm²", "单元 µm²", "setup", "hold"]] + [[r["net"], f"{r['util']:.2f}", f"{r['core']:,}", f"{r['area']:,}", f"{r['setup']:+.2f}", f"{r['hold']:+.3f}"] for r in d["best"]])


def lost() -> None:
    for r in load("lost"):
        print(f"· {r['what']}\n    {r['result']}")


def main(a: list[str]) -> int:
    if a[:1] in (["-h"], ["--help"]):
        print(__doc__)
    elif not a:
        show()
    elif a[0] in ("collect", "collect_flow"):
        sys.path[:0] = [str(HERE), str(ROOT / "asic/hand/lib"), str(ROOT / "asic/power")]
        r = (collect if a[0] == "collect" else collect_flow)(a[1], a[2], a[3] if len(a) > 3 else a[2])
        print(f"{a[1]}：{r['area']:,} µm²，核心 {r['core']:,}，setup {worst(r)[0]:+.2f}，hold {worst(r)[1]:+.3f}，{(r.get('mw') or {}).get('total')} mW，{r['checks']}")
    elif a[0] in ("corners", "where", "wires", "steps", "front", "lost"):
        two = [y for x in a[1:] for y in x.split(",")]         # 甲,乙 和 甲 乙 都认
        if a[0] in ("corners", "where", "wires") and (no := [k for k in two if k not in load("layouts")] or not two):
            sys.exit(f"没有这一份版图：{'、'.join(no) if isinstance(no, list) else '没有写名字'}。有的是 {' '.join(load('layouts'))}")
        {"corners": lambda: corners(a[1]), "where": lambda: where(two), "wires": lambda: spread(two), "steps": steps, "front": front, "lost": lost}[a[0]]()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
