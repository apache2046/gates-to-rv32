"""“封装（上）”的数据图、打线图和正文里的数。全部来自 asic/package 里程序的真实运行；裸片换了大小、焊盘挪了位置，这里跟着变。

正文里对图说的话，在这里顺手核对：数据变了、话不再成立，就报错，不会悄悄留下一句假话。
"""
from __future__ import annotations

import functools
import json
import re
import sys
from pathlib import Path

import chart
import markup
import runner
from figlib import Fig
from genlib import GenError, chart_figure, data_block, gen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "asic" / "spice"))
from xyplot import xy  # noqa: E402

sys.path.remove(str(ROOT / "asic" / "spice"))
RING = ["asic/chip/pads.csv", "computer/pins.csv"]


def lab(cmd: str, files: str, ring: bool = True) -> str:
    """运行 asic/package 里的一条命令。files：这条命令用到哪几个文件（决定什么时候要重跑）。"""
    r = runner.run(f"python3 -B {cmd}", "asic/package", scope=[*(f"asic/package/{f}" for f in files.split()), *(RING if ring else [])])
    if r.rc:
        raise GenError(f"{cmd} 返回 {r.rc}\n{r.out[-1200:]}")
    return r.out


def data(cmd: str, files: str, ring: bool = True):
    return json.loads(lab(cmd, files, ring))


GEO, WIRES, HEAT = "bond.py shapes.py", "bond.py shapes.py coil.py", "qfn.py heat.py shapes.py bond.py"


def expect(ok: bool, text: str) -> None:
    if not ok:
        raise GenError(f"正文的话不再成立：{text}")


# ───────────────────────── 句子里的数 ─────────────────────────
@functools.lru_cache(None)
def facts() -> dict[str, str]:
    """正文里随芯片变化的数。写法：@gen package_say :: 一共 <<wires>> 根线……"""
    b, ln = data("bond.py numbers", GEO), data("line.py --json", f"line.py {GEO}")
    w, q = data("coil.py ours --json", WIRES), data("quote.py --json", f"quote.py {GEO} data/prices.csv")
    ours, small = data("qfn.py ours --json", HEAT)[:2]
    expect(not any(b["faults"].values()), "自己的打线图六条规则都过")
    expect(b["core"] == ["5", "30"], "内核的电源是 5 脚和 30 脚")
    m = lambda v: f"{v:.2f}"                                                                          # noqa: E731
    io, core, gnd = w["引脚电源 +3.3 V"], w["内核电源 +1.2 V"], w["引脚的地，打到底下"]
    gold = re.search(r"([\d.]+) mm³：铜 ([\d.]+) mg，([\d.]+) 美分；换成金 ([\d.]+) mg，([\d.]+) 美分", lab("weigh.py gold", f"weigh.py {GEO}"))
    spice = f"bounce.py {WIRES} data/io30.csv"
    g, c = data("bounce.py ground --json", spice), data("bounce.py count --json", spice)
    more = g["more"]["low"]
    wild = re.search(r"低电平 ([\d.]+) V", lab("bounce.py guess", spice))[1]
    one, three, pad = (g["rows"][k] for k in ("一根长线", "三根挨着的长线", "打到底部焊盘"))
    expect(0.6 < one["low"] < 0.78 and abs(more - 0.8) < 0.02 and float(wild) > 1.0, "一根长线：还没有过 0.8 V；电感大 25% 正好压在线上；凭感觉的数远远超过")
    expect(pad["sag"] > 4 * pad["up"], "地走底部焊盘以后，3.3 V 掉得比地跳得多得多")
    expect(b["pitch"] >= 0.09 and not q[0]["warn"], "焊盘间距在公开价目表的范围里")
    expect(abs(b["die"][0] * b["die"][1] / 5.25 - 1) < 0.15, "裸片和 iCE40UP5K 的差不多大")
    return {"low1": m(one["low"]), "up1": m(one["up"]), "low3": m(three["low"]), "low_ep": m(pad["low"]), "up_ep": m(pad["up"]), "sag": m(pad["sag"]), "more": m(more), "wild": wild, "space": f"{1000 * (b['pitch'] - b['open']):.0f}",
            "c1": f"{1000 * c[0][1]['up']:.0f}", "c16": m(c[4][1]["up"]), "c16x": m(16 * c[0][1]["up"]), "late": m(c[5][1]["late"] - c[0][1]["late"]), "three_l": m(g["wires"]["三根"][0]),
            "cu_c": gold[3], "die": f"{b['die'][0]:.2f} × {b['die'][1]:.2f}", "area": f"{b['die'][0] * b['die'][1]:.1f}", "wires": str(b["wires"]), "leads": str(b["leads"]), "down": str(b["down"]), "lo": m(b["lo"]), "hi": m(b["hi"]),
            "steep": f"{b['steep']:.0f}", "gap": f"{b['gap']:.0f}", "need": f"{b['need']:.0f}", "pitch": f"{1000 * b['pitch']:.0f}", "open": f"{1000 * b['open']:.0f}", "total": f"{b['total']:.0f}", "signals": str(b["signals"]),
            "empty": "、".join(map(str, b["empty"])), "idle": "、".join(b["idle"]), "fan": f"{0.5 / b['pitch']:.0f}", "dies": f"{ln['dies']:,}", "bond_h": f"{ln['bond']:.1f}", "attach_h": f"{ln['attach']:.1f}", "ratio": f"{ln['ratio']:.0f}",
            "one": f"{b['wires'] / 17:.1f}", "short": f"{w['最短的信号线']['nh']:.1f}", "long": f"{w['最长的信号线']['nh']:.1f}", "io_n": str(io["n"]), "io_l": m(io["nh"]), "io_one": f"{io['one']:.1f}", "io_pins": io["pins"],
            "core_l": m(core["nh"]), "gnd_n": str(gnd["n"]), "gnd_l": m(gnd["nh"]), "theta": f"{ours['theta']:.0f}", "loose": f"{small['theta']:.0f}", "warm": f"{0.05 * data('qfn.py ours --json', HEAT)[2]['theta']:.1f}",
            "cu": gold[2], "au": gold[4], "au_c": gold[5], "ten": f"{q[0]['each']:,.0f}", "ten_pack": f"{q[0]['pack']:,.0f}", "ten_si": f"{q[0]['silicon']:,.0f}", "forty": f"{q[2]['each']:,.0f}"}


