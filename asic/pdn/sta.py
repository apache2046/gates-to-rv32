#!/usr/bin/env python3
"""把整颗处理器的几组时序结果列出来。结果是 OpenSTA 在做完的版图上算的，存在 data/ 里；要重算就 make data。只用标准库。

    python3 sta.py volts            电压低一点，最慢的路慢多少（make volts）
    python3 sta.py share            处理器里的线，有多少电容是和邻居之间的（make share）
    python3 sta.py miller           耦合电容乘 0、1、2、3，再加上时间窗口（make miller）
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def rows(name: str) -> list[dict]:
    with open(DATA / name) as f:
        return list(csv.DictReader(f))


def fit(points: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    """周期 = K V ÷ (V - Vt)^a，三个常数让各点的相对误差平方和最小。返回 (K, Vt, a, 最大相对误差)。"""
    best = (9e9,)
    for i in range(20, 111):
        vt = i / 100
        if vt >= min(v for v, _ in points) - 0.05:
            break
        for j in range(100, 261, 2):
            a = j / 100
            shape = [v / (v - vt) ** a / t for v, t in points]
            k = sum(shape) / sum(s * s for s in shape)
            err = sum((k * s - 1) ** 2 for s in shape)
            if err < best[0]:
                best = (err, k, vt, a, max(abs(k * s - 1) for s in shape))
    return best[1:]


def slowdown(volts: float, base: float = 1.60) -> float:
    """电压是 volts 时，最慢的路是 base 伏时的几倍（慢工艺角，-40 °C，用上面的式子插值）。"""
    k, vt, a, _ = fit([(float(r["volt"]), float(r["min_period_ns"])) for r in rows("rv32_volts.csv") if (r["corner"], r["temp_C"]) == ("ss", "-40")])
    return (volts / (volts - vt) ** a) / (base / (base - vt) ** a)


def cmd_volts() -> int:
    print("触发器到触发器最慢的一条路，同一份版图，只换工艺库的电压：")
    print("  工艺角    温度      电压      最短周期     每低 0.1 V 约慢")
    last = None
    for r in rows("rv32_volts.csv"):
        key, v, t = (r["corner"], r["temp_C"]), float(r["volt"]), float(r["min_period_ns"])
        slope = f"{((last[2] / t) ** (0.1 / (v - last[1])) - 1) * 100:5.0f}%" if last and last[0] == key else ""
        print(f"    {r['corner']}     {r['temp_C']:>4} °C    {v:.2f} V    {t:7.3f} ns     {slope}")
        last = (key, v, t)
    k, vt, a, err = fit([(float(r["volt"]), float(r["min_period_ns"])) for r in rows("rv32_volts.csv") if (r["corner"], r["temp_C"]) == ("ss", "-40")])
    print(f"ss、-40 °C 的六个点可以写成 周期 = {k:.2f} × V ÷ (V - {vt:.2f})^{a:.2f}，最多差 {err * 100:.1f}%")
    print(f"按它算，1.60 V 再低 16 mV：慢 {(slowdown(1.584) - 1) * 100:.1f}%；再低 50 mV：慢 {(slowdown(1.55) - 1) * 100:.0f}%")
    return 0


def cmd_share() -> int:
    w = {r["key"]: float(r["value"]) for r in rows("rv32_wire.csv")}
    wire = w["ground_pF"] + w["couple_pF"]
    print(f"{w['nets']:,.0f} 根线，一共 {w['length_um'] / 1000:.0f} mm。线自己的电容 {wire:.1f} pF，其中和别的线之间的 {w['couple_pF']:.1f} pF，占 {w['couple_pF'] / wire * 100:.1f}%；单元的输入脚 {w['pins_pF']:.1f} pF")
    print("一根线的电容里，和邻居之间的占几成（每个 █ 是 60 根）：")
    h = [(float(r["share_from"]), int(r["nets"])) for r in rows("rv32_share.csv")]
    for a in range(0, 20, 2):
        n = h[a][1] + h[a + 1][1]
        print(f"  {h[a][0] * 100:3.0f} – {h[a][0] * 100 + 10:3.0f}%   {n:5d}  {'█' * round(n / 60)}")
    print("贴得最紧的几对：")
    print("  两根线                      各长多少 µm         之间的电容    占前一根全部负载的")
    seen = set()
    for r in rows("rv32_top.csv"):
        pair = frozenset((r["victim"], r["aggressor"]))
        if pair in seen or len(seen) == 4:
            continue
        seen.add(pair)
        print(f"  {r['victim']:<8} {r['aggressor']:<14}   {float(r['victim_um']):7.0f}  {float(r['aggressor_um']):7.0f}     {float(r['coupling_fF']):6.2f} fF       {float(r['share']) * 100:4.0f}%")
    return 0


def cmd_miller() -> int:
    zh = {"max_ss_100C_1v60": "最慢 ss 100 °C 1.60 V", "nom_tt_025C_1v80": "典型 tt  25 °C 1.80 V", "min_ff_n40C_1v95": "最快 ff -40 °C 1.95 V"}
    r = rows("rv32_miller.csv")
    print("触发器之间最慢的路要多长的周期（ns）。耦合电容乘上一个倍数，再当成对地的电容：")
    print("  工艺角                    × 0      × 1      × 2      × 3      只给可能同时动的乘 2")
    for c in dict.fromkeys(x["corner"] for x in r):
        p = {x["factor"]: float(x["min_period_ns"]) for x in r if x["corner"] == c}
        s = next(float(x["share_overlapping"]) for x in r if x["corner"] == c and x["factor"] == "window")
        print(f"  {zh[c]}   " + "  ".join(f"{p[k]:7.3f}" for k in "0123") + f"     {p['window']:7.3f}（占耦合电容的 {s * 100:.0f}%）")
    print("全部的路（连进出芯片的），时钟 20 ns，最差还剩多少余量（ns）：")
    for c in dict.fromkeys(x["corner"] for x in r):
        p = {x["factor"]: float(x["all_setup_slack_ns"]) for x in r if x["corner"] == c}
        print(f"  {zh[c]}   " + "  ".join(f"{p[k]:+7.3f}" for k in "0123") + f"     {p['window']:+7.3f}{'  ★ 不够了' if p['window'] < 0 else ''}")
    hold = {x["factor"]: float(x["hold_slack_ns"]) for x in r if x["corner"].startswith("min_ff") and x["hold_slack_ns"]}
    print("流程和 OpenSTA 默认用 × 1：把每个邻居都当成不动的")
    print(f"hold 怕的是路变快，也就是邻居同向。最快的工艺角，最差的 hold 余量：× 1 {hold['1']:+.3f} ns，× 0 {hold['0']:+.3f} ns")
    return 0


if __name__ == "__main__":
    sys.exit(globals()[f"cmd_{sys.argv[1] if len(sys.argv) > 1 else 'volts'}"]())
