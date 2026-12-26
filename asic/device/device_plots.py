#!/usr/bin/env python3
"""把实验结果画成曲线，存成能用浏览器打开的网页。书里的曲线图也是这些函数画的。

    make plot-iv                画 build/plot_iv.html
    make plot-pn NA=1e16        选项照旧：NA ND TOX LIFE BUG REAL
    python3 device_plots.py     有哪些可以画

每一项是：要运行的命令（都带 --json），和画图的函数。函数拿到各条命令的数据，返回 (几张 SVG, 表头, 表格行)。
画线的工具借用 asic/spice/xyplot.py。
"""
from __future__ import annotations

import json
import subprocess
import sys
from math import exp
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "spice"))
from xyplot import num, page, si, xy                                   # noqa: E402

sys.path.pop(0)
N, P, TRUTH = 1, 2, 3                         # 颜色：N 型 / N 管用蓝，P 型 / P 管用橙，第三种用绿
AMP = si("A")


def deg(t) -> str:
    return f"{t} °C".replace("-", "−")


def above(ys: list, floor: float) -> list:
    """低于 floor 的点不画（对数纵轴的下沿）。"""
    return [y if y >= floor else None for y in ys]


# ── 一、载流子 ──
def carriers(data: list) -> tuple:
    d = data[0]
    dope = d["doping"]
    a = xy([("掺磷（N 型）", dope, d["rho_n"], {"color": N}),
            ("掺硼（P 型）", dope, d["rho_p"], {"color": P})],
           title="掺得越多，电阻率越小", xlabel="掺杂 /cm³", ylabel="电阻率 Ω·cm", w=354, h=310,
           xlog=True, ylog=True, xlim=(1e13, 1e20), ylim=(1e-4, 1e4),
           xticks=[1e13, 1e15, 1e17, 1e19], yticks=[1e-4, 1e-2, 1, 100, 1e4],
           xname="掺杂 {}", yname="{} Ω·cm")
    t = d["celsius"]
    b = xy([("掺 10¹⁷ 个磷", t, d["doped"], {"color": N}), ("什么也不掺", t, d["pure"], {"color": TRUTH})],
           title="加热：纯硅变得很快，掺过的几乎不动", xlabel="温度 °C", ylabel="电子 /cm³", w=354, h=310,
           ylog=True, ylim=(1e6, 1e18), yticks=[1e6, 1e9, 1e12, 1e15, 1e18],
           xticks=[-40, 0, 27, 85, 125], xname="{} °C", yname="{} /cm³")
    rows = [[num(x), f"{p:.3g}", f"{q:.3g}"]
            for x, p, q in list(zip(dope, d["rho_n"], d["rho_p"]))[::10]]
    return [a, b], ["掺杂 /cm³", "掺磷 Ω·cm", "掺硼 Ω·cm"], rows


# ── 三、PN 结 ──
def pn(data: list) -> tuple:
    d = data[0]
    names = [f"{s['bias']:g} V".replace("-", "−") for s in d]
    left = max(s["xp"] for s in d) * 1.25
    right = max(max(s["xn"] for s in d) * 1.6, left * 0.12)
    charge, field, rows = [], [], []
    top = max(abs(c) for c in d[0]["rho"])
    for k, s in enumerate(d):
        c, x = f"q{(3, 5, 7)[k % 3]}", s["x"]
        seen = [i for i, a in enumerate(x) if -left <= a <= right]
        charge.append((names[k], [x[i] for i in seen], [s["rho"][i] / top for i in seen],
                       {"color": c}))
        mid = [(p + q) / 2 for p, q in zip(x, x[1:])]
        seen = [i for i, a in enumerate(mid) if -left <= a <= right]
        field.append((names[k], [mid[i] for i in seen], [-s["e"][i] / 1e3 for i in seen],
                      {"color": c}))
        field.append(("三角形公式", [-s["xp"], 0, s["xn"]], [0, s["emax"] / 1e3, 0],
                      {"color": P, "dash": True, "hide": k > 0}))
        rows.append([names[k], f"{s['xp'] + s['xn']:.0f} nm", f"{-min(s['e']) / 1e3:.1f}",
                     f"{s['emax'] / 1e3:.1f}"])
    ys = [y for line in charge for y in line[2]]
    a = xy(charge, title="电荷：两边露出来的杂质离子", xlabel="位置 nm（0 是结）", ylabel="和 N 区的掺杂比",
           w=354, h=310, xlim=(-left, right), ylim=(min(ys) - 0.12, max(ys) + 0.08),
           xname="{} nm", yname="{}")
    b = xy(field, title="电场的大小：几乎就是三角形", xlabel="位置 nm（0 是结）", ylabel="kV/cm",
           w=354, h=310, xlim=(-left, right), xname="{} nm", yname="{} kV/cm")
    return [a, b], ["P 区加的电压", "公式的耗尽层", "最大电场，仿真器 kV/cm", "公式"], rows