def fill(text: str) -> str:
    """把 <<名字>> 换成 facts() 里的数。"""
    def put(m):
        if m[1] not in facts():
            raise GenError(f"没有 {m[1]} 这个数；有的是 {' '.join(facts())}")
        return facts()[m[1]]
    return re.sub(r"<<(\w+)>>", put, text)


@gen("package_say")
def say(pg, pos, kw, cap):
    return f"<p>{markup.inline(fill(cap), pg)}</p>"


# ───────────────────────── 打线图 ─────────────────────────
@gen("package_bonds")
def bonds(pg, pos, kw, cap):
    svg = lab("draw.py page good 620", f"draw.py {GEO}")
    return markup.figure(pg, svg, fill(cap), cls="draw", ident="package_bonds", src="由 pads.csv 生成")


@gen("package_breaks")
def breaks(pg, pos, kw, cap):
    out = []
    for name, title in (("mirror", "照着底视图画的"), ("rotate", "裸片转了 90 度"), ("straight", "地线全部直着拉"), ("shift", "裸片粘偏 0.6 mm")):
        svg = lab(f"draw.py page {name} 400", f"draw.py bugs/diagrams.py {GEO}")
        out.append(f'<div style="flex:1 1 380px;max-width:420px"><div style="text-align:center;font-weight:650;margin:2px 0 4px">{title}</div>{svg}</div>')
    return markup.figure(pg, '<div style="display:flex;flex-wrap:wrap;gap:14px;justify-content:center">' + "".join(out) + "</div>", cap, cls="draw", ident="package_breaks", src="由程序弄错、由程序查出")


@gen("package_data")
def widget_data(pg, pos, kw, cap):
    b = data("bond.py numbers", GEO)
    return data_block("package-data", {"die": round(b["die"][0], 3), "pitch": round(b["pitch"], 4), "d": 0.0203, "gap": round(b["gap"])})


# ───────────────────────── 电感、地弹 ─────────────────────────
@gen("package_parallel")
def parallel(pg, pos, kw, cap):
    rows = data("coil.py together --json", WIRES)
    one = rows[0][1]
    expect(rows[4][1] > 0.5 * one and rows[5][1] > 0.5 * one > rows[6][1] and 0.6 < rows[2][1] / one < 0.72, "五根、六根还有一根的一半多，七根降到一半以下，三根约三分之二")
    svg = xy([("实际", [n for n, _ in rows], [v for _, v in rows], {"dots": True, "color": 1}), ("互不影响的话", [n for n, _ in rows], [one / n for n, _ in rows], {"dots": True, "color": 2, "dash": True})], title="几根 3 mm 的线并排接在一起，间距 122 µm",
             xlabel="根数", ylabel="合起来的电感 nH", w=560, h=300, xlim=(0.7, 8.3), ylim=(0, 3.6), xticks=list(range(1, 9)), xname="{} 根", yname="{} nH")
    return chart_figure(pg, [svg], cap, ["根数", "实际 nH", "除以根数 nH"], [[str(n), f"{v:.2f}", f"{one / n:.2f}"] for n, v in rows], ident="package_parallel", src="计算")


