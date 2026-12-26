#!/usr/bin/env python3
"""make check：每个程序拿一个别的办法得到的答案对一遍（教科书的公式、别人印出来的数、另一种算法），再故意弄错几处，看露不露馅。"""
from __future__ import annotations

import math
import sys

import budget
import bumps
import cost
import drop
import escape
import panel
import pitch
import reach
import stack
import warp
import wirecap
from common import Checks, inputs, rows

ck = Checks()


def connections() -> None:
    ways = {w["id"]: w for w in rows("ways")}
    ring = len(bumps.die()["pads"])
    p, d = inputs("pitch"), bumps.die()
    ck(abs(d["w"] - 1000 * p["side"]) < 1 and abs(d["core"][2] - 1000 * inputs("drop")["side"]) < 1, f"裸片 {d['w']:g} µm、核心 {d['core'][2]:g} µm，和 data/inputs.csv 里写的一样")
    west = sorted(r["y"] for r in d["pads"] if r["x"] < 200)
    gap = west[1] - west[0]
    n, most = pitch.count({"shape": "edge", "pitch": gap}, p["side"], p["corner"]), pitch.count(ways["wire"], p["side"], p["corner"])
    ck(n == ring and most > ring, f"一圈焊盘：间距 {gap:g} µm，算出 {n} 个，版图上真有 {ring} 个；挤到 80 µm 可以排 {most} 个")
    more = pitch.count(ways["hb9"], 10) / pitch.count(ways["ball"], 10)
    ck(150 < more < 250, f"间距 9 µm 比 130 µm 多 {more:.0f} 倍的连接；AMD 讲 3D V-Cache 时说 200 倍")


def bump_rules() -> None:
    d = bumps.die()
    box = (d["w"], d["h"], d["seal"])
    for name, limit in (("ok", 0), ("close", 1), ("seal", 1), ("square", 1)):
        bad = bumps.check(rows(str(bumps.BUILD.parent / f"bugs/bumps_{name}.csv")), *box)
        ck((len(bad) > 0) == bool(limit), f"bugs/bumps_{name}.csv：查出 {len(bad)} 处" + ("" if bad else "，本来就没有错"))


