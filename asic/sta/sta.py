#!/usr/bin/env python3
"""综合一个设计，交给 OpenSTA 做静态时序分析，再把报告整理成看得懂的几行。asic/sta/Makefile 里的 make sta 就是它。

    python3 sta.py core_trap --period 10              最差的 slack、最慢的路径、最差的几个终点
    python3 sta.py core_trap --period 10 --detail     最慢的那条路一级一级列出来，每一级新汇进来哪些寄存器
    python3 sta.py core_trap --period 10 --hold       再查保持时间
    python3 sta.py core_trap --raw                    附上 OpenSTA 自己的报告
开关：
    --corner tt|ss|ff     用哪个工艺角的 .lib 算时序（网表总是用 --synth-corner 的库综合的，默认 tt）
    --recipe --adder --target --icg     原样交给综合（tools/asic.py）
    --in-delay --out-delay --uncertainty     写进约束 core.sdc 的几个数（ns）
    --sdc 文件            换一份约束         --extra 文件     在约束后面再读一份 Tcl（例外、反标之类）
    --paths N             列出几个终点       --json           给画图的脚本用
设计登记在本目录的 designs.txt 里。OpenSTA 用 python3 tools/setup.py --sta 安装。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools")]
import asic  # noqa: E402
import pdks  # noqa: E402
from env import tool_env  # noqa: E402
from netgraph import Graph  # noqa: E402

STA = ROOT / ".tools" / "opensta" / "bin" / "sta"
P = pdks.get("sky130")
TABLE = HERE / "designs.txt"


def netlist(design: str, a: argparse.Namespace) -> dict:
    """综合（没有变就用上次的结果），返回 asic.py 的摘要。"""
    cmd = [sys.executable, "-B", str(ROOT / "tools/asic.py"), "synth", design, "--table", str(TABLE), "--json", "--corner", a.synth_corner, "--recipe", a.recipe]
    for flag, v in (("--adder", a.adder), ("--target", a.target)):
        cmd += [flag, str(v)] if v else []
    cmd += ["--icg"] if a.icg else []
    r = subprocess.run(cmd, capture_output=True, text=True, env=tool_env())
    if r.returncode:
        sys.exit(r.stdout + r.stderr)
    return json.loads(r.stdout)


def run(name: str, tcl: list[str]) -> str:
    """写出 Tcl 脚本，交给 OpenSTA，返回它打印的东西。"""
    if not STA.exists():
        sys.exit("没有找到 OpenSTA。先在课程根目录运行：python3 tools/setup.py --sta")
    f = HERE / "build" / f"{name}.tcl"
    f.parent.mkdir(exist_ok=True)
    f.write_text("\n".join(tcl) + "\n", encoding="utf-8")
    r = subprocess.run([str(STA), "-no_splash", "-no_init", "-exit", str(f)], capture_output=True, text=True, cwd=HERE, env=tool_env())
    bad = [t for t in (r.stdout + r.stderr).splitlines() if t.startswith("Error")]
    if r.returncode or bad:
        sys.exit("OpenSTA 报错：\n" + "\n".join(bad or [(r.stdout + r.stderr)[-1500:]]))
    return r.stdout


def setup(a: argparse.Namespace, net: Path, top: str) -> list[str]:
    cell, pin = P["drive"]
    t = [f"read_liberty {pdks.corner_file(P, a.corner)}", f"read_verilog {net}", f"link_design {top}",
         f"set PERIOD {a.period}", f"set IN_DELAY {a.in_delay}", f"set OUT_DELAY {a.out_delay}", f"set UNCERTAINTY {a.uncertainty}",
         f"set DRIVE_CELL {cell}", f"set DRIVE_PIN {pin}", f"set LOAD {P['load_ff'] / 1000}", f"source {(HERE / a.sdc) if a.sdc else HERE / 'core.sdc'}"]
    return t + ([f"source {HERE / a.extra}"] if a.extra else [])


def stages(check: dict) -> list[dict]:
    """数据路径上每个单元一行：类型、这一级花的时间、累计、输出的负载和转换时间（ns、pF 换成 ps、fF）。"""
    pts, rows, prev = check.get("source_path", []), [], None
    for k, q in enumerate(pts):
        at = q["arrival"] * 1e12
        if q.get("capacitance") is None and k != len(pts) - 1:       # 只留单元的输出脚；最后一个是终点的 D
            prev = at if prev is None else prev
            continue
        prev = 0.0 if prev is None else prev
        rows.append({"cell": pdks.short_of(P, q["cell"]), "pin": q["pin"], "net": q.get("net", "").replace("\\", ""), "at": at, "step": at - prev,
                     "load": (q.get("capacitance") or 0) * 1e15, "slew": (q.get("slew") or 0) * 1e12})
        prev = at
    return rows


def analyze(a: argparse.Namespace) -> dict:
    d = asic.designs(TABLE)[a.design]
    s = netlist(a.design, a)
    net = ROOT / s["verilog"]
    tag = f"{Path(s['verilog']).stem}_{a.corner}"
    base = HERE / "build" / tag
    rep = f"-group_path_count {max(a.paths, 1)} -endpoint_path_count 1 -format json -digits 6"
    tcl = setup(a, net, d.top) + [f"report_checks -path_delay max {rep} > {base}.max.json",
                                  f"report_checks -path_delay min -from [all_registers -clock_pins] -to [all_registers -data_pins] {rep} > {base}.min.json",      # 保持时间只看寄存器到寄存器
                                  "report_worst_slack -max", "report_tns", "puts \"ends [llength [all_registers -data_pins]]\""]
    if a.wall:
        tcl += ['foreach p [find_timing_paths -path_delay max -group_path_count 9999 -endpoint_path_count 1] { puts "@@ [get_property $p slack] [get_full_name [get_property $p endpoint]]" }']
    if a.raw:
        tcl += ['puts "── OpenSTA 的报告 ──"', "report_checks -path_delay max -format full -digits 3"]
    out = run(tag, tcl)
    num = lambda k: float(re.search(rf"^{k}\s+(\S+)", out, re.M).group(1))
    g = Graph(net, pdks.corner_file(P, a.corner), [f for f in d.paths("sky130")])
    res = {"design": a.design, "note": d.note, "period": a.period, "corner": a.corner, "area": s["area"], "cells": s["n_cells"], "ffs": s["n_ff"],
           "tns": num("tns max"), "ends": int(num("ends")), "netlist": s["verilog"],
           "raw": out.split("── OpenSTA 的报告 ──\n", 1)[1] if a.raw else ""}
    for kind in ("max", "min"):
        res[kind] = []
        for c in json.loads(Path(f"{base}.{kind}.json").read_text(encoding="utf-8")).get("checks", []):
            st = stages(c)
            end_inst = c["endpoint"].rsplit("/", 1)[0]
            end = g.cells[re.sub(r"\\", "", end_inst)][1] if "/" in c["endpoint"] else None
            res[kind].append({"from": start_name(g, c), "to": g.reg(end["Q"]) if end else c["endpoint"], "slack": c["slack"] * 1e9, "arrival": c["data_arrival_time"] * 1e9,
                              "required": c["required_time"] * 1e9, "tcq": st[0]["step"] / 1000 if from_ff(g, c) else 0.0, "levels": len(st) - 1 - from_ff(g, c), "stages": st})
    if a.wall:
        res["wall"] = sorted((float(s), e) for s, e in re.findall(r"^@@ (\S+) (\S+/\S+)$", out, re.M))
    res["wns"], res["hold_wns"] = (res[k][0]["slack"] if res[k] else None for k in ("max", "min"))
    if a.detail and res["max"]:
        annotate(g, res["max"][0]["stages"])
    if a.count:
        res["count"] = g.count()
    return res


def from_ff(g: Graph, c: dict) -> bool:
    return "/" in c["startpoint"]


def start_name(g: Graph, c: dict) -> str:
    if from_ff(g, c):
        inst = re.sub(r"\\", "", c["startpoint"].rsplit("/", 1)[0])
        return g.reg(g.cells[inst][1]["Q"])
    return c["startpoint"]


def annotate(g: Graph, st: list[dict]) -> None:
    """每一级：到这里为止和哪些寄存器有关，哪些是这一级才汇进来的。"""
    seen: dict[str, int] = {}
    for s in st:
        n = re.sub(r"\s+", "", s["net"])
        if n not in g.driver:
            continue
        now = g.fields(n)
        s["new"] = {k: v - seen.get(k, 0) for k, v in now.items() if v > seen.get(k, 0)}
        s["support"] = dict(now)
        seen = {k: max(v, seen.get(k, 0)) for k, v in {**seen, **now}.items()}


def show(r: dict, a: argparse.Namespace) -> None:
    print(f"{r['design']}（{r['note']}），工艺角 {r['corner']}（{P['cond'][r['corner']]}），周期 {r['period']:g} ns")
    if not r["max"]:
        print("没有受约束的路径")
        return
    ok = "满足" if r["wns"] >= 0 else "违例"
    print(f"最差的 slack（WNS）{r['wns']:+.3f} ns，{ok}；全部违例之和（TNS）{r['tns']:.2f} ns；{r['ends']:,} 个终点；面积 {r['area']:,.0f} µm²")
    w = r["max"][0]
    su = r["period"] - a.uncertainty - w["required"]
    print(f"最慢的路径：{w['from']} → {w['to']}，{w['levels']} 级单元")
    print(f"  到达 {w['arrival']:.3f} = 时钟到输出 {w['tcq']:.3f} + 逻辑 {w['arrival'] - w['tcq']:.3f}；最晚 {w['required']:.3f}；slack {w['slack']:.3f} ns")
    if a.detail:
        print(f"\n   级  {'单元':<10}{'这一级':>7}{'累计':>9}{'负载':>8}   这一级新汇进来的寄存器")
        for k, s in enumerate(w["stages"][:-1], 1):
            new = "、".join(f"{f}" + (f" × {n}" if n > 1 else "") for f, n in sorted(s.get("new", {}).items(), key=lambda x: -x[1])[:4]) if "new" in s else ""
            more = len(s.get("new", {})) - 4
            print(f"  {k:>3}  {s['cell']:<12}{s['step']:7.0f} ps{s['at']:7.0f} ps{s['load']:6.1f} fF   {new}" + (f" 等 {more + 4} 种" if more > 0 else ""))
        print()
    if a.paths > 1:
        print("最差的几个终点，每个只算它最慢的一条：")
        for q in r["max"]:
            print(f"  {q['slack']:7.3f} ns   {q['to']:<24} ← {q['from']}")
    if a.hold:
        print(f"保持时间：最差的 slack {r['hold_wns']:+.3f} ns，" + ("满足" if r["hold_wns"] >= 0 else "违例"))
        for q in r["min"]:
            print(f"  {q['slack']:7.3f} ns   {q['to']:<24} ← {q['from']}")
    if a.wall:
        near = lambda d: sum(s - r["wall"][0][0] <= d for s, _ in r["wall"])
        print("和最差的比，" + "，".join(f"相差 {d} ns 以内的终点有 {near(d)} 个" for d in (0.05, 0.1, 0.2)))
        s = next(s for s, e in r["wall"] if a.wall in e)
        print(f"{a.wall} 里最慢的一位：slack {s:.3f} ns，也就是要 {r['period'] - s:.2f} ns")
    if "count" in r:
        c = r["count"]
        print(f"从起点到终点一共有 {c['paths']:.2e} 条不同的路；组合单元 {c['comb']:,} 个，时序弧 {c['arcs']:,} 条")
    if r["raw"]:
        print("\n" + r["raw"].strip())


def options(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("design")
    ap.add_argument("--period", type=float, default=10.0)
    ap.add_argument("--corner", default="tt", choices=("tt", "ss", "ff"))
    ap.add_argument("--synth-corner", default="tt", choices=("tt", "ss", "ff"))
    ap.add_argument("--recipe", default="area", choices=("area", "speed"))
    ap.add_argument("--adder", default="")
    ap.add_argument("--target", type=int, default=0)
    ap.add_argument("--icg", action="store_true")
    ap.add_argument("--in-delay", type=float, default=0.0)
    ap.add_argument("--out-delay", type=float, default=0.0)
    ap.add_argument("--uncertainty", type=float, default=0.0)
    ap.add_argument("--sdc", default="")
    ap.add_argument("--extra", default="")
    ap.add_argument("--paths", type=int, default=4)
    ap.add_argument("--wall", default="")
    for f in ("detail", "hold", "raw", "count", "json"):
        ap.add_argument("--" + f, action="store_true")
    return ap.parse_args(argv)


def main() -> int:
    a = options()
    r = analyze(a)
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        show(r, a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