# ── 四、二极管的电流 ──
def iv(data: list) -> tuple:
    d, m = data
    v = [r[0] for r in d["plain"]]
    a = xy([("理想公式", v, above([r[2] for r in d["plain"]], 1e-10), {"color": P, "dash": True}),
            ("仿真器", v, above([r[1] for r in d["plain"]], 1e-10), {"color": N}),
            ("载流子寿命 1 ns", v, [r[1] for r in d["life"]], {"color": TRUTH})],
           title="算出来的：纵轴取对数就是直线", xlabel="电压 V", ylabel="电流 A/cm²", w=354, h=330, ylog=True,
           ylim=(1e-10, 1e5), yticks=[1e-10, 1e-7, 1e-4, 1e-1, 1e2, 1e5], xlim=(0, 0.9),
           xname="{} V", yname="{} A/cm²")
    temps = ["125", "70", "27", "-40"]
    lines = [(deg(t), m["V"], above(m[t], 2e-9), {"color": f"q{7 - k}"})
             for k, t in enumerate(temps)]
    b = xy(lines, title="量出来的：IHP 的二极管，四个温度", xlabel="电压 V", ylabel="电流 A/cm²", w=354, h=330,
           ylog=True, xlim=(0, 1.0), ylim=(1e-9, 1e4), yticks=[1e-9, 1e-6, 1e-3, 1, 1e3],
           xname="{} V", yname="{} A/cm²")
    rows = [[f"{r[0]:.2f}", f"{r[1]:.2e}", f"{r[2]:.2e}", f"{s[1]:.2e}"]
            for r, s in list(zip(d["plain"], d["life"]))[4::5]]
    return [a, b], ["电压 V", "仿真器 A/cm²", "理想公式", "寿命 1 ns"], rows


# ── 五、MOS 电容 ──
def moscap(data: list) -> tuple:
    d, m = data
    v = [r[0] for r in d["rows"]]
    a = xy([("慢慢抖", v, [r[3] for r in d["rows"]], {"color": N}),
            ("快快抖", v, [r[4] for r in d["rows"]], {"color": P})],
           title="算出来的：电容和栅压", xlabel="栅压 V", ylabel="C ÷ Cox", w=354, h=310, ylim=(0, 1.05),
           vlines=[(d["vfb"], "平带"), (d["vth"], "阈值")], xname="{} V", yname="{}")
    g = [r[0] for r in m]
    b = xy([("旁边有源极（算）", g, [r[3] for r in m], {"color": N, "dash": True}),
            ("没有电子来（算）", g, [r[2] for r in m], {"color": P}),
            ("量到的", g, [r[1] for r in m], {"color": TRUTH, "only_dots": True})],
           title="量出来的：旁边没有源极的电容", xlabel="栅压 V", ylabel="fF/µm²", w=354, h=310, ylim=(0, 13.5),
           xname="{} V", yname="{} fF/µm²")
    rows = [[f"{r[0]:.2f}", f"{r[1]:.2f}", f"{r[2]:.2f}", f"{r[3]:.2f}"] for r in m[::4]]
    return [a, b], ["栅压 V", "量到的 fF/µm²", "算：没有电子来", "算：旁边有源极"], rows


