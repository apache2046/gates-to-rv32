#!/usr/bin/env python3
"""把 Liberty 里一个单元的条目按人看的样子列出来。

    python3 entry.py leak nand2_1 a21oi_1      每种输入状态的漏电（make leak）
    python3 entry.py arcs dfrtp_1              有哪些弧：从哪到哪，什么条件，什么极性；约束表取一格（make arcs）
    python3 entry.py family                    触发器一家：多大，几只管子，建立时间，时钟到输出（make family）
"""
from __future__ import annotations

import sys

import net
from lib import delay, load, look, sites

SENSE = {"positive_unate": "同向", "negative_unate": "反向", "non_unate": "两种都有"}
KIND = {"combinational": "延迟", "rising_edge": "时钟上升沿 → 输出", "falling_edge": "时钟下降沿 → 输出", "clear": "清零 → 输出", "preset": "置位 → 输出", "three_state_enable": "从悬空到有值",
        "three_state_disable": "从有值到悬空", "setup_rising": "建立（对上升沿）", "hold_rising": "保持（对上升沿）", "setup_falling": "建立（对下降沿）", "hold_falling": "保持（对下降沿）",
        "recovery_rising": "恢复（撤销复位要早于时钟沿）", "removal_rising": "移除（撤销复位要晚于时钟沿）", "min_pulse_width": "最短脉冲"}


def leak(c: dict) -> None:
    print(f"{c['short']}：平均 {1000 * c['leakage']:.2f} pW")
    for when, v in sorted(c["leak"], key=lambda t: t[1]):
        print(f"  {when.replace('&', ' & '):<28}{1000 * v:8.2f} pW")


def arcs(c: dict) -> None:
    print(f"{c['short']}：{len(c['arcs'])} 组 timing")
    for a in c["arcs"]:
        line = f"  {a['from']:>8} → {a['to']:<8}{KIND.get(a['type'], a['type'])}"
        if a["sense"]:
            line += f"，{SENSE.get(a['sense'], a['sense'])}"
        if a["when"]:
            line += f"，条件 {a['when']}"
        nums = []
        for e, zh in (("rise", "上升"), ("fall", "下降")):
            t = a.get(f"{e}_constraint")
            if t:
                nums.append(f"{zh} {1000 * (look(t, 0.05, 0.05) if t['y'] else look(t, 0.05)):.0f} ps")
        print(line + ("：" + "，".join(nums) + "（两边的边沿都是 50 ps）" if nums and a["type"] != "min_pulse_width" else "：" + "，".join(nums) if nums else ""))


FAMILY = [("dlxtp_1", "锁存器"), ("dfxtp_1", "最普通的"), ("dfrtp_1", "加异步清零"), ("dfstp_1", "加异步置位"), ("dfbbp_1", "清零、置位都有，两个输出"), ("edfxtp_1", "加使能"), ("sdfxtp_1", "加扫描"),
          ("sdfrtp_1", "扫描加清零"), ("sedfxtp_1", "扫描加使能"), ("dlclkp_1", "时钟门控")]


def family(L: dict) -> None:
    print("  单元          格   管子   建立时间 ps   时钟到输出 ps   是什么")
    for n, zh in FAMILY:
        c = L[n]
        clk = next(p for p, q in c["pins"].items() if q["clock"])
        data = "GATE" if n == "dlclkp_1" else "D"
        out = "GCLK" if n == "dlclkp_1" else "Q"
        up = max(look(a[f"{e}_constraint"], 0.05, 0.05) for a in c["arcs"] if a["to"] == data and a["type"].startswith("setup") for e in ("rise", "fall"))
        d = delay(c, clk, out, 0.05, 0.005)
        print(f"  {n:<12}{sites(c):>4}{len(net.read()[n]['fets']):>6}{1000 * up:>12.0f}{1000 * max(d['rise'], d['fall']):>15.0f}         {zh}")
    print("边沿都是 50 ps，输出带 5 fF，两种边沿取慢的")


def main(argv: list[str]) -> int:
    if argv[:1] == ["family"]:
        family(load())
        return 0
    if len(argv) < 2 or argv[0] not in ("leak", "arcs"):
        print(__doc__)
        return 2
    L = load()
    for n in argv[1:]:
        if n not in L:
            sys.exit(f"库里没有 {n}")
        (leak if argv[0] == "leak" else arcs)(L[n])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
