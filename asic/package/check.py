#!/usr/bin/env python3
"""make check：把这一章的结论各抽查一项，再确认几处故意弄坏的确实会被看出来。不到一分钟。"""
from __future__ import annotations

import math
import sys

import bond
import bounce
import coil
import heat
import life
import line
import pick
import qfn
import quote
import shapes
import weigh
import widget
from shapes import PACKAGES

bad = 0


def expect(good: bool, what: str) -> None:
    global bad
    bad += not good
    print(("ok    " if good else "FAIL  ") + what, flush=True)


def diagrams() -> None:
    dia = bond.ours()
    r = bond.check(dia)
    v = bond.numbers(dia, r)
    expect(not r.faults, f"打线图：{v['wires']} 根线，六条规则都过，最窄 {v['gap']:.0f} µm（要 {v['need']:.0f}）")
    tight = bond.plan(bond.squeeze(bond.our_pads()[0], 80))
    t = bond.numbers(tight, bond.check(tight))
    expect(sum(t["faults"].values()) == 0 and t["gap"] < v["gap"] and abs(t["die"][0] - 1.76) < 0.005, f"焊盘挤到 80 µm：裸片 {t['die'][0]:.2f} mm，最窄 {t['gap']:.0f} µm，还过得去")
    core = [w.to for w in coil.groups(dia)["内核电源 +1.2 V"]]
    expect(core == ["5", "30"], f"内核的电源只算第 {'、'.join(core)} 脚；29 脚隔着 100 Ω，不算")
    import importlib
    sys.path.insert(0, str(shapes.HERE / "bugs"))
    names = importlib.import_module("diagrams").ALL
    sys.path.pop(0)
    caught = [n for n in names if bond.check(bond.broken(n)[0]).count()[bond.broken(n)[1]]]
    expect(len(caught) == len(names) == 8, f"故意弄错的 {len(names)} 张，每一张都被该抓它的规则抓住：" + "、".join(caught))
    far = bond.check(bond.plan(bond.ring(PACKAGES["QFN-72"], 0.8, 0.04), PACKAGES["QFN-72"])).count()["长度"]
    expect(far > 0, f"0.8 mm 的裸片放进 10 mm 的封装：{far} 根线超过 6 mm，长度那一条也抓得住")


def wires() -> None:
    ti = [[float(v) for v in r.values()] for r in shapes.data("ti_wires.csv")]
    d, s = coil.fit_ti()
    off = max(max(abs(coil.own(r[0], d / 1000) / r[1] - 1), abs(coil.mutual(r[0], s / 1000) / r[2] - 1), abs(coil.mutual(r[0], 2 * s / 1000) / r[3] - 1)) for r in ti)
    expect(off < 0.03, f"电感公式和 TI 的表：18 格，最多差 {100 * off:.1f}%")
    a, b = [(0, 0, 0), (3, 0, 0)], [(0, 0.08, 0), (3, 0.08, 0)]
    expect(abs(coil.neumann(a, b) / coil.mutual(3, 0.08) - 1) < 0.005, f"两根并排的直线：积分得互感 {coil.neumann(a, b):.3f} nH，公式是 {coil.mutual(3, 0.08):.3f}")
    two, half = coil.together([a, b], plane=None), coil.own(3) / 2
    expect(two > 1.4 * half, f"两根并联是 {two:.2f} nH；忘了互感就会说成 {half:.2f}，看得出来")
    worst = max(abs(coil.fuse(float(r["um"]) / 1000, float(r["mm"]), r["metal"]) / float(r["amp"]) - 1) for r in shapes.data("melt.csv"))
    expect(worst < 0.08, f"烧断一根线的电流：12 组公布的实测，最多差 {100 * worst:.0f}%")


def bounces() -> None:
    if not bounce.ngspice():
        print("跳过  没有 ngspice，地弹这一项不查（brew install ngspice / sudo apt install ngspice）")
        return
    ours, one, none = bounce.bounce("c1"), bounce.bounce("c2", n=32, gnd="一根"), bounce.bounce("c3", gnd="没有", vdd="没有")
    expect(ours["ok"], f"我们的芯片，16 个输出一起翻：不动的低电平 {ours['low']:.2f} V，不动的高电平 {ours['high']:.2f} V，都读得对")
    expect(not one["ok"], f"32 个输出只靠一根地线：低电平被抬到 {one['low']:.2f} V，超过 0.8，抓得住")
    expect(none["up"] < 0.02 and none["sag"] < 0.02, f"没有电感就没有地弹：地跳 {1000 * none['up']:.0f} mV，3.3 V 掉 {1000 * none['sag']:.0f} mV")


