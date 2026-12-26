#!/usr/bin/env python3
"""把实验结果画成曲线，存成能用浏览器打开的网页（书里的曲线图也是这些函数画的）。

    python3 analog_plots.py pll        三种滤波器的锁定过程 → build/plot_pll.html（make plot-pll）
    python3 analog_plots.py --list     有哪些可以画

每一项是：要运行的命令、它们写出的文件、画图的函数、结果依赖的源文件。函数拿到（各条命令输出的数据，读文件的函数），返回 (几张 SVG, 表头, 表格行)。
画线的工具借用 asic/spice/xyplot.py。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "spice"))
from xyplot import num, page, xy                                       # noqa: E402

sys.path.pop(0)
V33, V18, REF, RST = 2, 1, 3, 5                  # 颜色：3.3 V 橙，1.8 V 蓝，基准绿，复位粉


def scaled(xs, k):
    return [x * k for x in xs]


def value(xs, ys, x):
    """离 x 最近的那个点。"""
    return ys[min(range(len(xs)), key=lambda k: abs(xs[k] - x))]


# ── 带隙基准 ──
def vbe(_, data):
    t, v, dv = data("vbe.txt")
    k = (v[0] - v[-1]) / (dv[-1] - dv[0])
    up, total = scaled(dv, k), [a + k * b for a, b in zip(v, dv)]
    s = xy([("一只 PNP 的电压", t, v, {"color": 1, "label": "往下走"}), (f"两只的电压差 × {k:.2f}", t, up, {"color": 2, "label": "往上走"}), ("加起来", t, total, {"color": 3, "label": "几乎不动"})],
           title="同样 5 µA：一条向下，一条向上", xlabel="温度 °C", ylabel="V", w=620, h=330, xlim=(-40, 125), ylim=(0, 1.45), xticks=[-40, 0, 25, 50, 85, 125], xname="{} °C", yname="{} V")
    pick = range(0, len(t), 3)
    return [s], ["温度 °C", "一只的电压 V", "两只的差 mV", f"差 × {k:.2f}，V", "加起来 V"], [[f"{t[j]:.0f}", f"{v[j]:.4f}", f"{1000 * dv[j]:.2f}", f"{up[j]:.4f}", f"{total[j]:.4f}"] for j in pick]


def r2(d, _):
    d = d[0]
    ss = [(f"R2 = {s} µm", d["t"], v, {"color": f"q{k + 3}", "label": f"{s} µm"}) for k, (s, v) in enumerate(d["ref"].items())]
    s = xy(ss, title="R2 差一点，曲线就歪了", xlabel="温度 °C", ylabel="ref，V", w=560, h=330, xlim=(-40, 125), ylim=(1.13, 1.32), xticks=[-40, 0, 25, 50, 85, 125], legend=False, xname="{} °C", yname="{} V")
    return [s], ["温度 °C", *(f"{k} µm" for k in d["ref"])], [[f"{d['t'][j]:.0f}", *(f"{v[j]:.4f}" for v in d["ref"].values())] for j in range(0, len(d["t"]), 3)]


def states(d, _):
    i, v = d[0]["i"], d[0]["d"]
    k = next(k for k in range(1, len(i)) if v[k - 1] < 0 <= v[k])
    x0 = i[k - 1] + (i[k] - i[k - 1]) * -v[k - 1] / (v[k] - v[k - 1])
    s = xy([("b 减 a", i, v, {"color": 1}), ("两边一样高", [0, x0], [0, 0], {"color": 2, "only_dots": True})], title="b 比 a 高多少，由支路的电流决定", xlabel="每条支路的电流 µA", ylabel="mV", w=560, h=320, xlim=(0, 10), ylim=(-62, 62),
           xname="{} µA", yname="{} mV", hlines=[(0, "")], notes=[(x0 + 0.25, -9, f"{x0:.1f} µA：要的就是它"), (0.35, 9, "0 µA：也是一个"), (1.2, -52, "b 低：放大器让电流变大"), (6.1, 46, "b 高：让电流变小", "end")])
    return [s], ["每条支路 µA", "b 减 a，mV"], [[f"{i[j]:.1f}", f"{v[j]:.1f}"] for j in range(0, len(i), 10)]


def start(d, _):
    d = d[0]
    t, t2 = scaled(d["t"], 1e6), scaled(d["t2"], 1e6)
    s = xy([("电源", [0, 100, 400], [0, 3.3, 3.3], {"color": V33}), ("ref，有启动电路", t, d["ref"], {"color": REF}), ("ref，没有启动电路", t2, d["ref2"], {"color": 1})], title="电源 100 µs 升到 3.3 V，ref 怎么走", xlabel="时间 µs", ylabel="V",
           w=600, h=310, xlim=(0, 400), ylim=(0, 3.6), xname="{} µs", yname="{} V")
    return [s], ["时间 µs", "有启动电路 V", "没有启动电路 V"], [[str(x), f"{value(t, d['ref'], x):.3f}", f"{value(t2, d['ref2'], x):.3f}"] for x in (20, 40, 60, 80, 100, 150, 200, 300, 400)]


# ── 稳压器 ──
def step(d, _):
    big, osc = d[0][:3], d[0][3]
    svgs = [xy([(c["name"], scaled(c["t"], 1e6), scaled(c["v"], 1000), {"color": k + 1}) for k, c in reversed(list(enumerate(big)))], title="10 µs 时，负载从 0.1 mA 变成 10 mA", xlabel="时间 µs", ylabel="输出 mV", w=416, h=300, xlim=(9, 26), ylim=(1740, 1870),
               xname="{} µs", yname="{} mV", hits=30),
            xy([(osc["name"], scaled(osc["t"], 1e6), scaled(osc["v"], 1000), {"color": 5})], title="输出电容只有 100 pF", xlabel="时间 µs", ylabel="输出 mV", w=332, h=300, xlim=(9, 26), ylim=(1000, 2600), xname="{} µs", yname="{} mV")]
    rows = [[c["name"], f"{1000 * c['v'][0]:.1f}", f"{1000 * min(c['v']):.1f}", f"{1000 * max(c['v']):.1f}", f"{1000 * c['v'][-1]:.1f}"] for c in d[0]]
    return svgs, ["输出电容", "变化以前 mV", "最低 mV", "最高 mV", "26 µs 时 mV"], rows


# ── 复位 ──
def por(d, _):
    svgs, rows = [], []
    for name, waves in (("只有电阻和电容", d[0]), ("先看电压", d[1])):
        w = next(x for x in waves if abs(x["ramp"] - 1e-3) < 1e-9)
        t = scaled(w["t"], 1000)
        svgs.append(xy([("电源", t, w["v"], {"color": V33}), ("rst_n", t, w["q"], {"color": RST})], title=name, xlabel="时间 ms", ylabel="V", w=355, h=290, xlim=(0, 1.15), ylim=(0, 3.6), hlines=[(2.4, "2.4 V")], xname="{} ms", yname="{} V"))
        rows += [[name, f"{x:.1f}", f"{value(t, w['v'], x):.2f}", f"{value(t, w['q'], x):.2f}"] for x in (0.1, 0.2, 0.4, 0.6, 0.7, 0.8, 0.9, 1.0)]
    return svgs, ["", "时间 ms", "电源 V", "rst_n V"], rows


# ── 振荡器 ──
def vco(d, _):
    v, f = d[0]
    s = xy([("频率", v, scaled(f, 1e-6), {"color": 1, "dots": True})], title="控制电压越高，转得越快", xlabel="控制电压 V", ylabel="MHz", w=560, h=320, xlim=(0.45, 1.85), ylim=(0, 740), hlines=[(250, "250 MHz")], xname="{} V", yname="{} MHz")
    return [s], ["控制电压 V", "频率 MHz"], [[f"{a:.3f}", f"{b / 1e6:.1f}"] for a, b in zip(v, f)]


def xtal(d, _):
    t, a = scaled(d[0]["t"], 1000), d[0]["a"]
    s = xy([("幅度", t, a, {"color": 1})], title="纵轴取对数：幅度按倍数长大，直到碰着电源", xlabel="通电以后 ms", ylabel="幅度 V", w=560, h=310, ylog=True, ylim=(1e-5, 10), xlim=(0, 2.4), yticks=[1e-5, 1e-4, 1e-3, 1e-2, 0.1, 1, 10], xname="{} ms", yname="{} V")
    return [s], ["通电以后 ms", "幅度 V"], [[f"{x:.1f}", num(value(t, a, x))] for x in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.6, 2.0)]


# ── 锁相环 ──
def pll(d, _):
    ss = [(w["name"], scaled(w["t"], 1e6), scaled(w["f"], 1e-6), {"color": 1}) for w in d[0]]
    svgs = [xy([s], title=f"{s[0]}（{r}）", xlabel="时间 µs", ylabel="频率 MHz", w=238, h=270, xlim=(10, 50), ylim=(200, 300), hlines=[(250, "")], xname="{} µs", yname="{} MHz") for s, r in zip(ss, ("300 Ω", "4.7 kΩ", "47 kΩ"))]
    return svgs, ["时间 µs", *(f"{s[0]} MHz" for s in ss)], [[str(x), *(f"{value(s[1], s[2], x):.1f}" for s in ss)] for x in (5, 10, 14, 15, 16, 18, 20, 25, 30, 40, 50)]


# ── 电平转换 ──
def shift(d, _):
    d = d[0]
    t = scaled(d["t"], 1e9)
    ss = [("a（1.8 V）", t, d["a"], {"color": V18}), ("yb", t, d["yb"], {"color": 5}), ("y（3.3 V）", t, d["y"], {"color": V33})]
    svgs = [xy(ss, title="a 从 0 变 1", xlabel="时间 ns", ylabel="V", w=420, h=300, xlim=(9.8, 11.6), ylim=(-0.4, 3.8), xname="{} ns", yname="{} V", hits=40),
            xy(ss, title="a 从 1 变 0", xlabel="时间 ns", ylabel="V", w=420, h=300, xlim=(49.8, 51.6), ylim=(-0.4, 3.8), xname="{} ns", yname="{} V", hits=40)]
    return svgs, ["时间 ns", "a", "yb", "y"], [[f"{x:.1f}", *(f"{value(t, d[k], x) + 0.0:.2f}" for k in ("a", "yb", "y"))] for x in (10.0, 10.1, 10.2, 10.4, 10.6, 10.8, 11.0, 50.1, 50.2, 50.3, 50.5, 51.0)]


# ── 静电 ──
def esd(d, _):
    two, full = d[0][1], d[0][2]
    t = scaled(full["t"], 1e9)
    svgs = [xy([(two["name"], scaled(two["t"], 1e9), two["pad"], {"color": 2}), (full["name"], t, full["pad"], {"color": 1})], title="引脚上的电压", xlabel="时间 ns", ylabel="V", w=404, h=300, xlim=(0, 50), ylim=(0, 16), xname="{} ns", yname="{} V"),
            xy([("电流", t, full["i"], {"color": 5})], title="从人身上流进来的电流", xlabel="时间 ns", ylabel="A", w=384, h=300, xlim=(0, 600), ylim=(0, 1.4), xname="{} ns", yname="{} A")]
    return svgs, ["时间 ns", "只有二极管 V", "加上钳位管 V", "电流 A"], [[str(x), f"{value(scaled(two['t'], 1e9), two['pad'], x):.1f}", f"{value(t, full['pad'], x):.1f}", f"{value(t, full['i'], x):.2f}"] for x in (1, 2, 5, 10, 20, 50, 100, 200, 400, 600)]


# ── 全部接到一起 ──
def powerup(d, _):
    d = d[0]
    t = scaled(d["t"], 1e6)
    s = xy([("3.3 V", t, d["v33"], {"color": V33}), ("1.8 V", t, d["v18"], {"color": V18}), ("基准", t, d["ref"], {"color": REF}), ("rst_n", t, d["rst"], {"color": RST})], title="从 0 V 到撤销复位", xlabel="时间 µs", ylabel="V", w=760, h=330, xlim=(0, 80), ylim=(0, 3.6),
           vlines=[(1e6 * d["first"], "时钟开始走")], xname="{} µs", yname="{} V", hits=30)
    return [s], ["时间 µs", "3.3 V", "基准 V", "1.8 V", "rst_n V"], [[str(x), *(f"{abs(value(t, d[k], x)):.2f}" for k in ("v33", "ref", "v18", "rst"))] for x in (10, 20, 25, 30, 35, 40, 50, 52, 55, 60, 80)]


# 名字: (命令, 它们写出的文件, 画图的函数, 结果依赖的源文件——网页的构建脚本据此判断要不要重跑)
PY = "python3 -B"
PLOTS = {
    "vbe": (["make -s vbe"], ["vbe.txt"], vbe, ["vbe.sp"]),
    "r2": ([f"{PY} bandgap.py r2 --json"], [], r2, ["bandgap.py", "bandgap.spice"]),
    "states": ([f"{PY} bandgap.py states --json"], [], states, ["bandgap.py"]),
    "start": ([f"{PY} bandgap.py start --json"], [], start, ["bandgap.py", "bandgap.spice", "bugs/bandgap_nostart.spice"]),
    "step": ([f"{PY} ldo.py step --json"], [], step, ["ldo.py", "ldo.spice"]),
    "por": ([f"DUT=por_rc.spice {PY} por.py ramp --json", f"{PY} por.py ramp --json"], [], por, ["por.py", "por.spice", "por_rc.spice"]),
    "vco": ([f"{PY} osc.py vco --json"], [], vco, ["osc.py", "vco_curve.csv"]),
    "xtal": ([f"{PY} osc.py start --json"], [], xtal, ["osc.py", "xtal.spice"]),
    "pll": ([f"{PY} pll.py three --json"], [], pll, ["pll.py", "osc.py", "vco_curve.csv"]),
    "shift": ([f"{PY} shift.py cross --json"], [], shift, ["shift.py", "shifter.spice"]),
    "esd": ([f"{PY} esd.py pulse --json"], [], esd, ["esd.py", "esd.spice"]),
    "powerup": ([f"{PY} powerup.py --json"], [], powerup, ["powerup.py", "bandgap.spice", "ldo.spice", "por.spice", "vco.spice"]),
}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in PLOTS:
        print("可以画的：" + " ".join(PLOTS))
        return 0 if argv[:1] in ([], ["--list"]) else 2
    from anlib import Result
    cmds, files, draw, _ = PLOTS[argv[0]]
    got = []
    for c in cmds:
        p = subprocess.run(c, shell=True, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if p.returncode:
            sys.exit(p.stdout)
        got.append(None if files else json.loads(p.stdout))
    page(str(HERE / "build" / f"plot_{argv[0]}.html"), draw(got, Result.data)[0])
    print(f"曲线画在 build/plot_{argv[0]}.html，用浏览器打开")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
