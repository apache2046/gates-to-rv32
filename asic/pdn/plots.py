#!/usr/bin/env python3
"""把几个实验画成曲线（make plot-名字，存成 build/plot_名字.html，用浏览器打开）。书里的图也是它画的。

    current   一个时钟周期里的电流        droop    片上的电压，有没有去耦电容单元        volts    电压和最慢的路
    xtalk     邻居不动、同向、反向时的波形      align    邻居早一点、晚一点动
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "spice"))
from xyplot import page, xy  # noqa: E402


def pick(xs: list, n: int) -> list:
    return xs[::max(1, len(xs) // n)]


def current():
    from pulse import load
    w = [x * 1e3 for x in load()]
    t, mean = [k * 0.02 for k in range(len(w))], sum(w) / len(w)
    svg = xy([("电流", t, w)], title="处理器一个时钟周期里从电源取的电流（815 个周期叠起来平均）", xlabel="时钟上升沿之后，ns", ylabel="mA", w=780, h=290, xticks=[0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20], hits=60,
             hlines=[(mean, f"平均 {mean:.1f}")], notes=[(1.5, max(w) - 6, f"{max(w):.0f} mA"), (4.6, 34, "触发器翻完，组合逻辑接着翻"), (11.5, 140, "时钟的下降沿，树再翻一遍")])
    cuts = [0, 1, 2, 3, 4, 6, 10, 11, 12, 20]
    rows = [[f"{a} – {b}", f"{sum(w[a * 50:b * 50]) / (b - a) / 50:.2f}", f"{max(w[a * 50:b * 50]):.1f}"] for a, b in zip(cuts, cuts[1:])]
    return [svg], ["ns", "平均 mA", "最高 mA"], rows


def droop():
    from pulse import VDD, droop as run, on_die
    a, b = on_die()
    t = [k * 0.02 for k in range(1000)]
    full, bare = ([(v - VDD) * 1e3 for v in run(c)] for c in (a + b, b))
    svg = xy([("有去耦电容单元", t, full), ("只靠逻辑门自己的电容", t, bare, {"dash": True})], title="同一颗处理器，片上的电压比 1.8 V 高低多少", xlabel="时钟上升沿之后，ns", ylabel="mV", w=780, h=310, ylim=(-460, 240),
             yticks=[-400, -300, -200, -100, 0, 100, 200], xticks=[0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20], hlines=[(-180, "低 10%")], hits=60)
    rows = [[f"{x:.1f}", f"{full[round(x / 0.02)]:.1f}", f"{bare[round(x / 0.02)]:.1f}"] for x in (0, 0.5, 1.0, 1.34, 2, 3, 4, 5, 7, 10, 11.3, 12, 13, 15, 18)]
    return [svg], ["ns", "有去耦电容单元 mV", "没有 mV"], rows


def volts():
    from sta import fit, rows as table
    r = [(x["corner"], x["temp_C"], float(x["volt"]), float(x["min_period_ns"])) for x in table("rv32_volts.csv")]
    pts = [(v, t) for c, d, v, t in r if (c, d) == ("ss", "-40")]
    k, vt, a, _ = fit(pts)
    xs = [1.26 + 0.01 * n for n in range(52)]
    groups = [("慢，-40 °C", pts, 1), ("慢，100 °C", [(v, t) for c, d, v, t in r if (c, d) == ("ss", "100")], 2), ("快，-40 °C", [(v, t) for c, d, v, t in r if c == "ff"], 3)]
    svg = xy([("式子", xs, [k * v / (v - vt) ** a for v in xs], {"color": 1, "hide": True})] + [(n.replace("-", "−"), [p[0] for p in g], [p[1] for p in g], {"only_dots": True, "color": c}) for n, g, c in groups],
             title="同一份版图，电源电压不同，最慢的路要多长的周期", xlabel="电源电压，V", ylabel="ns", w=640, h=310, ylim=(0, 70), xlim=(1.25, 2.0), hlines=[(20, "时钟 20 ns")], vlines=[(1.6, "慢工艺角的库")])
    return [svg], ["工艺角、温度", "电压 V", "周期 ns"], [[f"{c} {d} °C".replace("-", "−"), f"{v:.2f}", f"{t:.3f}"] for c, d, v, t in r]


def xtalk():
    from ng import cross, many, run
    from xtalk import HOLD_HIGH, OPPOSITE, QUIET, SAME
    names = [("邻居不动", QUIET), ("邻居也上升", SAME), ("邻居下降", OPPOSITE), ("v 停在 1.8 V，邻居下降", HOLD_HIGH)]
    got = many(lambda c: run("xtalk.sp", c[1]), names)
    t0 = cross(got[0].wave[0], got[0].wave[3], 0.9)

    def curve(r, k):
        t = [(x - t0) * 1e12 for x in r.wave[0]]
        keep = [i for i, x in enumerate(t) if -60 <= x <= 1000]
        return pick([t[i] for i in keep], 180), pick([r.wave[k][i] for i in keep], 180)
    one = xy([(n, *curve(r, 4)) for (n, _), r in zip(names[:3], got)], title="v 上升：同一根线，末端的波形", xlabel="v 的输入翻转之后，ps", ylabel="V", w=400, h=300, ylim=(-0.5, 2.0), hlines=[(0.9, "")])
    two = xy([("邻居 a 的末端", *curve(got[3], 2), {"color": 2}), ("v 的末端", *curve(got[3], 4), {"color": 1})], title="v 停在 1.8 V：被拉下去一个坑", xlabel="同一个时间轴，ps", ylabel="V", w=384, h=300, ylim=(-0.5, 2.0), hlines=[(0.9, "")])
    rows = [[n, "–" if k == 3 else f"{(cross(r.wave[0], r.wave[5], 0.9) - t0) * 1e12:.1f}", f"{min(r.wave[4]):.3f}", f"{max(r.wave[4]):.3f}"] for k, ((n, _), r) in enumerate(zip(names, got))]
    return [one, two], ["情形", "延迟 ps", "末端最低 V", "末端最高 V"], rows


def align():
    from ng import many
    from xtalk import OPPOSITE, QUIET, SAME, SKEWS, delay
    quiet = delay(QUIET)
    a, b = ([d - quiet for d in many(lambda s, c=c: delay({**c, "skew": s}), SKEWS)] for c in (OPPOSITE, SAME))
    x = [s * 1e12 for s in SKEWS]
    svg = xy([("邻居反向", x, a, {"dots": False}), ("邻居同向", x, b)], title="邻居在不同的时刻动，v 的延迟变多少", xlabel="邻居比 v 晚多少，ps（负数是早）", ylabel="ps", w=700, h=310, ylim=(-240, 320), yticks=[-200, -100, 0, 100, 200, 300], hits=40)
    return [svg], ["邻居晚 ps", "反向 ps", "同向 ps"], [[f"{s:+.0f}", f"{p:+.1f}", f"{q:+.1f}"] for s, p, q in zip(x, a, b) if round(s) % 100 == 0 or 340 < s < 430]


PLOTS = {f.__name__: f for f in (current, droop, volts, xtalk, align)}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in PLOTS:
        print("可以画的：" + " ".join(PLOTS))
        return 1
    svgs, head, rows = PLOTS[argv[0]]()
    if "--json" in argv:
        print(json.dumps({"svgs": svgs, "head": head, "rows": rows}, ensure_ascii=False))
        return 0
    (HERE / "build").mkdir(exist_ok=True)
    page(str(HERE / "build" / f"plot_{argv[0]}.html"), svgs)
    print(f"build/plot_{argv[0]}.html")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
