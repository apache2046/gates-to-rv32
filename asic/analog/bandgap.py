#!/usr/bin/env python3
"""带隙基准：一个不随温度变的电压，怎样调出来，怎样会起不来。

    python3 bandgap.py temp        ref 随温度的变化，给出每度多少 ppm（make bandgap）
    python3 bandgap.py r2          电阻 R2 换几个长度，各量一条温度曲线（make bandgap-r2）
    python3 bandgap.py states      强迫两条支路流一样的电流，看 a、b 哪边高（make bandgap-states）
    python3 bandgap.py start       通电之后 ref 起不起得来（make bandgap-start，加 DUT=bugs/bandgap_nostart.spice 换成没有启动电路的）
    python3 bandgap.py wait        没有启动电路，一直等下去会怎样（make bandgap-wait）
    python3 bandgap.py line        电源从 1.0 V 到 3.6 V，ref 变多少（make bandgap-line）
    python3 bandgap.py mc          24 颗芯片，每颗的管子都有一点随机的差别（make bandgap-mc）
    python3 bandgap.py ghost       换一种电阻，求解器会报出不可能的解（make bandgap-ghost）

环境变量 DUT 换一份电路文件。加 --json 只输出数据，画图用。
"""
from __future__ import annotations

import json
import math
import os
import re
import statistics
import sys

from anlib import MODELS, at, crossings, deck, parallel, run, slim

DUT = os.environ.get("DUT") or "bandgap.spice"
NOSTART = "bugs/bandgap_nostart.spice"
TARGET = 1.23                                    # 伏。差几毫伏的事由温度曲线去查，这里允许 ±5%


def sweep(r2: float = 312, corner: str = "tt", dut: str = DUT) -> tuple[list[float], list[float], list[float], list[float]]:
    """温度从 -40 到 125 度，每 5 度一个点：温度、ref、电源电流（安）、节点 b。"""
    name = f"bg_{r2:g}_{corner}"
    r = run(deck(f'.include "{dut}"', "Vdd vdd 0 3.3", f"x1 ref vdd bandgap r2={r2}", corner=corner,
                 control=["dc temp -40 125 5", f"wrdata build/{name}.txt v(ref) i(vdd) v(x1.b)"]), name)
    t, ref, i, b = r.data(f"{name}.txt")
    return t, ref, [-x for x in i], b


def quality(t: list[float], ref: list[float]) -> tuple[float, float]:
    """最高和最低差多少伏；再除以平均值和温度范围，就是数据手册里的 ppm/°C。"""
    spread = max(ref) - min(ref)
    return spread, 1e6 * spread / statistics.mean(ref) / (t[-1] - t[0])


def temp(js: bool) -> None:
    t, ref, i, _ = sweep()
    spread, ppm = quality(t, ref)
    if js:
        print(json.dumps({"t": t, "ref": ref}))
        return
    pick = (-40, 0, 25, 50, 85, 125)
    print("电源 3.3 V，R1 长 32 µm，R2 长 312 µm")
    print("  温度 °C  " + "".join(f"{x:>9}" for x in pick))
    print("  ref   V  " + "".join(f"{at(t, ref, x):9.4f}" for x in pick))
    print(f"最高减最低 {1000 * spread:.1f} mV，平均每度 {ppm:.0f} ppm；自己用掉 {1e6 * at(t, i, 25):.1f} µA")


def r2_table(js: bool) -> None:
    sizes = (272, 292, 312, 332, 352)
    rows = parallel(sweep, sizes)
    if js:
        print(json.dumps({"t": rows[0][0], "ref": {str(s): r[1] for s, r in zip(sizes, rows)}}))
        return
    print("  R2 µm   -40 °C    25 °C   125 °C     最高减最低    每度")
    for s, (t, ref, _, _) in zip(sizes, rows):
        spread, ppm = quality(t, ref)
        print(f"  {s:>4}   {at(t, ref, -40):.4f}   {at(t, ref, 25):.4f}   {at(t, ref, 125):.4f} V  {1000 * spread:6.1f} mV  {ppm:4.0f} ppm")