def supply() -> None:
    named, used = [r for r in rows("die") if r["name"] == "VDD"], [k for k, _, _ in drop.feeds()]
    ck(sorted(used) == sorted(r["pin"] for r in named if r["board"] == "+1V2") and len(used) < len(named),
       f"核心的电从第 {'、'.join(map(str, used))} 号脚进；第 {'、'.join(str(r['pin']) for r in named if r['pin'] not in used)} 号脚的焊盘也叫 VDD，板子上隔着 100 Ω，不算")
    p, n = inputs("drop"), 41
    rho = p["sheet"] / p["fill"]
    v = max(map(max, drop.edges(p, n, 1.0))) / rho
    # 正方形四边接地、均匀注入：级数解的最大值是 0.073671
    exact = 1 / 8 - 4 / math.pi ** 3 * sum((-1) ** ((k - 1) // 2) / (k ** 3 * math.cosh(k * math.pi / 2)) for k in range(1, 40, 2))
    ck(abs(v / exact - 1) < .01, f"四条边供电：{v:.5f} × 方块电阻 × 电流，级数解是 {exact:.5f}")
    strip = drop.solve(n, 1 / n / n, 1 / rho, {(0, j): 2 / rho for j in range(n)})
    ck(abs(max(map(max, strip)) / (rho / 2) - 1) < .01, f"只从一条边供电：{max(map(max, strip)) / rho:.4f}，精确值是 0.5")


def escaping() -> None:
    p, bad = inputs("escape"), 0
    for q in escape.PITCH:
        for kind, _ in escape.KIND:
            w, r = p[kind], p["pad"] * q / 2
            x, n = r + w, 0                                                       # 另一种算法：从左边焊盘的边上起，一根一根往缝里放
            while x + w + w <= q - r + 1e-9:                                      # 放下这一根，右边还得空出一个线宽
                x, n = x + 2 * w, n + 1
            bad += n != escape.through(p, q, w)
    ck(bad == 0, f"缝里穿得过几根线：公式和一根一根地放，{len(escape.PITCH) * len(escape.KIND)} 种情形里有 {bad} 种不一样")


def wires() -> None:
    c = [wirecap.capacitance(.4 * k, .9 * k, .4 * k, .9 * k) for k in (1, 25)]
    ck(abs(c[0] / c[1] - 1) < 1e-3, f"截面放大 25 倍，每毫米的电容还是 {c[0]:.3f} pF")
    for w, t in ((1, 1), (4, 1), (1, 2)):
        fit = wirecap.EPS0 * 4.1 * (1.15 * w + 2.80 * t ** .222)         # Sakurai 和 Tamaru 1983 年给单根线、单层地拟合的公式
        got = wirecap.capacitance(w, t, 9, 1, up=9, cells=8)
        ck(abs(got / fit - 1) < .05, f"单根 {w} × {t} 的线离地 1：{got:.3f} pF/mm，1983 年的拟合公式给 {fit:.3f}")
    # 理想电源、另一头悬空的均匀 RC 线有级数解：阶跃响应 1 − 4/π Σ (−1)^k / (2k+1) exp(−((2k+1)π/2)² t / RC)
    p = {**inputs("reach"), "rs": 0, "cl": 0}
    rc = reach.resistance(p) * 3 * p["c"] * 3                                # ps
    step = lambda t: 1 - 4 / math.pi * sum((-1) ** k / (2 * k + 1) * math.exp(-((2 * k + 1) * math.pi / 2) ** 2 * t / rc) for k in range(60)) if t > 0 else 0.0          # noqa: E731
    ui = 1000 / p["rate"]
    exact = max(step(t) - step(t - ui) for t in [ui * (1 + k / 200) for k in range(400)])
    got = max(reach.pulse(p, 3.0)[1])
    ck(abs(got - exact) < .003, f"3 mm 的线，单个 1 的峰值：梯形网络 {got:.4f}，级数解 {exact:.4f}")
    a, b = reach.longest(p), reach.longest({**p, "w": 2 * p["w"], "t": 2 * p["t"]})
    ck(abs(b / a - 2) < .01, f"只看线本身：尺寸加倍，最远距离是 {b / a:.3f} 倍")


def bandwidth() -> None:
    links = {(r["kind"], r["rate"]): r for r in rows("links")}
    for key, printed in ((("std", 4), 28), (("std", 64), 448), (("adv", 4), 165), (("adv", 64), 2634)):
        got = budget.per_mm(links[key])
        ck(abs(got / printed - 1) < .01, f"{links[key]['name']} {key[1]}G：算出每毫米 {got:.0f} GB/s，白皮书印的是 {printed}")
    n, used = panel.fit(100, inputs("panel"), 300, 0)
    ck(n == 4, f"300 mm 的晶圆放得下 {n} 个 100 mm 见方的封装，用掉 {used:.0f}% 的面积")


def finite(p: dict, joint: str) -> float:
    """热的另一种算法：每 1 µm 切一片，热源放在晶体管那一片，直接解每一片的温度（追赶法）。返回最底下的温升。"""
    n, a, slabs = p["n"], p["area"], []                                           # slabs：从下往上，(导热率 W/mK，这一片发的热)
    def put(um, k, heat=0.0):
        m = max(1, round(um / 0.5))
        for i in range(m):
            slabs.append((um / m, k, heat if i == 0 else 0.0))
    put(p["base"], p["ksi"], p["pbase"])
    for _ in range(n):
        put(p[joint], p[joint] / p["r" + joint])                                  # 厚度（µm）÷ 热阻（mm²K/W）正好是 W/mK
        put(p["wiring"], p["kwiring"])
        put(p["die"] - p["wiring"], p["ksi"], p["pdram"] / n)
    rest = p["limit"] - stack.height(p, joint)
    if rest > 0:
        put(rest, p["ksi"])
    # 热全往上走：从最上面往下累加温升，每一片里流过的是它下面所有热源之和
    t, flow = (p["pbase"] + p["pdram"]) / (p["h"] * a * 1e-6), p["pbase"] + p["pdram"]
    for um, k, heat in reversed(slabs):
        t += (flow - heat / 2) * um * 1e-3 / (k * a * 1e-3)
        flow -= heat
    return t


def stacks() -> None:
    p = inputs("stack")
    for j in stack.ZH:
        a, b = stack.rise(p, j), finite(p, j)
        ck(abs(a / b - 1) < .01, f"16 层，{stack.ZH[j]}：热阻相加 {a:.2f} K，切成半微米的薄片再算 {b:.2f} K")
    ck(stack.height(p, "bump") > p["limit"] > stack.height(p, "hybrid"), f"16 层：微凸点 {stack.height(p, 'bump'):.0f} µm 超过 {p['limit']}，混合键合 {stack.height(p, 'hybrid'):.0f} µm 不超")
    save = lambda q: 1 - stack.inside(q, "hybrid") / stack.inside(q, "bump")       # noqa: E731
    ck(save({**p, "wiring": 0}) > .5 > save(p), f"故意忘掉布线层：混合键合好像能省 {100 * save({**p, 'wiring': 0}):.0f}%，算上只有 {100 * save(p):.0f}%")


def bending() -> None:
    got, exact = 100 * warp.rise(warp.curve(1, 100, 0, 1, 100, 10), 100, 100), 1000 * 1.5 * 10e-6 * 100 / 2 * 100 ** 2 / 8
    ck(abs(got / exact - 1) < 1e-9, f"两层一样厚一样硬，差 100 °C：弯 {got:.1f} µm，精确值 {exact:.1f}")
    p = inputs("warp")
    for name in ("soft95", "soft135"):                                             # 论文里量到的点，用最小二乘法求每度弯多少
        pts = [(r["temp"], r[name]) for r in rows("bend") if r[name] != ""]
        mt, mb = sum(t for t, _ in pts) / len(pts), sum(b for _, b in pts) / len(pts)
        real, swing = -sum((t - mt) * (b - mb) for t, b in pts) / sum((t - mt) ** 2 for t, _ in pts), dict(pts)[p["room"]] - dict(pts)[p["peak"]]
        ck(abs(warp.slope(p) / real - 1) < .1, f"真的封装，填充胶 {name[4:]} °C 变软：炉子里量到每度弯 {real:.2f} µm，从桌上到最热一共 {swing}；我们算 {warp.slope(p):.2f} 和 {warp.slope(p) * (p['peak'] - p['room']):.0f}")
    big, h, tilt, n = {**p, "size": 33, "body": 70}, 0.0, 0.0, 20000
    for i in range(n):                                                                 # 另一种算法：从正中间往边上一小步一小步走，记住现在的斜度和高度
        step = big["body"] / 2 / n
        tilt += step * (warp.layers(big) if (i + .5) * step < big["size"] / 2 else 0)
        h += 1000 * step * tilt
    ck(abs(h / warp.slope(big) - 1) < .001, f"裸片 33 mm、基板 70 mm：从桌上到最热一共 {warp.slope(big) * (p['peak'] - p['room']):.0f} µm，一小步一小步走出来是 {h * (p['peak'] - p['room']):.0f}")
    ck(warp.bend(p, p["room"]) > 0 > warp.bend(p, p["peak"]), "放在桌上中间拱起，进了炉子四角翘起")
    ck(not warp.fits(p, p["room"]) and warp.fits(p, p["peak"]) and not warp.fits({**p, "flat": 165}, p["peak"]), "200 °C 时平，桌上太弯；故意改成 165 °C 时平，炉子里也太弯")
    turned = {**p, "die": p["sub"], "edie": p["esub"], "adie": p["asub"], "sub": p["die"], "esub": p["edie"], "asub": p["adie"]}
    ck(warp.slope(turned) < 0, "故意把裸片和基板上下放反：弯的方向也反了")


def money() -> None:
    p = inputs("cost")
    n = cost.dies_on_wafer(100.0)
    usual = math.pi * 147 ** 2 / 10.1 ** 2 - math.pi * 2 * 147 / math.sqrt(2) / 10.1
    ck(abs(n / usual - 1) < .05, f"300 mm 晶圆上 10 × 10 mm 的裸片：一颗一颗数是 {n}，常用的公式给 {usual:.0f}")
    ck(cost.crossover({**p, "d0": 1e-9}, 2) is None, "没有缺陷的话，拆开永远不划算")
    one = cost.system(p, 1)
    ck(.4 < one["defects"] / one["total"] < .5, f"5 nm、800 mm² 一颗：缺陷占全部花费的 {100 * one['defects'] / one['total']:.0f}%；论文说超过一半，它的封装价没有公布")
    ck(cost.yield_of(800, .11, 10) > .1 > cost.yield_of(800 * 100, .11, 10), f"故意把 mm² 当成 cm²：良率会从 {100 * cost.yield_of(800, .11, 10):.0f}% 变成 {100 * cost.yield_of(80000, .11, 10):.4f}%")
    a, b = cost.system({**p, "cover": 0}, 8), cost.system(p, 8)
    ck(a["total"] > 2 * b["total"], f"故意不测试就装 8 颗：一个好封装从 {b['total']:.0f} 变成 {a['total']:.0f} 美元")


def main() -> int:
    for f in (connections, bump_rules, supply, escaping, wires, bandwidth, stacks, bending, money):
        f()
    import widgets
    widgets.compare(ck)
    return ck.done()


if __name__ == "__main__":
    sys.exit(main())