# ── 六、长沟道晶体管 ──
def mosfet(data: list) -> tuple:
    d = data[0]
    who = "ngspice" if d["drain"] else "量到的"
    keep = [i for i, v in enumerate(d["volts"]) if v >= 0]
    fine, top = d["fine"], d["fine"][-1]
    low = 1e-14 if d["drain"] else 1e-12
    lines = [(f"预测，漏压 {top:g} V", fine, above(d["mine_high"], low), {"color": N}),
             ("预测，漏压 0.05 V", fine, above(d["mine_low"], low), {"color": P})]
    for k, key in ((N, "high"), (P, "low")):
        some = keep[::5] if d["drain"] else keep[::2]
        lines.append((who, [d["volts"][i] for i in some], [d[key][i] for i in some],
                      {"color": k, "only_dots": True, "hide": k == P}))
    a = xy(lines, title=f"栅压从 0 加上去：线是预测，点是 {who}", xlabel="栅压 V", ylabel="漏极电流",
           w=354, h=330, ylog=True, ylim=(low, low * 1e10), yfmt=AMP, xname="栅压 {} V")
    svgs = [a]
    if d["drain"]:
        fam = []
        for k, s in enumerate(d["drain"]):
            c = f"q{k + 3}"
            fam.append((f"栅压 {s['vg']} V", d["vd"][::5], [i * 1e6 for i in s["mine"]],
                        {"color": c, "label": f"{s['vg']} V"}))
            fam.append((who, d["vd"][::10], [i * 1e6 for i in s["ngspice"][::10]],
                        {"color": c, "only_dots": True, "hide": True}))
        svgs.append(xy(fam, title="漏压从 0 加上去：四个栅压", xlabel="漏压 V", ylabel="漏极电流 µA",
                       w=354, h=330, legend=False, xname="漏压 {} V", yname="{} µA"))
    near, rows = {round(v, 3): i for i, v in enumerate(d["volts"])}, []
    for k, v in enumerate(fine):
        if k % 10 == 0:
            i = near[round(v, 3)]
            rows.append([f"{v:.1f}", *(AMP(a) for a in (d["mine_low"][k], d["low"][i],
                                                        d["mine_high"][k], d["high"][i]))])
    return svgs, ["栅压 V", "0.05 V：预测", who, f"{top:g} V：预测", who], rows


# ── 七、短沟道 ──
def short(data: list) -> tuple:
    d, real = data
    both = (("SKY130（模型）", d["rows"], N), ("IHP（量到的）", real["rows"], TRUTH))
    ticks = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20]

    def lines(key: str, k: float) -> list:
        return [(name, [r["length"] for r in rs], [r[key] * k for r in rs],
                 {"color": c, "dots": True}) for name, rs, c in both]
    a = xy(lines("vt", 1), title="沟道越短，阈值越高", xlabel="沟道长 µm（取对数）", ylabel="阈值 V",
           w=354, h=310, xlog=True, xlim=(0.1, 24), ylim=(0, 0.8), xticks=ticks,
           xname="{} µm", yname="{} V")
    ruler = ("和长度成反比", [0.146, 20], [1000, 7.3], {"color": "ink2", "dash": True})
    b = xy([*lines("on", 1e6), ruler], title="每微米宽给多少电流", xlabel="沟道长 µm（取对数）",
           ylabel="µA/µm（取对数）", w=354, h=310, xlog=True, ylog=True, xlim=(0.1, 24), ylim=(5, 1000),
           yticks=[10, 100, 1000], xticks=ticks, xname="{} µm", yname="{} µA/µm")
    rows = [[name.split("（")[0], f"{r['length']:g}", f"{r['vt']:.3f}", f"{r['on'] * 1e6:.1f}"]
            for name, rs, _ in both for r in rs]
    return [a, b], ["", "沟道长 µm", "阈值 V", "导通 µA/µm"], rows


