#!/usr/bin/env python3
"""一毫米长的连线，要走多久？

    make wire                    几种连线各铺 1 mm：不加中继要多久，加了最好的中继要多久
    make wire-why                线变细以后电阻涨了多少倍，其中多少怪尺寸，多少怪铜自己
    make wire-power              电从正面下来要穿过 15 层金属，得竖多少根柱子
    python3 -B wire.py check     把一条线切成一百小段一步一步算，和 0.38 RC 比

每微米的电阻、电容在 data/wires.csv，反相器的力气从工艺库的延迟表里量（SKY130 的 inv_1、ASAP7 的 INVx1）。
IRDS 是路线图里的数，没有配套的单元库，所以只算线自己。
"""
from __future__ import annotations

import json
import sys
from math import ceil

from nodes import load
from tab import table

PDK = {"SKY130": ("sky130", "inv_1"), "ASAP7": ("asap7", "INVx1")}
LN2 = 0.69                                             # 一个电阻给一个电容充电，充到一半要 0.69 RC


def driver(process: str) -> dict[str, float]:
    """最小的反相器：等效电阻 r（kΩ）、输入电容 cin（fF）、自己输出脚上的电容 cout（fF）。从延迟表上取两点，看负载多一点慢多少。"""
    import asap7  # noqa: F401
    import libview
    import pdks
    libview.CACHE = asap7.ROOT / "asic" / "node" / "build" / "libcache"
    key, short = PDK[process]
    p = pdks.get(key)
    if not pdks.installed(p):
        sys.exit(f"没有装 {process} 的工艺库：{p['setup']}")
    lib, cell = libview.load(pdks.corner_file(p, "tt")), pdks.full_of(p, short)
    c, _ = libview.find_cell(lib, cell)
    cin = next(q["capacitance"] for q in c["pins"] if q["name"] == "A") * 1000                      # pF → fF

    def ask(what: str, slew: float, load_ff: float) -> float:
        """查表，上升、下降取平均，ns。"""
        return sum(libview.delay_steps(lib, cell, slew, load_ff / 1000, None, edge)[what]["value"] for edge in ("rise", "fall")) / 2
    slew = p["slew"]
    for _ in range(12):                                                                             # 一长串同样的门里，输入和输出的转换时间相等
        slew = ask("transition", slew, 4 * cin)
    t1, t2 = (1000 * ask("delay", slew, k * cin) for k in (4, 8))                                   # ns → ps
    r = (t2 - t1) / (4 * cin) / LN2                                                                 # ps / fF = kΩ
    return {"r": r, "cin": cin, "cout": max(0.0, t1 / LN2 / r - 4 * cin), "fo4": t1}


def bare(r: float, c: float, length: float) -> float:
    """一条 length 微米长的线自己要多久（ps）：0.38 × 总电阻 × 总电容。r：Ω/µm，c：fF/µm。"""
    return 0.38 * r * length * c * length / 1000


def chain(r: float, c: float, length: float, drv: dict, count: int, size: float) -> float:
    """把线分成 count 段，每段前面放一个 size 倍大的反相器，一共要多久（ps）。"""
    seg = length / count
    rw, cw = r * seg / 1000, c * seg                                                                # kΩ、fF
    rd, cout, cin = drv["r"] / size, drv["cout"] * size, drv["cin"] * size
    return count * (LN2 * rd * (cout + cw + cin) + 0.38 * rw * cw + LN2 * rw * cin)


def best(r: float, c: float, length: float, drv: dict) -> tuple[float, int, float]:
    """(最短时间 ps, 几段, 反相器多大)：挨个试。"""
    sizes = [*range(1, 33), 40, 48, 64, 96, 128]
    return min((chain(r, c, length, drv, n, s), n, s) for n in [*range(1, 60), *range(60, 401, 4)] for s in sizes)


def ladder(r: float, c: float, length: float, parts: int = 100) -> float:
    """不套公式：线切成 parts 段，左端突然加上电压，一小步一小步算到右端升到一半（ps）。"""
    rs, cs = r * length / parts / 1000, c * length / parts                                          # 每段的 kΩ、fF；乘起来是 ps
    step = bare(r, c, length) / 1000
    v, t, k = [0.0] * parts, 0.0, step / (rs * cs)
    while v[-1] < 0.5:
        # 隐式的一步：k v[i-1] - (1 + 2k) v[i] + k v[i+1] = -旧 v[i]，最右端没有下一段。从左往右消，再从右往左代
        a, b = [], []
        for i in range(parts):
            diag = 1 + (2 * k if i < parts - 1 else k)
            rhs = v[i] + (k if i == 0 else k * b[-1])
            diag -= 0 if i == 0 else k * a[-1]
            a.append(k / diag if i < parts - 1 else 0.0)
            b.append(rhs / diag)
        for i in range(parts - 1, -1, -1):
            v[i] = b[i] + (a[i] * v[i + 1] if i < parts - 1 else 0.0)
        t += step
    return t


