#!/usr/bin/env python3
"""低压差稳压器：3.3 V 进，1.8 V 出。ref 这里用一个理想的 1.23 V 电压源，和带隙基准接到一起见 powerup.py。

    python3 ldo.py static      负载、输入电压变了，输出变多少；输入最低能到多少（make ldo）
    python3 ldo.py step        负载突然从 0.1 mA 变成 10 mA，换四种输出电容（make ldo-step）
    python3 ldo.py loop        信号绕反馈环一圈：还剩几倍，晚了多少（make ldo-loop）
    python3 ldo.py ripple      输入端的波纹漏到输出多少，也就是 PSRR（make ldo-ripple）

加 --json 只输出数据，画图用。
"""
from __future__ import annotations

import json
import sys

from anlib import at, deck, parallel, run, slim

REF = 1.23
CAPS = (("1 µF", "1u", 0.01), ("100 nF", "100n", 0.01), ("10 nF", "10n", 0.001), ("100 pF", "100p", 0.001))     # 名字、容量、电容自己的串联电阻（欧）


def bench(*lines: str, wp: int = 1000, control: list[str], name: str):
    return run(deck('.include "ldo.spice"', "Vdd vdd 0 3.3", f"Vref ref 0 {REF}", f"x1 out vdd ref ldo wp={wp}", *lines, control=control), name)


# ── 慢慢变 ──
def dropout(wp: int, ma: float) -> float:
    """输入从 3.3 V 往下降，输出比原来低 2% 的那一刻，输入比输出高多少伏。"""
    n = f"ldo_drop_{wp}_{ma:g}"
    r = bench(f"IL out 0 {ma}m", wp=wp, control=["dc Vdd 3.3 1.7 -0.005", f"wrdata build/{n}.txt v(out)"], name=n)
    vin, out = r.data(f"{n}.txt")
    k = next(k for k in range(len(vin)) if out[k] < 0.98 * out[0])
    return vin[k] - out[k]


def static(js: bool) -> None:
    r = bench("IL out 0 10m", name="ldo_static",
              control=["dc IL 0 50m 0.5m", "wrdata build/ldo_load.txt v(out)", "dc Vdd 2.4 3.6 0.05", "wrdata build/ldo_line.txt v(out)"])
    i, out = r.data("ldo_load.txt")
    v, out2 = r.data("ldo_line.txt")
    print("  负载 mA   " + "".join(f"{x:>9}" for x in (0, 1, 10, 20, 50)))
    print("  输出 V    " + "".join(f"{at(i, out, x / 1000):9.4f}" for x in (0, 1, 10, 20, 50)))
    print(f"负载调整率：从 0 到 50 mA，输出降了 {1000 * (out[0] - out[-1]):.0f} mV")
    print(f"线性调整率：输入从 3.0 V 到 3.6 V（负载 10 mA），输出变了 {1000 * (at(v, out2, 3.6) - at(v, out2, 3.0)):.2f} mV")
    loads = (1, 10, 20, 50)
    print("低压差（输出低了 2% 时，输入还比输出高多少）")
    print("  负载 mA            " + "".join(f"{x:>8}" for x in loads))
    for wp in (1000, 4000):
        print(f"  调整管宽 {wp} µm   " + "".join(f"{1000 * d:5.0f} mV" for d in parallel(lambda x, wp=wp: dropout(wp, x), loads)))


# ── 突然变 ──
def step(cap: str, esr: float, wp: int = 1000) -> tuple[list[float], list[float]]:
    """10 µs 时负载从 0.1 mA 变成 10 mA，50 µs 时变回来。返回输出的波形。"""
    n = f"ldo_step_{cap}_{esr:g}_{wp}"
    r = bench(f"RE out c {esr}", f"CO c 0 {cap}", "IL out 0 PWL(0 0.1m 10u 0.1m 10.1u 10m 50u 10m 50.1u 0.1m)", wp=wp, control=["tran 20n 90u", f"wrdata build/{n}.txt v(out)"], name=n)
    return tuple(r.data(f"{n}.txt"))


