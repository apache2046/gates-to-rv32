#!/usr/bin/env python3
"""asicsum —— 把“综合到标准单元库”的结果压成几行：多少个单元、多大面积、用了哪些触发器、最长的组合路径多长。

用法：python3 tools/asicsum.py build/X.log build/X.stat --name 设计名 --corner tt [--pdk sky130|ics55] [--cells] [--path] [--json]
    X.log    Yosys 的日志（里面有 ABC 报告的最长路径）
    X.stat   stat -liberty 的输出（每种单元的个数和面积）
    --pdk    用的是哪个工艺库（默认 sky130，见 tools/pdks.py）
    --cells  把用到的每种单元都列出来（默认只列最多的几种）
    --path   把最长路径经过的单元一级一级列出来
哪些单元算时序单元（触发器、锁存器、时钟门控），由 tools/libview.py 按库里的 ff / latch 组判断，不靠猜名字。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pdks

HERE = Path(__file__).resolve().parent
SPEED = {"tt": "典型", "ss": "慢", "ff": "快"}
# 时序单元的功能名 → 说明。sky130：d 触发器，f flip-flop，r 异步复位，s 异步置位，b 两个输出，x 无复位无置位，t 单输出，p 上升沿，n 下降沿
WHAT = {"dfxtp": "普通 D", "dfxbp": "普通 D（带反相输出）", "dfrtp": "异步复位", "dfrbp": "异步复位（带反相输出）", "dfstp": "异步置位",
        "dfsbp": "异步置位（带反相输出）", "dfbbp": "异步置位 + 复位", "dfrtn": "异步复位，下降沿", "dfbbn": "异步置位 + 复位，下降沿",
        "edfxtp": "带使能", "edfxbp": "带使能（带反相输出）", "dlxtp": "锁存器", "dlxtn": "锁存器（低电平透明）", "dlrtp": "带复位的锁存器",
        "dlclkp": "时钟门控",
        # ICsprout55：Q 单输出，RN / SN 低有效的异步复位 / 置位，N 下降沿，E 带使能，S 扫描
        "DFFQ": "普通 D", "EDFFQ": "带使能", "DFFRNQ": "异步复位", "DFFSNQ": "异步置位", "DFFRSNQ": "异步置位 + 复位",
        "DFFNQ": "下降沿", "SDFFQ": "扫描", "LATQ": "锁存器", "LATNQ": "锁存器（低电平透明）", "CKGT": "时钟门控"}


def libview(*args: str) -> dict:
    r = subprocess.run([sys.executable, "-B", str(HERE / "libview.py"), *args, "--json"], capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        sys.exit(r.stderr or r.stdout)
    return json.loads(r.stdout)


def parse_stat(text: str, p: dict) -> dict:
    cells = []
    for count, area, name in re.findall(r"^\s+(\d+)\s+([\d.eE+-]+)\s+(\S+)\s*$", text, re.M):
        if name.startswith(p["prefix"]) and name.endswith(p["suffix"]) and not name.startswith("$"):
            cells.append({"cell": pdks.short_of(p, name), "count": int(count), "area": float(area)})
    chip = re.search(r"Chip area for module '[^']*':\s*([\d.]+)", text)
    seq = re.search(r"sequential elements:\s*([\d.]+)", text)
    return {"cells": sorted(cells, key=lambda c: -c["count"]), "area": float(chip.group(1)) if chip else sum(c["area"] for c in cells),
            "seq_area": float(seq.group(1)) if seq else 0.0}


def parse_log(text: str, p: dict) -> dict:
    """The longest combinational path as ABC's `stime -p` printed it (the last report in the log)."""
    reports = [m for m in re.finditer(r"ABC: WireLoad = .*?Delay =\s*([\d.]+) ps", text)]
    if not reports:
        return {"delay_ps": 0.0, "levels": 0, "path": [], "start": "", "end": ""}
    last = reports[-1]
    tail = text[last.end():]
    stop = re.search(r"ABC: Start-point = \S+ \((.*?)\)\.\s+End-point = \S+ \((.*?)\)\.", tail)
    path = []
    for line in tail[:stop.start() if stop else 0].split("\n"):
        m = re.match(r"ABC: Path\s+\d+ --\s+\d+ : \d+\s+\d+\s+(\S+)\s+A =\s*[\d.]+\s+Df =\s*([\d.]+)", line)
        if m and m.group(1) != "pi":
            path.append({"cell": pdks.short_of(p, m.group(1)), "at_ps": float(m.group(2))})

    def tidy(name: str) -> str:
        name = name.replace("\\", "").replace(" ", "")
        return "一个内部节点" if name.startswith("$") else name
    return {"delay_ps": float(last.group(1)), "levels": len(path), "path": path,
            "start": tidy(stop.group(1)) if stop else "", "end": tidy(stop.group(2)) if stop else ""}