def show(length: float = 1000) -> None:
    drv = {p: driver(p) for p in PDK}
    rows = []
    for w in load("wires"):
        r, c, alone = w["ohm_per_um"], w["ff_per_um"], bare(w["ohm_per_um"], w["ff_per_um"], length)
        d = drv.get(w["process"])
        t, n, s = best(r, c, length, d) if d else (None, None, None)
        rows.append([w["process"], w["layer"], f"{w['pitch_nm']:g}", f"{r:.3g}", f"{c:.3f}", f"{alone:,.0f}" if alone >= 10 else f"{alone:.1f}",
                     f"{alone / d['fo4']:.1f}" if d else None, f"{t:,.0f}" if t else None, n, f"{t / d['fo4']:.1f}" if d else None])
    print(f"{length / 1000:g} mm 长的线。一级门：带四个自己的反相器，" + "，".join(f"{p} {d['fo4']:.1f} ps" for p, d in drv.items()))
    print(table(["工艺", "哪一层", "间距 nm", "Ω/µm", "fF/µm", "只有线 ps", "合几级门", "加中继 ps", "分几段", "合几级门"], rows, left=2))


def show_why() -> None:
    """电阻 = 电阻率 × 长 / 截面积。截面按宽 = 间距的一半、高 = 宽的两倍估；SKY130 的 met1 按它的真实尺寸。"""
    bulk = {"SKY130": 2.65, "ASAP7": 1.68, "IRDS 2024": 1.68, "IRDS 2025": 1.68}                    # 铝、铜在大块时的电阻率，µΩ·cm
    rows, base = [], None
    for name, layer, wide, high in (("SKY130", "met1", 140, 360), ("IRDS 2025", "80 nm 间距", 40, 80), ("IRDS 2024", "Mx 细线", 16, 32), ("IRDS 2025", "Mx 细线", 12, 24), ("ASAP7", "M2", 18, 36)):
        w = next(x for x in load("wires") if x["process"] == name and x["layer"] == layer)
        rho = w["ohm_per_um"] * wide * high / 1e4                                                  # Ω/µm × nm² → µΩ·cm
        base = base or (w["ohm_per_um"], wide * high)
        rows.append([name, layer, f"{wide} × {high}", f"{w['ohm_per_um']:.3g}", f"{w['ohm_per_um'] / base[0]:.0f}", f"{base[1] / wide / high:.0f}", f"{rho:.1f}", f"{rho / bulk[name]:.1f}"])
    print("截面除 SKY130 以外都是估的：宽取间距的一半，高取宽的两倍")
    print(table(["工艺", "哪一层", "宽 × 高 nm", "Ω/µm", "电阻是几倍", "截面小几倍", "电阻率 µΩ·cm", "是整块金属的几倍"], rows, left=2))


def show_power(watt: float, volt: float = 0.7, stack: float = 550.0, budget: float = 0.02) -> None:
    amp = watt / volt
    count = amp * stack / budget
    side = 1000 / count ** 0.5
    print(f"每平方毫米 {watt:g} W，电源 {volt:g} V：每平方毫米要送 {amp:.2f} A")
    print(f"从最上面一层到晶体管，一串通孔约 {stack:g} Ω。压降不许超过 {budget * 1000:g} mV，一串只能走 {budget / stack * 1e6:.0f} µA")
    print(f"所以每平方毫米要 {ceil(count):,} 串，横竖每隔 {side:.1f} µm 就有一串，一层一层穿过所有的信号线")


def check() -> int:
    bad = 0
    for r, c in ((475, 0.27), (1.2, 0.172)):
        a, b = ladder(r, c, 1000), bare(r, c, 1000)
        good = abs(a / b - 1) < 0.02
        bad += not good
        print(f"{'ok  ' if good else 'FAIL'}  {r:g} Ω/µm、{c:g} fF/µm、1 mm：一步一步算是 {a:,.1f} ps，0.38 RC 是 {b:,.1f} ps")
    print("FAIL  wire" if bad else "PASS  wire")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    what = argv[0] if argv else ""
    if what == "json":
        print(json.dumps({"driver": {p: driver(p) for p in PDK}}))
        return 0
    if what == "power":
        show_power(float(argv[1]) if len(argv) > 1 else 2.0)
        return 0
    job = {"": show, "why": show_why, "check": check}.get(what)
    if job is None:
        sys.exit(__doc__.split("\n\n每微米")[0])
    return job() or 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