def judge(t: list[float], v: list[float]) -> tuple[float, float, int]:
    """跌了多少伏；负载变了 40 µs 以后还在上下晃多少伏；穿过最终值几次。"""
    before, during = at(t, v, 9e-6), [(a, b) for a, b in zip(t, v) if 10e-6 < a < 50e-6]
    late = [b for a, b in during if a > 45e-6]
    end = sum(late) / len(late)
    turns = sum(1 for (_, p), (_, q) in zip(during, during[1:]) if (p - end) * (q - end) < 0 and abs(p - q) > 1e-6)
    return before - min(b for _, b in during), max(late) - min(late), turns


def step_table(js: bool) -> None:
    waves = parallel(lambda c: step(c[1], c[2]), CAPS)
    if js:
        cut = [[(a, b) for a, b in zip(*w) if 9e-6 < a < 26e-6] for w in waves]                 # 只要负载变大前后的一小段
        print(json.dumps([{"name": c[0], "t": t, "v": v} for c, w in zip(CAPS, cut) for t, v in [slim([a for a, _ in w], [b for _, b in w], n=1500)]]))
        return
    print("负载在 0.1 µs 里从 0.1 mA 变成 10 mA")
    print("  输出电容    最多跌       35 µs 以后还在晃    来回穿过最终值")
    for (name, _, _), w in zip(CAPS, waves):
        dip, swing, turns = judge(*w)
        print(f"  {name:<8}{1000 * dip:7.1f} mV{1000 * swing:20.2f} mV{turns:>15} 次")


# ── 绕一圈 ──
def loop(cap: str, esr: float, load: str = "10m", wp: int = 1000) -> tuple[float, float, float]:
    """在反馈线里插一个交流小信号（VT），比较它两边。返回：低频时的倍数（dB）、降到 1 倍的频率、那时离“正好反过来”还差几度。"""
    n = f"ldo_loop_{cap}_{esr:g}_{load}_{wp}"
    r = bench(f"RE out c {esr}", f"CO c 0 {cap}", f"IL out 0 {load}", wp=wp,
              control=["alter @v.x1.vt[acmag] = 1", "ac dec 40 1 100meg", "let t = -v(x1.fb)/v(x1.in)", "let g = db(t)", "let p = 180/PI*cph(t)", f"wrdata build/{n}.txt g p"], name=n)
    f, g, p = r.data(f"{n}.txt")
    k = next(k for k in range(len(f)) if g[k] < 0)
    return g[0], f[k], 180 + p[k]


def loop_table(js: bool) -> None:
    cases = [(n, c, e, 1000) for n, c, e in CAPS] + [("1 µF", "1u", 0.3, 1000), ("1 µF", "1u", 0.01, 4000)]
    rows = parallel(lambda c: loop(c[1], c[2], wp=c[3]), cases)
    if js:
        print(json.dumps(rows))
        return
    print("负载 10 mA")
    print("  输出电容   串联电阻    调整管     低频时放大   降到 1 倍时    相位裕度")
    for (name, _, esr, wp), (g, f, m) in zip(cases, rows):
        print(f"  {name:<8}{1000 * esr:8.0f} mΩ{wp:>7} µm{10 ** (g / 20):12.0f} 倍{f / 1e3:10.0f} kHz{m:11.0f}°")


# ── 输入端的波纹 ──
def ripple(js: bool) -> None:
    r = bench("RE out c 0.3", "CO c 0 1u", "IL out 0 10m", control=["alter @vdd[acmag] = 1", "ac dec 20 10 100meg", "let g = db(v(out))", "wrdata build/ldo_ripple.txt g"], name="ldo_ripple")
    f, g = r.data("ldo_ripple.txt")
    if js:
        print(json.dumps({"f": f, "g": g}))
        return
    for x, name in ((100, "100 Hz"), (1e3, "1 kHz"), (1e4, "10 kHz"), (1e5, "100 kHz"), (1e6, "1 MHz"), (1e7, "10 MHz")):
        d = at(f, g, x)
        print(f"  输入端有 100 mV、{name:>7} 的波纹，输出端剩 {100 * 10 ** (d / 20):6.3f} mV（{-d:.0f} dB）")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "static"
    table = {"static": static, "step": step_table, "loop": loop_table, "ripple": ripple}
    if what not in table:
        sys.exit(__doc__)
    table[what]("--json" in sys.argv)
