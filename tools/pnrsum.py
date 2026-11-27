#!/usr/bin/env python3
"""pnrsum —— 把 nextpnr 的报告压成几行：用了多少资源、最高能跑多快、最慢的那条路径从哪到哪、时间花在了哪里。

用法：python3 tools/pnrsum.py build/report.json [--path] [--json] [--nolimit]
  --path     把关键路径途经的信号列出来（只列有名字的）
  --nolimit  不和要求的频率比较（make fmax 用：那里的目标是故意定得够不着的）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RESOURCES = [("TRELLIS_COMB", "LUT4"), ("TRELLIS_FF", "触发器"), ("DP16KD", "块 RAM"), ("TRELLIS_RAMW", "分布式 RAM 写口"),
             ("ICESTORM_LC", "逻辑单元"), ("ICESTORM_RAM", "块 RAM")]


def tidy(name: str) -> str:
    """A readable signal name: drop the cell-mapping suffixes yosys / nextpnr append."""
    name = re.sub(r"\\$|\\w+", "", name)
    name = re.sub(r"_(TRELLIS_FF|LUT4|PFUMX|L6MUX21|CCU2C|DP16KD|TRELLIS_DPR16X4)_.*$", "", name)
    name = re.sub(r"_(DO[AB]\d+|DI|Q|Z|F|OFX|COUT|S\d)(_.*)?$", "", name)
    return name


# 路径两头接在单元的哪个引脚上：常见的几种给个说法，其余照原样打印
PINS = [(r"DO[AB]\d+", "数据输出"), (r"Q", "输出"), (r"DI|M|DI[AB]\d+", "数据输入"), (r"CE|CE[AB]|OCE[AB]", "时钟使能"), (r"LSR|RST[AB]", "同步复位"),
        (r"AD[AB]\d+|WAD\d|RAD\d", "地址"), (r"WE|WE[AB]|WRE", "写使能")]


def pin(name: str) -> str:
    for pat, what in PINS:
        if re.fullmatch(pat, name):
            return f"{name}：{what}"
    return name


def summary(report: dict) -> dict:
    clock, fmax = max(report["fmax"].items(), key=lambda kv: -kv[1]["achieved"])[0], None
    clock = min(report["fmax"], key=lambda k: report["fmax"][k]["achieved"])
    fmax = report["fmax"][clock]
    paths = [p for p in report["critical_paths"] if "<async>" not in p["to"] and "<async>" not in p["from"]]
    worst = None
    for p in paths:
        total = sum(s["delay"] for s in p["path"])
        half = ("negedge" in p["from"]) != ("negedge" in p["to"])
        need = total * (2 if half else 1)                      # a half-cycle path needs twice its delay as the period
        if worst is None or need > worst["need"]:
            segs = p["path"]
            logic = sum(s["delay"] for s in segs if s["type"] != "routing")
            names, seen = [], set()
            for s in segs:
                for cell in (s["from"]["cell"], s["to"]["cell"]):
                    n = tidy(cell)
                    if n not in seen:
                        seen.add(n)
                        names.append(n)
            worst = {"need": need, "total": total, "half": half, "logic": logic, "routing": total - logic, "levels": sum(1 for s in segs if s["type"] == "logic"),
                     "start": tidy(segs[0]["from"]["cell"]), "end": tidy(segs[-1]["to"]["cell"]), "names": names,
                     "start_pin": segs[0]["from"]["port"], "end_pin": segs[-1]["to"]["port"],
                     "segs": [[sg["type"], round(sg["delay"], 3)] for sg in segs],
                     "first": segs[0]["delay"] if segs[0]["type"] == "clk-to-q" else 0.0,
                     "edges": ("下降沿" if "negedge" in p["from"] else "上升沿") + " → " + ("下降沿" if "negedge" in p["to"] else "上升沿")}
    util = {k: v["used"] for k, v in report["utilization"].items() if v["used"]}
    avail = {k: v["available"] for k, v in report["utilization"].items()}
    return {"fmax": fmax["achieved"], "constraint": fmax["constraint"], "path": worst, "util": util, "avail": avail}


def main(argv: list[str]) -> int:
    rep = json.loads(Path(argv[0]).read_text())
    s = summary(rep)
    if "--json" in argv:
        print(json.dumps(s, ensure_ascii=False))
        return 0
    print("资源：" + "，".join(f"{name} {s['util'][key]} / {s['avail'][key]}" for key, name in RESOURCES if key in s["util"]))
    ok = "达到" if s["fmax"] >= s["constraint"] else "没有达到"
    print(f"最高频率：{s['fmax']:.1f} MHz" + ("" if "--nolimit" in argv else f"（{ok}要求的 {s['constraint']:.0f} MHz）"))
    p = s["path"]
    if p:
        note = "；只有半个周期可用" if p["half"] else ""
        c2q = sum(d for t, d in p["segs"] if t == "clk-to-q")
        luts = sum(d for t, d in p["segs"] if t == "logic")
        print(f"最慢的路径：{p['total']:.2f} ns（{p['edges']}{note}）= 时钟到输出 {c2q:.2f} + {p['levels']} 级逻辑单元 {luts:.2f} + 连线 {p['routing']:.2f}")
        print(f"  起点  {p['start']}（{pin(p['start_pin'])}）")
        print(f"  终点  {p['end']}（{pin(p['end_pin'])}）")
        if "--path" in argv:
            mid = [n for n in p["names"][1:-1] if n not in (p["start"], p["end"])]
            shown, last = [], None
            for n in mid:
                base = re.sub(r"[\[.]\d+\]?$", "", n)
                if base != last:
                    shown.append(base)
                    last = base
            if shown:
                print("  途经  " + " → ".join(shown[:10]) + (" → …" if len(shown) > 10 else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
