#!/usr/bin/env python3
"""同一份网表，两边各摆一次：把赢下来的面积和时间一笔一笔归到原因上。

    python3 study.py place 网表        只比摆放，不布线：从 70% 填到 99%，工具换种子、换选项，我换种子；量半周长和估计的延迟（几秒一份）
    python3 study.py cross 网表        换大小号和摆放交叉：谁调的大小、谁摆的坐标，几种组合放进同一块地，布线以后量
    python3 study.py best 网表         工具放开手做：换大小号、插缓冲都行，填充、周期、引脚、连线估计换着来，布线以后量
    python3 study.py free 网表         我放开手做，几块不同大小的地，布线以后量
    python3 study.py wire 网表         坐标不动，只在布线上下功夫：换布线器的种子，给最慢的几条路上的线两倍间距（要先做过 cross）
    python3 study.py pair 网表         同一份网表，填 84%，三种摆法各三个种子，布线以后量：工具，我从头摆，工具摆完我接着搜（后两种给慢路径加权）
    python3 study.py dense 网表        我摆的，八成到九成七，看布线器到哪里就布不通了
    python3 study.py changes 网表      global_placement 带 -timing_driven 的时候，把网表改成了什么样
    python3 study.py show 组 网表      列成表
网表的名字见 circuits.py。结果攒起来（store.py），做过的跳过；环境变量 JOBS 几个一起跑（默认 1）。
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / "lib"), str(ROOT / "tools")]
import cellnet as C  # noqa: E402
import circuits  # noqa: E402
import floor  # noqa: E402,F401
import judge as J  # noqa: E402
import place as P  # noqa: E402
import pnr  # noqa: E402
import store  # noqa: E402
from gds_read import read_def  # noqa: E402
from pnr import EDGE, EX, ROW, SITE, widths  # noqa: E402

B = HERE / "build"
ROWS = {"add_tool": 11, "add_tree": 10, "mul_area": 32, "mul_fast": 37, "mul_fa": 30, "decoder": 8}
FLOW = {"mul_area", "mul_fast", "mul_fa", "decoder"}                          # 看不出“位”的，用另一种起点


def wide(m: dict) -> int:
    return sum(widths()[c["type"]] for c in m["cells"].values())


def sites_for(m: dict, rows: int, fill: float) -> int:
    """给定行数和填充，一行要几格（阱接触大约每 56 格一个，另外算）。"""
    s = wide(m) / fill / rows
    return math.ceil(s + s / 56)


# ───────────── 两边的摆法，都交回一块摆好的 Block ─────────────
def tool_place(m: dict, rows: int, sites: int, fill: float, tag: str, seed: int = 1, room: float = 0.03, gpl: str = "", dpl: str = "", imp: str = "", even: bool = False, start: P.Block | None = None) -> P.Block:
    """只让工具摆，不许它动网表，也不布线。start：从我给的坐标出发，只用它的 improve_placement 接着改。"""
    d = pnr.OUT / f"handplace_{tag}"
    d.mkdir(parents=True, exist_ok=True)
    case = {"net": m, "rows": rows, "sites": sites, "util": fill, "density": min(0.99, fill + room), "period": 1000, "repair": False, "gpl": f"-random_seed {seed} {gpl}", "dpl": dpl, "imp": imp, "improve": not even}
    if start:
        case = {**start.case(tag), "polish": True, "imp": imp}
    t = pnr.script(case, m)
    cut = next(i for i, x in enumerate(t) if x.startswith("global_route -guide_file"))
    (d / "place.tcl").write_text("\n".join([*t[:cut], "write_def placed.def", "exit"]) + "\n", encoding="utf-8")
    C.write(m, d / "net.v")
    (d / "placed.def").unlink(missing_ok=True)
    rc = pnr.openroad(d, "place.tcl", "place.log", limit=1800)
    if rc or not (d / "placed.def").exists():
        log = (d / "place.log").read_text(encoding="utf-8", errors="replace")
        raise RuntimeError(" ".join([x for x in log.split("\n") if "ERROR" in x][:2])[:200] or f"返回 {rc}")
    b = P.Block(m, rows, sites)
    q = read_def(d / "placed.def")
    now = {n: i.cell for n, i in q.insts.items() if "__tap" not in i.cell}
    if now != {n: c["type"] for n, c in m["cells"].items()}:
        raise RuntimeError(f"工具动了网表：多出 {len(set(now) - set(m['cells']))} 个单元")
    mir = {"N": 0, "FN": 1, "FS": 0, "S": 1}
    b.at = {n: (round((q.um(i.y) - EDGE) / ROW), round((q.um(i.x) - EX) / SITE), mir[i.orient]) for n, i in q.insts.items() if n in m["cells"]}
    return b


# 局部搜索走多少步。单元多了，步数要涨得比单元快得多：四百个单元走四千万步（几秒），一千个走一亿六千万步
MOVES = {"add_tool": 40_000_000, "add_tree": 40_000_000, "decoder": 40_000_000, "mul_fa": 160_000_000, "mul_area": 160_000_000, "mul_fast": 640_000_000}


def mine(m: dict, name: str, rows: int, sites: int, seed: int = 1, moves: int = 0, timed: bool = False) -> P.Block:
    """我的摆法，只搜索，不换大小号。timed：慢路径上的线加权，再搜六轮，留最快的一轮。"""
    b = P.Block(m, rows, sites)
    b.by_flow() if name in FLOW else b.by_bits()
    moves = moves or MOVES[name]
    b.search(moves, 12.0 if name in FLOW else 6.0, 0.05, seed)
    return weigh(b, moves, seed) if timed else b


def weigh(b: P.Block, moves: int, seed: int) -> P.Block:
    """慢路径上的线加权，再搜六轮，留最快的一轮。"""
    best = (b.delay(), dict(b.at))
    for k in range(6):
        b.reweigh()
        b.search(moves // 2, 4.0 * 0.7 ** k + 0.3, 0.05, seed * 100 + k)
        best = min(best, (b.delay(), dict(b.at)), key=lambda x: x[0])
    b.at = best[1]
    return b


def after(m: dict, name: str, rows: int, sites: int, fill: float, tag: str, seed: int = 1, timed: bool = False) -> P.Block:
    """两边合起来：工具先摆出大局，我的搜索从它的坐标接着改。温度低一点，免得把大局打乱。"""
    b = tool_place(m, rows, sites, fill, tag, seed, **OPTIONS["pins"])
    b.search(MOVES[name], 2.0, 0.05, seed)
    return weigh(b, MOVES[name], seed) if timed else b


def keep(tag: str, b: P.Block) -> None:
    f = B / f"{tag}.json"
    f.with_suffix(".new").write_text(json.dumps({"m": b.m, "at": b.at, "rows": b.rows, "sites": b.sites}), encoding="utf-8")
    f.with_suffix(".new").replace(f)


def fetch(tag: str) -> P.Block:
    for _ in range(3600):                                                 # 几份一起跑的时候，等前面那一份调完
        if (B / f"{tag}.json").exists():
            break
        time.sleep(1)
    d = json.loads((B / f"{tag}.json").read_text(encoding="utf-8"))
    b = P.Block(d["m"], d["rows"], d["sites"])
    b.at = {i: tuple(x) for i, x in d["at"].items()}
    return b


def right(m: dict, net: str) -> None:
    """功能还对吗？"""
    if net == "decoder":
        bad = None if J.prove(m, circuits.DEC, "decoder")[0] else "译码器和 RTL 不等价"
    else:
        bad = J.check(m, circuits.WANT[net[:3]], 3000)
    if bad:
        raise ValueError(bad)


# ───────────── 几组实验：每一份是（名字，函数）──────────────
# time：看着时序摆。这时它会顺手插缓冲、换大小号，后一个选项要它把网表还原；还原得对不对，tool_place 逐个单元比
OPTIONS = {"time": {"gpl": "-timing_driven -keep_resize_below_overflow 0"}, "dia": {"dpl": "-use_diamond_legalizer"}, "far": {"dpl": "-max_displacement {200 20}"}, "extra": {"imp": "-enable_extra_dpl true"}, "route": {"gpl": "-routability_driven"},
           "loose": {"room": 0.10}, "pins": {"gpl": "-disable_pin_density_adjust"}, "even": {"even": True}}
# even：不做 improve_placement。这一步只看线长，不看挤不挤，会把单元拉成一团；线多的电路少了它反而布得通


FILLS = (0.70, 0.78, 0.84, 0.88, 0.91, 0.94, 0.96, 0.98, 0.99)
FEW_FILLS = {"mul_fast": (0.78, 0.88, 0.94)}                              # 近三千个单元，摆一次要好几分钟，只试三档


def place_group(net: str) -> list[tuple]:
    m, rows, out = circuits.get(net), ROWS[net], []

    def row(who, how, make, s):
        def go():
            b = make()
            return {"who": who, "how": how, "fill": b.filling(), "sites": s, "hpwl": b.wire(), "est": b.delay()}
        return go
    for f in FEW_FILLS.get(net, FILLS):
        s, tag = sites_for(m, rows, f), f"{net}_p{round(100 * f)}"
        for q in (1, 2, 3):
            out.append((f"{tag}_tool{q}", row("tool", f"种子 {q}", lambda s=s, f=f, q=q, t=tag: tool_place(m, rows, s, f, f"{t}_tool{q}", q), s)))
        for k, o in OPTIONS.items():
            out.append((f"{tag}_{k}", row("tool", k, lambda s=s, f=f, t=tag, k=k, o=o: tool_place(m, rows, s, f, f"{t}_{k}", 1, **o), s)))
        for q in (2, 3) if f > 0.87 else ():                              # 很满的时候只有这个选项摆得成，也给它三个种子
            out.append((f"{tag}_pins{q}", row("tool", f"pins，种子 {q}", lambda s=s, f=f, q=q, t=tag: tool_place(m, rows, s, f, f"{t}_pins{q}", q, **OPTIONS["pins"]), s)))
        for q in (1, 2, 3):
            out.append((f"{tag}_mine{q}", row("mine", f"种子 {q}", lambda s=s, q=q: mine(m, net, rows, s, q), s)))
        out.append((f"{tag}_polish", row("polish", "我的摆法，工具接着改", lambda s=s, t=tag: tool_place(m, rows, s, 0.9, f"{t}_polish", start=mine(m, net, rows, s, 1)), s)))
        out.append((f"{tag}_after", row("after", "工具摆完，我接着搜索", lambda s=s, f=f, t=tag: after(m, net, rows, s, f, f"{t}_after"), s)))
        out.append((f"{tag}_few", row("few", "只走十分之一的步数", lambda s=s: mine(m, net, rows, s, 1, MOVES[net] // 10), s)))
        out.append((f"{tag}_timed", row("timed", "慢路径加权", lambda s=s: mine(m, net, rows, s, 1, timed=True), s)))
    return out


def routed(net: str, tag: str, make, **more):
    """摆好以后布线，量真的。"""
    def go():
        b = make()
        keep(f"study_{tag}", b)
        r = pnr.run({**b.case(f"handplace_{tag}"), "iters": 40, "limit": 5400, **more})
        if "error" in r:
            raise RuntimeError(r["error"])
        return r | {"est": b.delay(), "hpwl": b.wire()}
    return go


def tuned(m: dict, net: str, rows: int, s: int, seed: int = 1, swap: bool = True, full: float = 0.97) -> P.Block:
    """我的全套：搜索、换大小号、换脚轮着来，最多填到 full。swap=False：不许对调等价的脚。"""
    b, same = P.Block(m, rows, s), dict(P.same_pins())
    b.by_flow() if net in FLOW else b.by_bits()
    if not swap:
        P._same.clear()
        P._same["-"] = {}
    try:
        b.tune(rounds=9, moves=MOVES[net] // 2, seed=seed, full=full, hot=12.0 if net in FLOW else 6.0)
    finally:
        P._same.clear()
        P._same.update(same)
    right(b.m, net)
    return b


AIM = {"add_tool": (1100, 1200, 1300), "add_tree": (1100, 1300, 1500), "decoder": (700, 850, 1000), "mul_fa": (3500, 4000, 4500), "mul_area": (4500, 5500, 6500), "mul_fast": (2600, 2900, 3200)}


def tool_sized(net: str, m: dict, rows: int, s: int, fill: float) -> dict:
    """工具只换大小号和脚，不插缓冲，这样单元一个不多。目标试三个：太急，它会把单元放得太大，摆不下。取摆得下（九成五以内）、估计最快的那一份。"""
    got = []
    for t in AIM[net]:
        q = sized(net, m, rows, s, fill, t)
        full = wide(q) / (rows * s)
        if full < 0.95:
            got.append((mine(q, net, rows, s, 1, 1_000_000).delay(), t, q))
    if not got:
        raise RuntimeError("工具换过大小号以后都摆不下")
    return min(got, key=lambda x: x[0])[2]


def sized(net: str, m: dict, rows: int, s: int, fill: float, aim: int) -> dict:
    """照 aim ps 的目标换一次大小号，结果从它写出的网表里读回来。"""
    d = pnr.OUT / f"handplace_{net}_toolsize_{aim}"
    if not (d / "sized.v").exists():
        d.mkdir(parents=True, exist_ok=True)
        C.write(m, d / "net.v")
        t = pnr.script({"net": m, "rows": rows, "sites": s, "util": fill, "density": min(0.98, fill + 0.05), "period": aim, "rc": "real"}, m)
        cut = next(i for i, x in enumerate(t) if x.startswith("repair_design"))
        (d / "size.tcl").write_text("\n".join([*t[:cut], "repair_timing -setup -repair_tns 100 -skip_buffering -skip_gate_cloning -skip_buffer_removal", "write_verilog -remove_cells sky130_fd_sc_hd__tapvpwrvgnd_1 sized.v", "exit"]) + "\n", encoding="utf-8")
        if pnr.openroad(d, "size.tcl", "size.log", limit=1800):
            raise RuntimeError((d / "size.log").read_text(encoding="utf-8")[-300:])
    q = {**C.read(d / "sized.v", m["top"]), "top": m["top"]}
    right(q, net)
    return q


CROSS = 0.80                                                              # 先只填八成，给换大小号留出地方


def cross_group(net: str) -> list[tuple]:
    """大小：orig 综合完的样子；mine 我照真实连线调的；tool 工具照它自己的摆法调的。"""
    m, rows, fill = circuits.get(net), ROWS[net], CROSS
    s = sites_for(m, rows, fill)
    nets = {"orig": lambda: m, "mine": lambda: fetch(f"study_{net}_x_mine_mine").m, "tool": lambda: tool_sized(net, m, rows, s, fill)}
    out = [(f"{net}_x_mine_mine", routed(net, f"{net}_x_mine_mine", lambda: tuned(m, net, rows, s, full=0.94))), (f"{net}_x_noswap", routed(net, f"{net}_x_noswap", lambda: tuned(m, net, rows, s, swap=False, full=0.94)))]
    for size in ("orig", "tool"):
        out.append((f"{net}_x_{size}_mine", routed(net, f"{net}_x_{size}_mine", lambda size=size: mine(nets[size](), net, rows, s, 1, timed=True))))
    for size in ("orig", "tool", "mine"):
        for q in (2, 3):                                                # 我也换种子，从头再摆两次
            out.append((f"{net}_x_{size}_mine{q}", routed(net, f"{net}_x_{size}_mine{q}", lambda size=size, q=q: mine(nets[size](), net, rows, s, q, timed=True))))
        for q, o in ((1, OPTIONS["pins"]), (2, OPTIONS["pins"]), (3, OPTIONS["pins"]), ("plain", {}), ("time", OPTIONS["time"]), ("extra", {**OPTIONS["pins"], **OPTIONS["extra"]}), ("even", {**OPTIONS["pins"], **OPTIONS["even"]})):
            def go(size=size, q=q, o=o):
                n = nets[size]()
                return tool_place(n, rows, s, min(0.97, wide(n) / (rows * s)), f"{net}_x_{size}_toolp{q}", q if isinstance(q, int) else 1, **o)
            out.append((f"{net}_x_{size}_tool{q}", routed(net, f"{net}_x_{size}_tool{q}", go)))
    return out


GOAL = {"add_tool": (1100, 1300, 1700), "add_tree": (1100, 1300, 1700), "mul_area": (4500, 7000), "mul_fast": (2600, 3300, 4300), "mul_fa": (3500, 4500), "decoder": (700, 900, 1200)}


def best_group(net: str) -> list[tuple]:
    m, out = circuits.get(net), []
    for f in (0.68, 0.76, 0.84, 0.90, 0.94):
        for t in GOAL[net]:
            for rc in ("lef", "real"):
                for pins in ("bits", "free"):
                    tag = f"{net}_b{round(100 * f)}_t{t}_{rc}_{pins}"

                    def go(tag=tag, f=f, t=t, rc=rc, pins=pins):
                        r = pnr.run({"name": f"handplace_{tag}", "net": m, "util": f, "period": t, "rc": rc, "tight": f >= 0.84, "limit": 3600, **({"pins": "free"} if pins == "free" else {})})
                        if "error" in r:
                            raise RuntimeError(r["error"])
                        return r | {"pins": pins}
                    out.append((tag, go))
    for f in (0.76, 0.84):                                                # 最好的几档，去掉 improve_placement 再来一遍
        for rc in ("lef", "real"):
            tag = f"{net}_b{round(100 * f)}_t{GOAL[net][1]}_{rc}_free_even"

            def go(tag=tag, f=f, rc=rc):
                r = pnr.run({"name": f"handplace_{tag}", "net": m, "util": f, "period": GOAL[net][1], "rc": rc, "tight": f >= 0.84, "limit": 3600, "pins": "free", "improve": False})
                if "error" in r:
                    raise RuntimeError(r["error"])
                return r | {"pins": "free"}
            out.append((tag, go))
    return out


def free_group(net: str) -> list[tuple]:
    m, rows, out = circuits.get(net), ROWS[net], []
    for f in (0.72, 0.80, 0.88, 0.94):
        for q in (1, 2):
            tag = f"{net}_f{round(100 * f)}_{q}"
            out.append((tag, routed(net, tag, lambda s=sites_for(m, rows, f), q=q: tuned(m, net, rows, s, q))))
    return out


def slow_nets(tag: str, top: str, n: int) -> list[str]:
    """布完线的版图里，最慢的 n 条路经过哪些线。"""
    d = pnr.OUT / f"handplace_{tag}"
    (d / "slow.tcl").write_text(f"read_liberty {C.LIB['tt']}\nread_verilog out.v\nlink_design {top}\nread_spef net.spef\ncreate_clock -name c -period 1\nset_input_delay 0 -clock c [all_inputs]\nset_output_delay 0 -clock c [all_outputs]\n"
                                f"set_input_transition {C.PDK['slew']} [all_inputs]\nset_load {C.PDK['load_ff'] / 1000} [all_outputs]\nreport_checks -path_delay max -group_path_count {n} -unique_paths_to_endpoint -fields net\nexit\n", encoding="utf-8")
    exe = J.STA if J.STA.exists() else J.VENV_STA
    log = subprocess.run([str(exe), "-no_splash", "-exit", "slow.tcl"], cwd=d, env=C.tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout
    ports = set(re.findall(r"^\s+[\d.]+\s+[\d.]+\s+[v^]\s+(\S+) \((?:in|out)\)", log, re.M))
    return sorted({x for x in re.findall(r"^\s+(\S+) \(net\)", log, re.M) if x not in ports})


def wire_group(net: str) -> list[tuple]:
    base = f"{net}_x_mine_mine"
    top, out = circuits.get(net)["top"], []

    def go(name, make):
        def run():
            b, more = fetch(f"study_{base}"), make()
            r = pnr.run({**b.case(f"handplace_{net}_w_{name}"), "iters": 40, "limit": 5400, **more})
            if "error" in r:
                raise RuntimeError(r["error"])
            return r | {"est": b.delay(), "hpwl": b.wire(), "calm": len(more.get("calm", []))}
        return run
    out.append((f"{net}_w_same", go("same", dict)))
    for q in (1, 2, 3, 4):
        out.append((f"{net}_w_seed{q}", go(f"seed{q}", lambda q=q: {"drt": f"-or_seed {q} -or_k 1.0"})))
    for n in (3, 12):
        out.append((f"{net}_w_calm{n}", go(f"calm{n}", lambda n=n: {"calm": slow_nets(base, top, n)})))
    return out


def pair_group(net: str) -> list[tuple]:
    m, rows, f, out = circuits.get(net), ROWS[net], 0.84, []
    s = sites_for(m, rows, f)
    for q in (1, 2, 3):                                                  # 工具看着时序摆的那一种也给三个种子
        out.append((f"{net}_r_tooltime{q}", routed(net, f"{net}_r_tooltime{q}", lambda q=q: tool_place(m, rows, s, f, f"{net}_r_tooltimep{q}", q, **OPTIONS["time"]))))
        out.append((f"{net}_r_tool{q}", routed(net, f"{net}_r_tool{q}", lambda q=q: tool_place(m, rows, s, f, f"{net}_r_toolp{q}", q, **OPTIONS["pins"]))))
        if q == 1:
            out.append((f"{net}_r_tooleven", routed(net, f"{net}_r_tooleven", lambda: tool_place(m, rows, s, f, f"{net}_r_toolevenp", 1, **OPTIONS["pins"], **OPTIONS["even"]))))
        out.append((f"{net}_r_after{q}", routed(net, f"{net}_r_after{q}", lambda q=q: after(m, net, rows, s, f, f"{net}_r_afterp{q}", q, True))))
        out.append((f"{net}_r_mine{q}", routed(net, f"{net}_r_mine{q}", lambda q=q: mine(m, net, rows, s, q, timed=True))))
    return out


def dense_group(net: str) -> list[tuple]:
    m, rows, out = circuits.get(net), ROWS[net], []
    plan = [(f, f"{net}_d{round(100 * f)}", lambda s=sites_for(m, rows, f): mine(m, net, rows, s, 1)) for f in (0.80, 0.85, 0.90, 0.94, 0.97)]
    plan += [(f, f"{net}_dt{round(100 * f)}", lambda f=f, s=sites_for(m, rows, f): tool_place(m, rows, s, f, f"{net}_dtp{round(100 * f)}", 1, **OPTIONS["pins"])) for f in (0.90, 0.94, 0.97)]
    for f, tag, make in plan:                                             # dt：同一份网表，工具摆
        go = routed(net, tag, make, limit=10800, threads=4)

        def run(go=go, tag=tag):
            try:
                r = go()
            except Exception as e:                                        # noqa: BLE001  没有布通也要留下每一轮的数
                r = {"error": str(e)[:200]}
            log = (pnr.OUT / f"handplace_{tag}" / "run.log").read_text(encoding="utf-8", errors="replace")
            return r | {"rounds": [int(x) for x in re.findall(r"Completing 100% with (\d+) violations", log)]}
        out.append((tag, run))
    return out


def changes(net: str) -> None:
    """同一块地，摆两次：看着时序摆，和不看时序。数一数摆完以后的单元。"""
    m, rows = circuits.get(net), ROWS[net]
    print(f"原来：{len(m['cells'])} 个单元，{C.area(m):,.0f} µm²")
    for f in (0.70, 0.84, 0.91):
        for zh, fix in (("看着时序摆", True), ("不看时序", False)):
            d = pnr.OUT / f"handplace_{net}_changes_{round(100 * f)}_{int(fix)}"
            d.mkdir(parents=True, exist_ok=True)
            t = pnr.script({"net": m, "rows": rows, "sites": sites_for(m, rows, f), "util": f, "density": min(0.99, f + 0.03), "period": 1000, "repair": fix}, m)
            cut = next(i for i, x in enumerate(t) if x.startswith("global_placement"))
            C.write(m, d / "net.v")
            (d / "gpl.v").unlink(missing_ok=True)
            (d / "place.tcl").write_text("\n".join([*t[:cut + 1], "write_verilog -remove_cells sky130_fd_sc_hd__tapvpwrvgnd_1 gpl.v", "detailed_placement", "improve_placement", "check_placement -verbose", "exit"]) + "\n", encoding="utf-8")
            rc = pnr.openroad(d, "place.tcl", "place.log", limit=1800)
            if not (d / "gpl.v").exists():
                print(f"填 {100 * f:.0f}%，{zh}：全局布局就停了")
                continue
            q = C.read(d / "gpl.v", m["top"])
            print(f"填 {100 * f:.0f}%，{zh}：{len(q['cells'])} 个单元，面积 {100 * (C.area(q) / C.area(m) - 1):+.1f}%，{'摆不下' if rc else '摆下了'}")


GROUPS = {"pair": pair_group, "wire": wire_group, "dense": dense_group, "place": place_group, "cross": cross_group, "best": best_group, "free": free_group}


def load() -> dict:
    return store.load("study")


def one(a: tuple) -> tuple:
    g, net, k = a
    os.nice(10)
    name, go = GROUPS[g](net)[k]
    t0 = time.time()
    try:
        r = go()
    except Exception as e:                                                # noqa: BLE001
        r = {"error": re.sub(r"\s+", " ", str(e))[:240] or repr(e)}
    return name, r | {"group": g, "net": net, "secs": round(time.time() - t0)}


def line(name: str, r: dict) -> str:
    more = "   每一轮以后的冲突 " + " ".join(map(str, r["rounds"])) if "rounds" in r else ""
    if "error" in r:
        return f"{name:<34} 没有做成：{r['error'][:120]}{more}"
    if r["group"] == "place":
        return f"{name:<34}{100 * r['fill']:>5.0f}%{r['hpwl']:>8.0f} µm{r['est']:>7.0f} ps"
    return pnr.line({**r, "name": name}) + (f"   估计 {r['est']:.0f} ps，半周长 {r['hpwl']:.0f}" if "est" in r else "") + more


if __name__ == "__main__":
    g, net = sys.argv[1], sys.argv[-1]
    if g == "show":
        for n, r in load().items():
            if r["group"] == sys.argv[2] and r["net"] == net:
                print(line(n, r))
        sys.exit()
    if g == "changes":
        sys.exit(changes(net))
    B.mkdir(exist_ok=True)
    jobs = [(g, net, k) for k, (n, _) in enumerate(GROUPS[g](net)) if n not in load()]
    print(len(jobs), "份要做", flush=True)
    for f in {"pair": (0.84,), "dense": (0.80, 0.85, 0.90, 0.94, 0.97), "place": FILLS, "cross": (CROSS,), "free": (0.72, 0.80, 0.88, 0.94)}.get(g, ()):       # 阱接触的位置先问好，免得几份一起跑的时候抢着写
        P.taps(ROWS[net], sites_for(circuits.get(net), ROWS[net], f))
    with Pool(int(os.environ.get("JOBS", "1"))) as pool:
        for n, r in pool.imap(one, jobs):
            store.save("study", n, r)
            print(line(n, r), flush=True)