# ── 九、限速 ──
def speed(data: list) -> tuple:
    d = data[0]
    ln = [r[0] for r in d["rows"]]
    a = xy([("ngspice", ln, [r[1] for r in d["rows"]], {"color": TRUTH, "only_dots": True}),
            ("算的，不限速", ln, [r[2] for r in d["rows"]], {"color": P, "dash": True}),
            ("算的，限速", ln, [r[3] for r in d["rows"]], {"color": N})],
           title="每微米宽给多少电流", xlabel="沟道长 µm（取对数）", ylabel="µA/µm（取对数）",
           w=354, h=310, xlog=True, ylog=True, xlim=(0.1, 24), ylim=(5, 1000),
           yticks=[10, 100, 1000], xticks=[0.1, 0.2, 0.5, 1, 2, 5, 10, 20],
           xname="{} µm", yname="{} µA/µm")
    lines = [(f"长 {t} µm", [p[0] for p in w], [p[1] * 100 for p in w], {"color": c})
             for t, w, c in (("0.15", d["walks"][0], N), ("20", d["walks"][1], P))]
    b = xy(lines, title="从源极到漏极，电子有多密", xlabel="离源极多远（占沟道的几分之几）",
           ylabel="是源极那头的百分之几", w=354, h=310, xlim=(0, 1), ylim=(0, 105),
           yticks=[0, 25, 50, 75, 100], xname="{} 处", yname="{}%")
    rows = [[f"{r[0]:g}", *(f"{x:.1f}" for x in r[1:4]), f"{r[4]:.0%}"] for r in d["rows"]]
    return [a, b], ["沟道长 µm", "ngspice", "不限速", "限速", "漏极那头的电子还剩"], rows


# ── 十、沿着沟道的坝 ──
def barrier(data: list) -> tuple:
    d = data[0]
    dams = d["dams"]
    look = [("1 0 0.05", "长 1 µm，漏压 0.05 V", {"color": "q3"}),
            ("1 0 1.8", "长 1 µm，1.8 V", {"color": "q6"}),
            ("0.15 0 0.05", "长 0.15 µm，0.05 V", {"color": P, "dash": True}),
            ("0.15 0 1.8", "0.15 µm，1.8 V", {"color": P})]
    lines = []
    for key, name, style in look:
        x, psi = dams[key]
        lines.append((name, [t / x[-1] for t in x], [psi[0] - p for p in psi], style))
    a = xy(lines, title="电子从源极看过去：坝有多高", xlabel="离源极多远（占沟道的几分之几）",
           ylabel="电子要爬多高 eV", w=386, h=320, ylim=(-1.9, 0.9), xname="{} 处", yname="{} eV",
           legend=False, notes=[(0.5, 0.66, "蓝：长 1 µm，漏压加到 1.8 V 坝顶也不动", "middle"),
                                (0.06, -0.30, "橙：长 0.15 µm，"), (0.06, -0.48, "从虚线变成实线，"),
                                (0.06, -0.66, "坝顶低了一截")])
    r = d["rows"]
    ln = [t[0] for t in r]
    b = xy([("ngspice", ln, [t[1] for t in r], {"color": TRUTH, "only_dots": True}),
            ("掺得一样多", ln, [t[3] for t in r], {"color": P, "dash": True}),
            ("两头掺浓", ln, [t[5] for t in r], {"color": N})],
           title="阈值：两头多掺一点就对上了", xlabel="沟道长 µm（取对数）", ylabel="阈值 V", w=326, h=320,
           xlog=True, xlim=(0.13, 24), ylim=(0, 0.8), xticks=[0.2, 0.5, 1, 2, 5, 20],
           xname="{} µm", yname="{} V")
    rows = [[f"{t[0]:g}", f"{t[1]:.3f}", f"{t[3]:.3f}", f"{t[5]:.3f}"] for t in r]
    return [a, b], ["沟道长 µm", "ngspice V", "掺得一样多 V", "两头掺浓 V"], rows