def states(js: bool) -> None:
    """拿掉放大器和电流镜，只留两条支路，灌进一样的电流。b 比 a 低，放大器就会让电流变大；b 比 a 高，就让电流变小。"""
    r = run(deck("Ia 0 a 0", "Ib 0 b 0",
                 "XQ1 0 0 a sky130_fd_pr__pnp_05v5_W3p40L3p40 m=1", "XR1 b e2 0 sky130_fd_pr__res_high_po w=1 l=32", "XQ2 0 0 e2 sky130_fd_pr__pnp_05v5_W3p40L3p40 m=8",
                 control=["let k = 0", "dowhile k <= 100", "let cur = k * 0.1u", "alter ia = $&cur", "alter ib = $&cur", "op", 'echo "ROW $&cur $&v(a) $&v(b)"', "let k = k + 1", "end"]), "bg_states")
    rows = r.rows("ROW")
    cur, diff = [1e6 * x[0] for x in rows], [1000 * (x[2] - x[1]) for x in rows]
    if js:
        print(json.dumps({"i": cur, "d": diff}))
        return
    print("  每条支路 µA   b 减 a，mV   放大器会让电流")
    for x in (0, 0.1, 0.5, 1, 2, 4, 5, 6, 8, 10):
        d = at(cur, diff, x)
        print(f"  {x:>8}   {0 if abs(d) < 1e-3 else d:11.1f}      {'不动' if abs(d) < 1e-3 else '变大' if d < 0 else '变小'}")
    print(f"两边一样高的地方有两处：0 µA，和 {crossings(cur, diff, 0)[0]:.2f} µA")


def power_up(ramp: float, stop: float, dut: str, tag: str = "", options: str = "") -> tuple[list[float], list[float]]:
    """电源在 ramp 秒内升到 3.3 V，返回 ref 的波形。"""
    name = f"bg_start_{ramp:g}{tag}"
    r = run(deck(f'.include "{dut}"', options, f"Vdd vdd 0 PWL(0 0 {ramp} 3.3)", "x1 ref vdd bandgap",
                 control=[f"tran {stop / 5000} {stop} uic", f"wrdata build/{name}.txt v(ref)"]), name)
    return tuple(r.data(f"{name}.txt"))


def start(js: bool) -> None:
    if js:
        good, dead = parallel(lambda c: power_up(100e-6, 400e-6, c[0], c[1]), (("bandgap.spice", "_good"), (NOSTART, "_dead")))
        print(json.dumps(dict(zip(("t", "ref", "t2", "ref2"), slim(*good) + slim(*dead)))))
        return
    ok = True
    for ramp in (10e-6, 100e-6, 1e-3):
        stop = 4 * ramp + 1e-3
        t, ref = power_up(ramp, stop, DUT)
        end, up = ref[-1], abs(ref[-1] / TARGET - 1) < 0.05
        ok &= up
        late = max([x for x, v in zip(t, ref) if abs(v / end - 1) > 0.005], default=0)
        print(f"  电源用 {1e6 * ramp:>4.0f} µs 升到 3.3 V，{1e3 * stop:.1f} ms 时 ref = {end:.4f} V，" + (f"{1e6 * late:.0f} µs 以后一直在 ±0.5% 以内" if up else "不对"))
    print("PASS  三种上电速度，ref 都停在 1.23 V 附近" if ok else "FAIL  ref 没有停在 1.23 V 附近")
    sys.exit(0 if ok else 1)


def wait(js: bool) -> None:
    """gmin 是仿真器给每个 PN 结偷偷并上的电导。电流小到皮安级时，流的主要就是它。"""
    def one(c):
        gmin, stop = c
        t, ref = power_up(100e-6, stop, NOSTART, f"_wait{gmin:g}", f".option gmin={gmin} abstol=1e-16 reltol=1e-4")
        return gmin, at(t, ref, 5e-3), next((x for x, v in zip(t, ref) if v > 1.0), None)
    print("  没有启动电路，25 °C")
    print("  gmin（西门子）   5 ms 时的 ref   自己醒过来")
    for gmin, early, up in parallel(one, ((1e-12, 5), (1e-13, 20), (1e-14, 60), (1e-15, 60))):
        print(f"  {gmin:>8.0e}        {early:6.2f} V        " + (f"{up:.3g} s 以后" if up else "一直没有"))


