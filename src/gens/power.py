"""power 一章的数据图和部件数据。数都来自 asic/power/power.py 的 --json；降电压的两条曲线来自 asic/spice。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import chart
import runner
from genlib import chart_figure, data_block, gen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "asic" / "spice"))
from xyplot import xy  # noqa: E402

sys.path.remove(str(ROOT / "asic" / "spice"))
SCOPE = ["asic/power/power.py", "asic/power/flow.py", "asic/power/cellsim.py", "asic/power/designs.txt", "asic/power/rtl/*.sv", "asic/power/tb/*.sv", "asic/power/prog/*.s"]
ZH = {"spin": "原地转圈", "copy": "搬数据", "sort": "排序", "crc": "算 CRC"}


def data(cmd: str) -> dict:
    r = runner.run(f"python3 -B power.py {cmd} --json", "asic/power", scope=SCOPE)
    if r.rc:
        raise RuntimeError(r.out[-1500:])
    return json.loads(r.out.splitlines()[-1])


def volts() -> list[tuple[float, float, float]]:
    """(电压, 能量是 1.8 V 的几倍, 延迟是 1.8 V 的几倍)，和“晶体管级仿真”一章用的是同一次运行。"""
    r = runner.run("python3 -B energy.py vdd --json", "asic/spice", save=[], scope=[f"asic/spice/{f}" for f in ("spicelib.py", "cells.py", ".spiceinit", "energy.py", "chain.py")])
    rows = json.loads(r.out)
    e0, d0 = next((e, d) for v, e, d in rows if v == 1.8)
    return [(v, e / e0, d / d0) for v, e, d in rows]


@gen("power_programs")
def power_programs(pg, pos, kw, cap):
    d = data("programs")
    rows = [(f"{k}　{ZH[k]}", [r["clknet"] / 1000, r["flops"] / 1000, r["comb"] / 1000]) for k, r in d.items()]
    svg = chart.stack_hbar(rows, ["时钟线", "触发器内部，跟着时钟走", "组合逻辑"], title="core_single，50 MHz，1.8 V（mW）", unit=" mW", w=760)
    return chart_figure(pg, [svg], cap, ["程序", "时钟线 mW", "触发器内部 mW", "组合逻辑 mW"], [[n, *(f"{x:.3f}" for x in v)] for n, v in rows], ident="power_programs")


@gen("power_modules")
def power_modules(pg, pos, kw, cap):
    d = data("modules")
    svg = chart.hbar_chart([(k, round(v)) for k, v in d["crc"].items()], title="跑 crc 时各个模块的功耗，不含时钟线", unit=" µW", w=720)
    return chart_figure(pg, [svg], cap, ["模块", "crc µW", "copy µW"], [[k, f"{v:.0f}", f"{d['copy'][k]:.0f}"] for k, v in d["crc"].items()], ident="power_modules")


@gen("power_gating")
def power_gating(pg, pos, kw, cap):
    d = data("gating")
    rows = []
    for k, pair in d.items():
        for r, zh in zip(pair, ("不门控", "门控")):
            rows.append((f"{ZH[k]}　{zh}", [(r["clknet"] + r["flops"] + r["cg"]) / 1000, r["comb"] / 1000]))
    svg = chart.stack_hbar(rows, ["时钟（时钟线、触发器内部、门控单元）", "组合逻辑"], title="core_single，50 MHz，1.8 V（mW）", unit=" mW", w=760)
    return chart_figure(pg, [svg], cap, ["", "时钟 mW", "组合逻辑 mW"], [[n, *(f"{x:.3f}" for x in v)] for n, v in rows], ident="power_gating")


@gen("power_code")
def power_code(pg, pos, kw, cap):
    d = data("code")
    svgs = [chart.hbar_chart([(k, round(r[f]["total"], 1)) for k, r in d.items()], title=t, unit=" µW", w=390) for f, t in (("33", "每根线 33 fF：附近的门"), ("1000", "每根线 1000 fF：很长的线"))]
    return chart_figure(pg, svgs, cap, ["编码", "每周期翻几根", "33 fF 时 µW", "1000 fF 时 µW"], [[k, f"{r['flips']:.2f}", f"{r['33']['total']:.1f}", f"{r['1000']['total']:.1f}"] for k, r in d.items()], ident="power_code")


@gen("power_dvfs")
def power_dvfs(pg, pos, kw, cap):
    c = data("cores")["core_single"]
    e0, f0 = c["real"]["epi"], c["fmax"]
    v = [x for x in volts() if x[0] <= 1.8]
    fs, es = [f0 / d for _, _, d in v], [e0 * e for _, e, _ in v]
    svg = xy([("一直用 1.8 V", [0, f0], [e0, e0], {"color": 2}), ("电压降到刚好够", fs, es, {"color": 1, "dots": True})], title="core_single（门控）跑 crc，每条指令的能量", xlabel="需要的频率 MHz", ylabel="pJ", w=640, h=320,
             xlim=(0, 85), ylim=(0, 55), xname="{} MHz", yname="{} pJ", notes=[(f + 1.5, e - 2.6, f"{x[0]:g} V") for f, e, x in zip(fs, es, v) if x[0] in (0.8, 1.0, 1.2, 1.4, 1.6)])
    return chart_figure(pg, [svg], cap, ["电压 V", "最高频率 MHz", "每条指令 pJ"], [[f"{x[0]:.2f}", f"{f:.1f}", f"{e:.1f}"] for x, f, e in zip(v, fs, es)], ident="power_dvfs", src="推算：两章的实测相乘")


@gen("power_cores")
def power_cores(pg, pos, kw, cap):
    d = data("cores")
    zh = {"core_multi": "多周期", "core_single": "单周期", "core_pipe": "五级流水", "core_trap": "流水 + 中断"}
    seq = lambda r: r["real"]["clknet"] + r["real"]["flops"] + r["real"]["cg"]           # noqa: E731
    svg = chart.scatter([(zh[k], round(r["mips"]), round(r["real"]["epi"], 1), 0) for k, r in d.items()], [""], title="四颗处理器跑 crc", xlabel="最快每秒多少百万条指令", ylabel="每条指令 pJ", w=620, h=340)
    return chart_figure(pg, [svg], cap, ["处理器", "百万条 / 秒", "pJ / 条", "其中时钟和触发器", "组合逻辑", "不算毛刺时 pJ / 条"], [[zh[k], f"{r['mips']:.0f}", f"{r['real']['epi']:.1f}", f"{seq(r) * r['cpi'] / 50:.1f}", f"{r['real']['epi'] - seq(r) * r['cpi'] / 50:.1f}", f"{r['ideal']['epi']:.1f}"] for k, r in d.items()], ident="power_cores")


@gen("power_data")
def power_data(pg, pos, kw, cap):
    d, c = data("gating"), data("corners")["tt"]
    part = lambda r: {"clk": round(r["clknet"] + r["flops"] + r["cg"], 1), "comb": round(r["comb"] + r["q"], 1), "leak": round(r["leak"], 3)}           # noqa: E731
    return data_block("power-data", {"fmax": round(c["fmax"], 2), "volts": [[v, round(e, 4), round(t, 4)] for v, e, t in volts()], "progs": {k: {"zh": ZH[k], "plain": part(a), "gated": part(b)} for k, (a, b) in d.items()}})