# ── 十一、温度 ──
def temp(data: list) -> tuple:
    d, m = data
    first = [(deg(t), d["V"], d["N"][str(t)], {"color": f"q{k + 4}"})
             for k, t in enumerate(d["temps"])]
    a = xy(first, title="SKY130 的 N 管：漏压 1.8 V", xlabel="栅压 V", ylabel="每微米宽的电流",
           w=354, h=330, ylog=True, ylim=(1e-15, 1e-3), yticks=[1e-15, 1e-12, 1e-9, 1e-6, 1e-3],
           yfmt=AMP, xname="栅压 {} V")
    seen = [i for i, v in enumerate(m["V"]) if 0.5 <= v <= 1.2]
    cold, hot = ([m["P"][str(t)][i] for i in seen] for t in (m["temps"][0], m["temps"][-1]))
    more = [h - c for h, c in zip(hot, cold)]                 # 热的比冷的多多少：从正变负的地方就是交点
    k = next(i for i, x in enumerate(more) if x <= 0)
    cross = m["V"][seen[k - 1]] + 0.05 * more[k - 1] / (more[k - 1] - more[k])
    lines = [(deg(t), [m["V"][i] for i in seen], [m["P"][str(t)][i] * 1e6 for i in seen],
              {"color": f"q{k + 4}"}) for k, t in enumerate(m["temps"])]
    b = xy(lines, title=f"IHP 的 P 管（量出来的）：在 {cross:.2f} V 附近交叉", xlabel="栅压 V",
           ylabel="µA/µm", w=354, h=330, xlim=(0.5, 1.2), ylim=(0, 210),
           xname="栅压 {} V", yname="{} µA/µm")
    rows = [[deg(t), AMP(d["N"][str(t)][0]), AMP(d["N"][str(t)][-1])] for t in d["temps"]]
    return [a, b], ["温度", "栅压 0 V 时每微米宽漏多少", "栅压 1.8 V"], rows


def bernoulli(data: list) -> tuple:
    u = [k / 10 for k in range(-60, 61)]
    good = [x / (exp(x) - 1) if x else 1.0 for x in u]
    a = xy([("B(u) = u / (eᵘ − 1)", u, good, {"color": N}),
            ("1 − u / 2", u, [1 - x / 2 for x in u], {"color": P})],
           title="同一格里的两种权重", xlabel="这一格两头的电势差 ÷ kT/q", ylabel="",
           w=430, h=280, ylim=(-2.2, 6), xname="{}", yname="{}", hlines=[(0, "")])
    rows = [[f"{x:g}", f"{g:.4f}", f"{1 - x / 2:g}"] for x, g in list(zip(u, good))[::10]]
    return [a], ["u", "B(u)", "1 − u / 2"], rows


# 名字: ([命令…], 画图的函数)
PLOTS = {
    "carriers": (["carriers.py"], carriers), "pn": (["pn.py"], pn),
    "iv": (["iv.py", "realdiode.py"], iv), "bernoulli": ([], bernoulli),
    "moscap": (["moscap.py", "moscap.py --real"], moscap), "mosfet": (["mosfet.py"], mosfet),
    "short": (["short.py", "short.py --real"], short), "speed": (["speed.py"], speed),
    "barrier": (["barrier.py"], barrier),
    "temp": (["temp.py", "temp.py --real"], temp),
}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in PLOTS:
        print(__doc__ + "\n可以画的：" + " ".join(PLOTS))
        return 0
    commands, draw = PLOTS[argv[0]]
    data = []
    for c in commands:
        r = subprocess.run([sys.executable, "-B", *c.split(), "--json", *argv[1:]], cwd=HERE,
                           stdout=subprocess.PIPE, universal_newlines=True)
        if r.returncode:
            return r.returncode
        data.append(json.loads(r.stdout))
    (HERE / "build").mkdir(exist_ok=True)
    page(str(HERE / "build" / f"plot_{argv[0]}.html"), draw(data)[0])
    print(f"曲线画在 build/plot_{argv[0]}.html，用浏览器打开")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
