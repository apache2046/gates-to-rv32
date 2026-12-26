#!/usr/bin/env python3
"""一根细线能把数据送多远？把线切成许多小段，每段一个电阻、一个电容（RC 梯形网络），送一个孤零零的 1 过去，看另一头还剩多高。

    python3 reach.py                     0.5 到 4 mm 各剩多少，最远能走多远
    python3 reach.py rate=32 w=0.8       换速率、换线宽（µm）
    python3 reach.py --rate              同一根线，每秒送得越多，走得越近
    python3 reach.py --scale             线画细、画粗，最远距离和总带宽怎么变
    python3 reach.py --spice             同一根线交给 ngspice 再算一遍，还顺便加上电感（没装 ngspice 就跳过）
    python3 reach.py --json              波形，给页面上的图用

为什么只送一个 1：对只有电阻电容的线来说，一长串 0 里夹一个 1 是最难的图案。它在接收端的峰值是 p（满幅算 1），
反过来一长串 1 里夹一个 0，最低也只能降到 1 − p。两者之间的距离 2p − 1 就是眼图最坏时张开的高度；p 不到一半，眼就闭上了。
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys

from common import BUILD, inputs, table

SEG = 40                                                            # 切成几段；再多，结果只在第三位小数上变


def resistance(p: dict) -> float:
    return p["rho"] / (p["w"] * p["t"]) * 1000                      # Ω/mm


def pulse(p: dict, length: float, bits: int = 8, steps: int = 200) -> tuple[list[float], list[float]]:
    """送一个 1，返回接收端的（时间 ps，电压，满幅 = 1）。每一小步解一个三对角方程组（梯形公式）。"""
    ui = 1000 / p["rate"]                                           # 一位多少 ps
    dt = ui / steps
    r, c = resistance(p) * length / SEG / 1000, p["c"] * length / SEG * 1000    # 每段：kΩ，fF（相乘正好是 ps）
    g = [1000 / max(p["rs"], .01)] + [1 / r] * SEG                  # g[k]：第 k 个节点左边那个电阻的电导，1/kΩ
    cap = [c / 2] + [c] * (SEG - 1) + [c / 2 + 1000 * p["cl"]]
    n = SEG + 1
    diag = [2 * cap[k] / dt + g[k] + (g[k + 1] if k < SEG else 0) for k in range(n)]
    low = [0.0] * n                                                 # 消元只要做一次，以后每步只回代
    d = diag[:]
    for k in range(1, n):
        low[k] = g[k] / d[k - 1]
        d[k] = diag[k] - low[k] * g[k]
    v, ts, out = [0.0] * n, [0.0], [0.0]
    for s in range(1, bits * steps + 1):
        src = (1.0 if s <= steps else 0.0) + (1.0 if s - 1 < steps else 0.0)          # 这一步开头和结尾的输入之和
        b = []
        for k in range(n):
            flow = -(g[k] + (g[k + 1] if k < SEG else 0)) * v[k] + (g[k] * v[k - 1] if k else 0) + (g[k + 1] * v[k + 1] if k < SEG else 0)
            b.append(2 * cap[k] / dt * v[k] + flow + (g[0] * src if k == 0 else 0))
        for k in range(1, n):
            b[k] += low[k] * b[k - 1]
        v = b
        v[-1] /= d[-1]
        for k in range(n - 2, -1, -1):
            v[k] = (v[k] + g[k + 1] * v[k + 1]) / d[k]
        ts.append(s * dt)
        out.append(v[-1])
    return ts, out


def peak(p: dict, length: float) -> float:
    return max(pulse(p, length, bits=5, steps=60)[1])


def halve(good, lo: float, hi: float, rounds: int = 14) -> float:
    """good(lo) 成立、good(hi) 不成立，对半找到分界的地方。"""
    for _ in range(rounds):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if good(mid) else (lo, mid)
    return lo


def longest(p: dict) -> float:
    """眼图最坏时还张得开 p["eye"] 的最长距离（mm）。"""
    need, hi = (1 + p["eye"]) / 2, 0.5
    if peak(p, 0.01) < need:
        return 0.0
    while peak(p, hi) >= need and hi < 200:
        hi *= 2
    return halve(lambda x: peak(p, x) >= need, hi / 2 if hi > .5 else 0.01, hi)


def fastest(p: dict, length: float) -> float:
    """这么长的线，眼图还张得开时最快多少 Gbit/s。"""
    need = (1 + p["eye"]) / 2
    return halve(lambda q: peak({**p, "rate": q}, length) >= need, 0.1, 2000, 20)


def spice(p: dict, length: float, coil: bool = False) -> float | None:
    """同一根线写成 ngspice 的网表，返回接收端的峰值。coil：每段再串一个电感。没有 ngspice 返回 None。"""
    exe = shutil.which("ngspice") or shutil.which("/opt/homebrew/bin/ngspice") or shutil.which("/usr/local/bin/ngspice")
    if not exe:
        return None
    ui, r, c = 1000 / p["rate"], resistance(p) * length / SEG, p["c"] * length / SEG
    ind = 1 / (299.8 ** 2 / 4.1 * p["c"] * 1e-3) * length / SEG if coil else 1e-9                    # nH：电感乘电容由光在氧化物里的速度定死
    net = ["* 中介层上的一根线：驱动器内阻、一段段电阻电容（和电感）、接收端的电容", f"vin in 0 pwl(0 0 1p 1 {ui}p 1 {ui + 1}p 0)", f"rs in n0 {p['rs']}", f"c0 n0 0 {c / 2}p"]
    for k in range(1, SEG + 1):
        net += [f"r{k} n{k - 1} m{k} {r}", f"l{k} m{k} n{k} {ind}n", f"c{k} n{k} 0 {c / 2 if k == SEG else c}p"]
    net += [f"cl n{SEG} 0 {p['cl']}p", ".control", f"tran {ui / 200}p {5 * ui}p", f"meas tran top max v(n{SEG})", 'echo "TOP $&top"', "quit", ".endc", ".end", ""]
    BUILD.mkdir(exist_ok=True)
    deck = BUILD / f"line_{length:g}mm{'_l' if coil else ''}.sp"
    deck.write_text("\n".join(net), encoding="utf-8")
    text = subprocess.run([exe, "-b", str(deck)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    return float(next(t for t in text.splitlines() if t.startswith("TOP")).split()[1])


def scale(p: dict) -> None:
    """只看线本身：驱动器和接收端都当成理想的，厚度跟着宽度一起放大缩小。"""
    out = []
    for k in (.5, 1, 2):
        q = {**p, "w": p["w"] * k, "t": p["t"] * k, "rs": 0, "cl": 0}
        per, two = 1000 / (2 * q["w"]), fastest(q, 2.0)
        out.append([f"{q['w']:g} × {q['t']:g}", f"{resistance(q):.3g}", f"{per:.0f}", f"{longest(q):.2f}", f"{two:.0f}", f"{per * two / 8:,.0f}"])
    table(["宽 × 厚 µm", "Ω/mm", "每毫米几根", f"{p['rate']:g}G 最远 mm", "隔 2 mm：每根 Gbit/s", "每毫米一共 GB/s"], out, "l")


def main(argv: list[str]) -> int:
    flags = {a for a in argv if a.startswith("--")}
    p = inputs("reach", [a for a in argv if a not in flags], quiet="--json" in flags)
    ui, r = 1000 / p["rate"], resistance(p)
    if "--json" in flags:
        print(json.dumps({"ui": ui, "wave": {f"{x:g}": [[round(t, 2), round(v, 4)] for t, v in zip(*pulse(p, x, bits=5, steps=40))] for x in (0.5, 1, 2, 3, 4)}}))
        return 0
    if "--rate" in flags:
        table(["每根 Gbit/s", "一位 ps", "最远 mm"], [[f"{q}", f"{1000 / q:.1f}", f"{longest({**p, 'rate': q}):.2f}"] for q in (4, 8, 16, 32, 64)])
        return 0
    if "--scale" in flags:
        scale(p)
        return 0
    print(f"铜线 {p['w']:g} × {p['t']:g} µm：每毫米 {r:.1f} Ω、{p['c']:g} pF；{p['rate']:g} Gbit/s，一位 {ui:.1f} ps")
    out, bad = [], 0
    for x in (0.5, 1, 2, 3, 4):
        top = peak(p, x)
        row = [f"{x:g}", f"{top:.3f}"]
        if "--spice" in flags:
            s = spice(p, x)
            if s is None:
                print("没有找到 ngspice，这一项跳过（装法见“晶体管级仿真”一章）")
                return 0
            row += [f"{s:.3f}", f"{100 * (top / s - 1):+.1f}%", f"{spice(p, x, True):.3f}"]
            bad += abs(top / s - 1) > .02
        else:
            row += [f"{2 * top - 1:.2f}" if 2 * top > 1 else "闭上了"]
        out.append(row)
    if "--spice" in flags:
        table(["线长 mm", "我们算的峰值", "ngspice", "相差", "ngspice，加上电感"], out, "l")
        return 1 if bad else 0
    table(["线长 mm", "单个 1 的峰值", "眼图张开"], out, "l")
    print(f"眼图还张开 {100 * p['eye']:.0f}% 的最远距离：{longest(p):.2f} mm")
    print(f"口算的办法：0.38 × R × C × 长度² 不超过一位的三分之一，得 {math.sqrt(ui / 3 / (.38 * r * p['c'])):.2f} mm")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