def heats() -> None:
    (a, b), (c, d) = heat.slab(), heat.disc()
    expect(abs(a / b - 1) < 0.001 and abs(c / d - 1) < 0.01, f"导热：平板差 {100 * (a / b - 1):+.2f}%，圆板差 {100 * (c / d - 1):+.2f}%（精确解）")
    book = {r["id"]: r for r in shapes.data("theta.csv")}
    names = ["up5k", "up5k_w1", "up5k_w2", "amk44", "amk52", "amk12"]
    out = dict(zip(names, qfn.many([qfn.published(book[k]) for k in names])))
    off = {k: out[k]["theta"] / float(book[k]["theta"]) - 1 for k in names}
    expect(abs(off["up5k"]) < 0.03 and abs(out["up5k"]["balance"] - 1) < 0.001, f"iCE40UP5K：{out['up5k']['theta']:.1f} K/W，公布 37.1；放进去的热都散走了")
    expect(all(abs(off[k]) < 0.06 for k in names[1:5]), "没有凑过的四组：" + "、".join(f"{100 * off[k]:+.0f}%" for k in names[1:5]))
    expect(off["amk12"] > 0.2, f"对不上的那一组仍然对不上（12 脚 3 × 3，{100 * off['amk12']:+.0f}%）：正文写明了，不许悄悄变好")
    loose = qfn.many([dict(qfn.UP5K, solder=False), dict(qfn.UP5K, watt=4.0)])
    expect(loose[0]["theta"] > 1.5 * out["up5k"]["theta"], f"底部焊盘没有焊上：{loose[0]['theta']:.0f} K/W")
    expect(4 * loose[1]["theta"] > 3 * 37.1, f"故意忘了“只算四分之一”，功率放成四倍：温升 {4 * loose[1]['theta']:.0f} K，对不上 37.1")


def sums() -> None:
    f = weigh.facts()
    expect(abs(f["total"] / 143 - 1) < 0.01 and abs(f["die"] / f["die_said"] - 1) < 0.05, f"称重：合计 {f['total']:.1f} mg，申报 143；由质量推出的裸片 {f['die']:.2f} mm²，申报 {f['die_said']:.2f}")
    w, h = bond.ours().die
    n, rough = line.dies(w, h), math.pi * 97 ** 2 / ((w + 0.08) * (h + 0.08)) - math.pi * 194 / math.sqrt(2 * (w + 0.08) * (h + 0.08))
    expect(abs(n / rough - 1) < 0.02, f"一片晶圆 {n} 颗，常用的估算公式给 {rough:.0f}")
    expect(line.dies(w, h, 0.15) < 0.95 * line.dies(w, h, 0.05), "划片槽从 50 加宽到 150 µm，颗数明显变少")
    expect(line.dies(1, 1, 0.15) / line.dies(1, 1, 0.05) < line.dies(w, h, 0.15) / line.dies(w, h, 0.05), "裸片越小，划片槽越占地方")
    expect(abs(life.steam(100) / 0.101325 - 1) < 0.002, f"100 °C 的蒸汽正好一个大气压（{life.steam(100):.4f} MPa）")
    e, v, got = life.esd(2000), 2000.0, 0.0
    while v > 10.001:                                                              # 一步一步放电：引脚拉在 10 V，电流 = (电容上的电压 − 10) / 1500
        i = (v - 10) / 1500
        got, v = got + 10 * i * 1e-10, v - i * 1e-10 / 100e-12
    expect(abs(1e6 * got / e["chip"] - 1) < 0.01 and e["chip"] < 0.02 * e["stored"], f"2000 V 的人体放电：电容里 {e['stored']:.0f} µJ，落进芯片的只有 {e['chip']:.1f} µJ，一步一步放电也是这个数")
    a, b = life.speedup(125, 55), life.speedup(150, 55)
    expect(abs(a / 77 - 1) < 0.03 and abs(b / 258 - 1) < 0.03, f"加速倍数 {a:.0f} 和 {b:.0f}，ADI 的表上是 77 和 258")
    wrong = math.exp(0.7 / 8.617e-5 * (1 / 55 - 1 / 125))
    expect(wrong > 1e6, f"故意用摄氏度代进公式：{wrong:.0e} 倍，一眼看得出错")
    expect(abs((1 - life.proves(231, 0.9)) ** 231 - 0.1) < 1e-9, f"231 颗一颗没坏，九成把握只能说坏的不超过 {100 * life.proves(231, 0.9):.2f}%")
    wish = dict(pins=48, area=60, h=1.0, theta=40)
    good = [r["name"] for r in pick.table() if set(pick.judge(r, wish).values()) == {"ok"}]
    expect(good == ["UFQFPN48"], "挑封装：48 脚、60 mm²、1 mm、40 K/W，只剩 " + "、".join(good))
    ten, five = quote.quote(10, (2.0, 1.5), 80, 65.8), quote.quote(5, (2.0, 1.5), 80, 65.8)
    by_hand = 2800 * 3.0 + 520 + 375 + 10 * 155                                    # 价目表上的四个数，手工加一遍
    expect(ten["total"] == by_hand and five["total"] == by_hand and five["each"] == 2 * ten["each"], f"报价：3 mm² 的裸片封 10 颗 {ten['total']:,.0f} 欧元，和手工加的一样；只要 5 颗也按 10 颗收")


def main() -> int:
    for part in (sums, diagrams, wires, bounces, heats):
        part()
    good, text = widget.compare()
    expect(good, "网页上的两个部件：" + text)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