@gen("package_wave")
def wave(pg, pos, kw, cap):
    r = data("bounce.py wave --json", f"bounce.py {WIRES} data/io30.csv")
    t = [x[0] for x in r]
    svg = xy([("一起翻转的输出", t, [x[1] for x in r], {"color": 1}), ("芯片的地", t, [x[2] for x in r], {"color": 2}), ("不动的低电平输出", t, [x[3] for x in r], {"color": 3})], title="16 个输出一起从 1 变 0，地只有一根长线", xlabel="时间 ns", ylabel="V", w=660, h=320,
             ylim=(-1.2, 3.8), yticks=[-1, 0, 1, 2, 3], hlines=[(0.8, "0.8 V：再高就读不准")], xname="{} ns", yname="{} V")
    pick = [min(r, key=lambda x: abs(x[0] - k)) for k in (1, 2, 3, 4, 5, 6, 7, 8)]
    return chart_figure(pg, [svg], cap, ["时间 ns", "输出 V", "芯片的地 V", "不动的低电平 V"], [[f"{x[0]:.1f}", *(f"{v:.2f}" for v in x[1:4])] for x in pick], ident="package_wave", src="ngspice")


@gen("package_count")
def count(pg, pos, kw, cap):
    r = data("bounce.py count --json", f"bounce.py {WIRES} data/io30.csv")
    n, v = [a for a, _ in r], [1000 * b["up"] for _, b in r]
    expect(13.5 < v[-1] / v[0] < 14.8 and 5.5 < v[3] / v[0] < 6.5, "32 个输出的地弹是一个的 14 倍，8 个是 6 倍")
    svg = xy([("实际", n, v, {"dots": True, "color": 1}), ("要是成正比", [1, 1240 / v[0]], [v[0], 1240], {"color": 2, "dash": True})], title="同时翻转的个数和芯片的地", xlabel="同时翻转的输出", ylabel="mV", w=560, h=300, xlim=(0, 34), ylim=(0, 1250), xname="{} 个", yname="{} mV")
    return chart_figure(pg, [svg], cap, ["个数", "芯片的地 mV", "成正比的话 mV", "输出晚了 ns"], [[str(a), f"{x:.0f}", f"{a * v[0]:.0f}", f"{b['late'] - r[0][1]['late']:.2f}"] for (a, b), x in zip(r, v)], ident="package_count", src="ngspice")


# ───────────────────────── 散热 ─────────────────────────
@gen("package_path")
def path(pg, pos, kw, cap):
    """热路：照一次计算的结果，把温升写在每一段上。"""
    d = data("qfn.py one", HEAT, ring=False)
    a, b, c = d["theta"] - d["pad"], d["pad"] - d["land"], d["land"]
    f = Fig(860, 214)
    y, xs = 112, (60, 330, 500, 800)

    def res(x0, x1, role, title, sub):
        m, n = (x0 + x1) / 2, 7
        f.wire((x0, y), "h", m - 42, arrow=False, width=2)
        z = " ".join(f"L{m - 42 + 84 * (k + .5) / n:.1f},{y + (-11 if k % 2 else 11)}" for k in range(n))
        f.raw(f'<path d="M{m - 42:.1f},{y} {z} L{m + 42:.1f},{y}" class="b-none s-{role}" stroke-width="2.4" stroke-linejoin="round"/>')
        f.wire((m + 42, y), "h", x1, arrow=False, width=2)
        f.text(m, y + 32, title, 13, "f-ink", weight=650)
        f.text(m, y + 52, sub, 12, "f-ink2")
        return m
    for (x0, x1), role, title, sub, v in zip(zip(xs, xs[1:]), ("comb", "ctl", "mem"), ("裸片、胶、底部焊盘", "焊锡", "过孔、铜平面、空气"), ("薄薄一层胶占了大头", "焊好了几乎不挡路", "板子就是散热器"), (a, b, c)):
        m = res(x0, x1, role, title, sub)
        f.text(m, y - 32, f"升 {v:.1f} K", 14, f"t-{role}", weight=700)
    for x, title, t in zip(xs, ("结", "底部焊盘", "板上的焊盘", "空气"), (25 + d["theta"], 25 + d["pad"], 25 + d["land"], 25)):
        f.dot(x, y, r=5)
        f.text(x, y - 66 if x in (330, 500) else y - 62, title, 13, "f-ink", weight=650)
        f.text(x, y - 46 if x in (330, 500) else y - 42, f"{t:.1f} °C", 12.5, "f-ink", mono=True)
        if x in (330, 500):
            f.line(x, y - 36, x, y - 7, width=1, dash=True)
    f.text(60, y + 32, "1 W 从这里进去", 12.5, "t-hot", weight=650)
    f.text(430, 200, "热流 1 W 相当于 1 A，温度相当于电压，热阻相当于电阻：三段的温升加起来，除以 1 W，就是 θJA", 12.5, "f-ink2")
    for w in f.lint():
        pg.warns.append(f"图 package_path：{w}")
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="package_path", src="算出来的温度")