def flop_timing(p: dict, corner: str) -> dict:
    """Clock-to-Q and setup of the plain D flip-flop in this corner, from the library itself (tools/libview.py)."""
    out = {}
    for m in libview("corners", p["flop"], "--pdk", p["key"])["metrics"]:
        for c in m["corners"]:
            if c and c["tag"] == corner:
                out[m["key"]] = c["value"] * 1000.0            # ns → ps
    return {"tcq_ps": max(out["clk_to_q_rise"], out["clk_to_q_fall"]), "tsu_ps": max(out["setup_rise"], out["setup_fall"])}


def summary(log: str, stat: str, corner: str, p: dict) -> dict:
    s = parse_stat(stat, p)
    s.update(parse_log(log, p))
    census = libview("census", corner, "--pdk", p["key"])
    seq_funcs = {f for k in census["kinds"] if k["kind"] in ("ff", "latch", "cg") for f in k["function_names"]}
    kinds: dict[str, int] = {}
    for c in s["cells"]:
        base, _ = pdks.split_drive(p, c["cell"])
        c["base"] = base
        if base in seq_funcs:
            kinds[base] = kinds.get(base, 0) + c["count"]
    s["flops"] = [{"cell": k, "what": WHAT.get(k, ""), "count": v} for k, v in sorted(kinds.items(), key=lambda kv: -kv[1])]
    s["seq_cell_area"] = sum(c["area"] for c in s["cells"] if c["base"] in kinds)
    s["n_cells"] = sum(c["count"] for c in s["cells"])
    s["n_flops"] = sum(f["count"] for f in s["flops"])
    s["corner"] = corner
    s["pdk"] = p["key"]
    if s["delay_ps"]:
        t = flop_timing(p, corner)
        s.update(t)
        s["period_ps"] = t["tcq_ps"] + s["delay_ps"] + t["tsu_ps"]
        s["fmax_mhz"] = 1e6 / s["period_ps"]
    return s


def main(argv: list[str]) -> int:
    def opt(name, default=""):
        return argv[argv.index(name) + 1] if name in argv else default
    files = [a for k, a in enumerate(argv) if not a.startswith("--") and (k == 0 or argv[k - 1] not in ("--name", "--corner", "--pdk"))]
    if len(files) != 2:
        print(__doc__)
        return 2
    corner = opt("--corner", "tt")
    p = pdks.get(opt("--pdk", "sky130"))
    s = summary(Path(files[0]).read_text(errors="replace"), Path(files[1]).read_text(errors="replace"), corner, p)
    s["name"] = opt("--name", Path(files[0]).stem)
    if "--json" in argv:
        print(json.dumps(s, ensure_ascii=False))
        return 0
    side = s["area"] ** 0.5
    print(f"{s['name']} → {p['library']}（{p['node']}），工艺角 {corner}（{SPEED.get(corner, corner)}：{p['cond'].get(corner, '')}）")
    print(f"标准单元 {s['n_cells']} 个，面积 {s['area']:,.0f} µm²（{s['area'] / 1e6:.4f} mm²，相当于边长 {side:.0f} µm 的正方形）")
    if s["n_flops"]:
        what = "，".join(f"{f['cell']} × {f['count']}" + (f"（{f['what']}）" if f["what"] else "") for f in s["flops"])
        print(f"其中时序单元 {s['n_flops']} 个，占面积的 {100 * s['seq_cell_area'] / s['area']:.0f}%：{what}")
    shown = s["cells"] if "--cells" in argv else s["cells"][:6]
    print(("用到的单元：" if "--cells" in argv else f"用得最多的（共 {len(s['cells'])} 种）：") + "，".join(f"{c['cell']} × {c['count']}" for c in shown))
    if s["delay_ps"]:
        print(f"最长的组合路径：{s['levels']} 级单元，{s['delay_ps']:,.0f} ps（{s['start']} → {s['end']}）")
        print(f"加上触发器的时钟到输出 {s['tcq_ps']:.0f} ps 和建立时间 {s['tsu_ps']:.0f} ps：周期至少 {s['period_ps'] / 1000:.2f} ns，约 {s['fmax_mhz']:.0f} MHz（综合后的估计，没有算连线和时钟树）")
        if "--path" in argv:
            prev = 0.0
            for k, q in enumerate(s["path"], 1):
                print(f"  {k:>3}  {q['cell']:<12} +{q['at_ps'] - prev:6.0f} ps   累计 {q['at_ps']:7.0f} ps")
                prev = q["at_ps"]
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
