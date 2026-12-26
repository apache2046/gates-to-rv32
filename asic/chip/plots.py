"""把几个实验画成曲线（make plot-名字，存成 build/plot_名字.html，用浏览器打开）。书里的图也是它画的。

    edges     三种输出单元带 15 pF 时的边沿        ripple    慢边沿带纹波，内核看到几个边沿
    power     两种上电次序，焊盘上是什么            clamp     电源升得多快，钳位流过多大的电流
    esd       2 kV 打在一个输入脚上                latch     灌 100 ns，抽头 10 µm 和 20 µm
    latchmap  抽头离多远，要灌多少才锁住，锁住以后电源要降到多少
    size      焊盘越多，芯片至少要多大
前五张要 IHP 的工艺库和 ngspice（见 pad.py），latch 要 ngspice，后两张什么也不要。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
sys.path.append(str(HERE.parent / "spice"))
from xyplot import page, xy  # noqa: E402


def at(xs: list[float], ys: list[float], x: float) -> float:
    k = min(range(len(xs)), key=lambda i: abs(xs[i] - x))
    return ys[k]


def edges():
    import pad
    jobs = [("典型", 4), ("典型", 16), ("典型", 30), ("最慢", 16)]
    deck = "Vc c2p 0 pulse(0 {{vdd}} 5n 0.1n 0.1n 49.9n 100n)\nX1 pad c2p vdd 0 iovdd 0 sg13g2_IOPadOut{ma}mA\nC1 pad 0 15p\n"
    ws = pad.many([(pad.wave, f"plot_edge_{c}_{ma}", "0.05n 40n", pad.head(c) + deck.format(ma=ma), "v(pad)") for c, ma in jobs])
    ts = [[(q[0] - 5e-9) * 1e9 for q in w] for w in ws]
    vs = [[q[1] for q in w] for w in ws]
    svg = xy([("4 mA", ts[0], vs[0], {"color": "q3"}), ("16 mA", ts[1], vs[1], {"color": "q5"}), ("30 mA", ts[2], vs[2], {"color": "q7"}), ("16 mA，最慢的工艺角", ts[3], vs[3], {"color": 2, "dash": True})],
             title="内核在 0 时刻送出 1，焊盘带着 15 pF", xlabel="时间，ns", ylabel="焊盘电压，V", w=780, h=290, xlim=(0, 30), ylim=(0, 3.6), yticks=[0, 1, 2, 3], xticks=[0, 5, 10, 15, 20, 25, 30], hits=60)
    rows = [[f"{t}"] + [f"{abs(at(ts[k], vs[k], t)):.2f}" for k in range(4)] for t in (0, 1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 25, 30)]
    return [svg], ["ns", "4 mA", "16 mA", "30 mA", "16 mA，最慢"], rows


def ripple():
    import pad
    w, hits = pad.ripple()
    t, v, c = [q[0] * 1e6 for q in w], [q[1] for q in w], [q[2] for q in w]
    a = xy([("焊盘", t, v)], title="焊盘：电阻给电容充电，线上混进 200 mV、5 MHz 的纹波", xlabel="时间，µs", ylabel="V", w=780, h=210, xlim=(0, 1.6), ylim=(0, 3.3), yticks=[0, 1, 2, 3], hlines=[(1.65, "1.65 V")], hits=50)
    b = xy([("内核", t, c, {"color": 2})], title=f"内核收到的：{len(hits)} 个边沿", xlabel="时间，µs", ylabel="V", w=780, h=170, xlim=(0, 1.6), ylim=(0, 1.3), yticks=[0, 0.6, 1.2], hlines=[(1.2, "1.20 V")], hits=50)
    rows = [[f"{x * 1e6:.3f}", "0 变 1" if k % 2 == 0 else "1 变 0"] for k, x in enumerate(hits)]
    return [a, b], ["µs", "内核看到的边沿"], rows


def power():
    import pad
    name = "TriOut16，不许输出"
    orders = ("3.3 V 先来", "1.2 V 先来")
    out, rows = [], []
    ws = pad.many([(pad.powerup, o, name) for o in orders])
    for o, w in zip(orders, ws):
        t = [q[0] * 1e6 for q in w]
        out.append(xy([("3.3 V 电源", t, [q[3] for q in w], {"color": 4}), ("1.2 V 电源", t, [q[4] for q in w], {"color": 1}), ("焊盘", t, [q[1] for q in w], {"color": 2, "dash": True})],
                      title=o, xlabel="时间，µs", ylabel="V", w=390, h=270, xlim=(0, 600), ylim=(0, 3.6), yticks=[0, 1.2, 3.3], xticks=[0, 100, 200, 300, 400, 500, 600]))
        rows += [[o, f"{x}", *(f"{abs(min(w, key=lambda q: abs(q[0] * 1e6 - x))[k]):.2f}" for k in (3, 4, 1))] for x in (50, 150, 350, 450, 600)]
    return out, ["次序", "µs", "3.3 V 电源", "1.2 V 电源", "焊盘"], rows


def clamp():
    import pad
    ts = (0.01, 0.03, 0.1, 0.3, 1, 2, 3, 5, 10, 30, 100)
    jobs = [(pad.wave, f"plot_clamp_{t:g}", f"{max(5 * t, 5) / 2000}u {max(5 * t, 5)}u",
             pad.head("典型", values=False) + f"Vio iovdd 0 pwl(0 0 {t}u 3.3)\nVd vdd 0 0\nVs vss 0 0\n" + pad.RAIL, "i3v3") for t in ts]
    top = [max(q[1] for q in w) * 1e3 for w in pad.many(jobs)]
    svg = xy([("三个钳位一共", list(ts), top, {"dots": True})], title="3.3 V 用多久升上来，钳位最多流过多大的电流", xlabel="从 0 升到 3.3 V 用的时间，µs", ylabel="mA", w=780, h=290, xlog=True, ylog=True, ylim=(1e-4, 1e4), xlim=(0.01, 100), hits=60)
    return [svg], ["升上来用的时间 µs", "最多流过 mA"], [[f"{t:g}", f"{a:.4g}"] for t, a in zip(ts, top)]


def esd():
    import pad
    fresh = lambda f: f.exists() and f.stat().st_mtime > (HERE / "pad.py").stat().st_mtime  # noqa: E731
    got = {}
    for c in (True, False):                                      # make pad W=esd 刚跑过的话，它的波形还在，不用再等两分钟
        f = pad.WORK / f"esd_plus_{'with' if c else 'without'}" / "out.txt"
        if not fresh(f):
            pad.WORK.mkdir(parents=True, exist_ok=True)
            pad.esd_netlist()
            pad.hbm(2000, c)
        got[c] = [[float(x) for x in t.split()] for t in f.read_text(encoding="utf-8").splitlines() if t.strip()]
    out, rows = [], []
    for c, zh in ((True, "有三个钳位"), (False, "没有钳位")):
        t = [q[0] * 1e9 for q in got[c]]
        out.append(xy([("焊盘", t, [q[1] for q in got[c]], {"color": 2}), ("3.3 V 电源线", t, [q[2] for q in got[c]], {"color": 4}), ("输入管的栅极", t, [q[3] for q in got[c]], {"color": 1, "dash": True})],
                      title=zh, xlabel="时间，ns", ylabel="V", w=390, h=280, xlim=(0, 300), ylim=(0, 16), yticks=[0, 4, 8, 12, 16], xticks=[0, 100, 200, 300]))
        rows += [[zh, f"{x}", *(f"{min(got[c], key=lambda q: abs(q[0] * 1e9 - x))[k]:.1f}" for k in (1, 2, 3))] for x in (1, 5, 10, 50, 100, 200, 300)]
    return out, ["", "ns", "焊盘 V", "3.3 V 电源线 V", "栅极 V"], rows


def latch():
    import latch as L
    got = L.many([{"dist": d, "inj": 1e-3} for d in (10, 20)])
    t = [[q[0] * 1e9 for q in g["wave"]] for g in got]
    a = xy([("抽头离 10 µm", t[0], [q[2] for q in got[0]["wave"]], {"color": 1}), ("抽头离 20 µm", t[1], [q[2] for q in got[1]["wave"]], {"color": 2})], title="N 管源极底下的衬底，抬高了多少", xlabel="时间，ns（100 到 200 之间往焊盘里灌 1 mA）", ylabel="V", w=780, h=230,
           xlim=(0, 600), ylim=(0, 1.0), yticks=[0, 0.25, 0.5, 0.75, 1.0], hits=60)
    b = xy([("抽头离 10 µm", t[0], [max(0, q[1]) for q in got[0]["wave"]], {"color": 1}), ("抽头离 20 µm", t[1], [max(0, q[1]) for q in got[1]["wave"]], {"color": 2})], title="从 3.3 V 电源流进来的电流", xlabel="时间，ns", ylabel="mA", w=780, h=230,
           xlim=(0, 600), ylim=(0, 70), yticks=[0, 20, 40, 60], hits=60)
    rows = [[f"{x}", *(f"{at(t[k], [q[c] for q in got[k]['wave']], x):.2f}" for c in (2, 1) for k in (0, 1))] for x in (50, 105, 110, 150, 195, 210, 300, 590)]
    return [a, b], ["ns", "衬底 V，10 µm", "衬底 V，20 µm", "电流 mA，10 µm", "电流 mA，20 µm"], rows


def latchmap():
    import latch as L
    ds = (1, 1.4, 2, 3, 5, 7, 10, 14, 20, 30, 40)
    trig, hold = [L.trigger(d) * 1e3 for d in ds], [L.holding(d)[0] for d in ds]
    marks = [(1.75, "标准单元"), (10.75, "焊盘环"), (20, "规则")]
    a = xy([("要灌多少", list(ds), trig, {"dots": True})], title="至少往焊盘里灌多少，才锁得住", xlabel="抽头离源极，µm", ylabel="mA", w=390, h=310, xlog=True, ylog=True, xlim=(1, 40), ylim=(0.1, 100), xticks=[1, 2, 5, 10, 20, 40], vlines=marks)
    b = xy([("电源要降到", list(ds), hold, {"dots": True, "color": 2})], title="锁住以后，电源降到多少才灭", xlabel="抽头离源极，µm", ylabel="V", w=390, h=310, xlog=True, xlim=(1, 40), ylim=(0, 3.5), xticks=[1, 2, 5, 10, 20, 40], yticks=[0, 1, 2, 3],
           hlines=[(1.2, "1.2 V"), (3.3, "3.3 V")], vlines=marks)
    return [a, b], ["抽头离源极 µm", "至少要灌 mA", "电源降到 V"], [[f"{d:g}", f"{x:.2f}", f"{y:.2f}"] for d, x, y in zip(ds, trig, hold)]


def size():
    import size as S
    ns = list(range(16, 165, 4))
    areas = (0.1, 1, 3, 6)
    svg = xy([(f"电路要 {a:g} mm²", ns, [S.die(n, a)["area"] for n in ns], {"color": c}) for a, c in zip(areas, ("q3", "q4", "q5", "q7"))], title="整颗芯片的面积：平的一段由电路决定，往上翘的一段由焊盘决定", xlabel="焊盘的个数", ylabel="mm²", w=780, h=310,
             xlim=(16, 164), ylim=(0, 16), xticks=[16, 40, 56, 80, 100, 120, 140, 160], hits=40)
    rows = [[f"{n}", *(f"{S.die(n, a)['area']:.2f}" for a in areas)] for n in (16, 32, 48, 56, 80, 100, 120, 144, 160)]
    return [svg], ["焊盘", *(f"电路 {a:g} mm²" for a in areas)], rows


PLOTS = {"edges": edges, "ripple": ripple, "power": power, "clamp": clamp, "esd": esd, "latch": latch, "latchmap": latchmap, "size": size}

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in PLOTS:
        sys.exit(__doc__)
    svgs, head, rows = PLOTS[a[0]]()
    if "--json" in a:
        print(json.dumps({"svgs": svgs, "head": head, "rows": rows}, ensure_ascii=False))
    else:
        out = HERE / "build" / f"plot_{a[0]}.html"
        out.parent.mkdir(exist_ok=True)
        page(str(out), svgs)
        print(f"画好了：asic/chip/build/{out.name}")