@gen("package_theta")
def theta(pg, pos, kw, cap):
    r = data("qfn.py table --json", f"{HEAT} data/theta.csv", ring=False)
    off = {x["id"]: x["ours"] / x["theta"] - 1 for x in r}
    near = [k for k, v in off.items() if abs(v) <= 0.13]
    expect(len(near) == 10 and set(off) - set(near) == {"amk12", "amk64", "ti0", "ti16"}, f"十四组里十组相差不到 13%，对不上的是另外四组：{off}")
    who = ["Lattice", "Amkor", "ADI", "TI"]
    series = [("完全一致", [0, 90], [0, 90], {"color": "ink2", "dash": True, "hide": True})] + [(w, [x["theta"] for x in r if x["who"] == w], [x["ours"] for x in r if x["who"] == w], {"only_dots": True, "color": k + 1}) for k, w in enumerate(who)]
    svg = xy(series, title="十四组公布的 θJA，和我们算出来的", xlabel="厂家公布 K/W", ylabel="我们算出来 K/W", w=560, h=420, xlim=(0, 90), ylim=(0, 90), xname="公布 {}", yname="算出来 {}",
             notes=[(60, 77, "12 脚 3 × 3，1 个过孔", "end"), (45, 83, "20 脚，没有过孔", "end"), (31, 21, "64 脚 10 × 10，小裸片")])
    return chart_figure(pg, [svg], cap, ["厂家", "哪一颗", "公布 K/W", "算出来 K/W", "差"], [[x["who"], x["what"], f"{x['theta']:.1f}", f"{x['ours']:.1f}", f"{100 * off[x['id']]:+.0f}%"] for x in r], ident="package_theta", align="..rrr", src="计算与公布值")


@gen("package_unsolder")
def unsolder(pg, pos, kw, cap):
    r = {x["name"]: x["theta"] for x in data("qfn.py pad --json", HEAT, ring=False)}
    expect(r["底部焊盘没有焊上"] > 1.6 * r["照厂家说的焊"], "没焊上，热阻多出六成以上")
    rows = [("照厂家说的焊，16 个过孔", "照厂家说的焊"), ("底部焊盘没有焊上", "底部焊盘没有焊上"), ("焊上了，一个过孔也没有", "一个过孔也没有"), ("4 个过孔", "4 个"), ("36 个过孔", "36 个"), ("板子里没有铜平面", "板子里没有铜平面"), ("没有铜平面，也没有焊", "没有平面，也没有焊"), ("胶膜换成银胶", "胶膜换成银胶")]
    svg = chart.hbar_chart([(a, round(r[k])) for a, k in rows], title="同一颗 iCE40UP5K-SG48 的 θJA", unit=" K/W", w=700)
    return chart_figure(pg, [svg], cap, ["怎样焊", "θJA K/W", "1 W 时的结温 °C"], [[a, f"{r[k]:.1f}", f"{25 + r[k]:.0f}"] for a, k in rows], ident="package_unsolder", src="计算")


@gen("package_die")
def die(pg, pos, kw, cap):
    r = data("qfn.py die --json", HEAT, ring=False)
    b, mine = data("bond.py numbers", GEO), data("qfn.py ours --json", HEAT)[0]["theta"]
    side = (b["die"][0] * b["die"][1]) ** 0.5
    x = [float(v["name"].split()[0]) for v in r]
    svg = xy([("θJA", x, [v["theta"] for v in r], {"dots": True, "color": 1}), ("书里的芯片", [side], [mine], {"only_dots": True, "color": 2})], title="同一种封装，同一块板，裸片从小到大", xlabel="裸片边长 mm", ylabel="K/W", w=560, h=300, xlim=(0.8, 5.2), ylim=(0, 90),
             xname="{} mm", yname="{} K/W", legend=False, notes=[(side + 0.12, mine + 5, f"书里的芯片 {mine:.0f}")])
    return chart_figure(pg, [svg], cap, ["边长 mm", "θJA K/W"], [[f"{a:g}", f"{v['theta']:.1f}"] for a, v in zip(x, r)] + [[f"{side:.2f}（书里的芯片）", f"{mine:.1f}"]], ident="package_die", src="计算")