def line(js: bool) -> None:
    r = run(deck(f'.include "{DUT}"', "Vdd vdd 0 3.3", "x1 ref vdd bandgap", control=["dc Vdd 3.6 1.0 -0.02", "wrdata build/bg_line.txt v(ref)"]), "bg_line")
    v, ref = (x[::-1] for x in r.data("bg_line.txt"))
    if js:
        print(json.dumps({"v": v, "ref": ref}))
        return
    for x in (1.0, 1.5, 2.0, 2.4, 2.7, 3.0, 3.3, 3.6):
        print(f"  电源 {x:.1f} V：ref = {at(v, ref, x):.4f} V")
    print(f"从 2.7 V 到 3.6 V，电源每变 1 V，ref 变 {1000 * (at(v, ref, 3.6) - at(v, ref, 2.7)) / 0.9:.1f} mV")


def one_chip(seed: int) -> float:
    return run(deck(f'.include "{DUT}"', f".option seed={seed}", "Vdd vdd 0 3.3", "x1 ref vdd bandgap", corner="mm", control=["op", "print v(ref)"]), f"bg_mc_{seed}").meas["v(ref)"]


def mc(js: bool) -> None:
    s = sorted(parallel(one_chip, range(1, 25)))
    if js:
        print(json.dumps(s))
        return
    print("24 颗芯片，25 °C，ref（V），从小到大：")
    for k in range(0, 24, 8):
        print("  " + "  ".join(f"{x:.3f}" for x in s[k:k + 8]))
    corners = [at(t, ref, 25) for t, ref, _, _ in parallel(lambda c: sweep(corner=c), ("tt", "ss", "ff", "sf", "fs"))]
    print(f"平均 {statistics.mean(s):.3f} V，标准差 {1000 * statistics.stdev(s):.0f} mV")
    print(f"换五个工艺角、不加随机差别：最高和最低只差 {1000 * (max(corners) - min(corners)):.1f} mV")


def ghost(js: bool) -> None:
    """bugs/bandgap_ghost.spice 和 bandgap.spice 只差电阻：每方块 2000 欧的那种，所以短得多。七个工艺角、四个 R2、34 个温度，各求一遍直流解。"""
    for name, dut, base in (("每方块 325 Ω 的电阻，R1 长 32 µm ", "bandgap.spice", 312), ("每方块 2000 Ω 的电阻，R1 长 5.3 µm", "bugs/bandgap_ghost.spice", 50)):
        jobs = [(round(base * k, 1), c, dut) for c in ("tt", "ss", "ff", "sf", "fs", "hh", "ll") for k in (0.92, 1, 1.08, 1.16)]
        points = [(job[1], *row) for job, d in zip(jobs, parallel(lambda j: sweep(*j), jobs)) for row in zip(*d)]
        wrong = [p for p in points if not 1.05 < p[2] < 1.45]
        print(f"{name}：{len(points)} 个直流解里 {len(wrong)} 个不对")
        if wrong:
            c, t, ref, i, b = min(wrong, key=lambda p: p[4])
            print(f"  这些点的 ref 从 {min(p[2] for p in wrong):.1f} V 到 {max(p[2] for p in wrong):.1f} V；最离谱的一个（{c}，{t:.0f} °C）节点 b = {b:.0f} V，电源电流 {1e3 * i:.0f} mA")
    text = (MODELS / "models/combined_models/continuous/models_resistors.spice").read_text(encoding="utf-8")
    p = {k: float(v) for k, v in re.findall(r"(bp2|bq2|bp22|bp23) = (\S+)", text[text.index(".subckt  sky130_fd_pr__res_xhigh_po"):][:900])}
    leff = 5.3 - 0.0592
    k = p["bq2"] / leff * (1 + p["bp22"] + p["bp23"] * min(0.2, leff - 0.5) * math.log(leff))
    print(f"第二种电阻的模型：阻值 ∝ {1 - p['bp2']:.4f} - {-p['bp2']:.4f} × √(1 + ({k:.4f} V)²)，V 是两端的电压；{math.sqrt(((1 - p['bp2']) / p['bp2']) ** 2 - 1) / k:.0f} V 时是 0，再大就是负的")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "temp"
    table = {"temp": temp, "r2": r2_table, "states": states, "start": start, "wait": wait, "line": line, "mc": mc, "ghost": ghost}
    if what not in table:
        sys.exit(__doc__)
    table[what]("--json" in sys.argv)
