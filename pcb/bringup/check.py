"""make check：每个程序的结论抽查几项，能和公式、和别人发表的数对的就对一遍；再确认故意弄坏以后，真的会被看出来。

    python3 check.py                  全部，大约一分钟半（第一次还要编译自检用的仿真器）
    python3 check.py --bug 名字       换上 bugs/ 里弄坏的那一段，只查算数的几项；这时应当失败
"""
import importlib.util
import json
import math
import subprocess
import sys
from pathlib import Path

import atlas
import board
import faults
import first
import five
import halve
import judge
import ng
import order
import oven
import oven_ng
import probe
import selftest
import smoke
import who
import wobble
from bench import Bench
from circuit import Diode, Ohm, Supply, solve
from show import given

HERE = Path(__file__).resolve().parent
bad = 0
WRONG = ("overhang", "greedy", "twoway")                                     # bugs/ 里弄坏的程序，每一个都要被下面的某一项抓住


def expect(good, what):
    global bad
    bad += not good
    print(("ok    " if good else "FAIL  ") + what)


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / "bugs" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def plant(name):
    """把 bugs/名字.py 里的东西换进对应的模块。"""
    m = load(name)
    for home, key in m.INTO:
        setattr({"oven": oven, "halve": halve, "Diode": Diode}[home], key, getattr(m, key))


def sums():
    """不用外面的工具，几秒钟就算完的。"""
    # 3.3 V、330 Ω、一只绿灯。手算：灯先当 1.9 V，电流 (3.3 − 1.9) / 330 = 4.2 mA；再用二极管的公式倒过来核对
    v = solve(3, [Supply(1, 0, 3.3), Ohm(1, 2, 330.0), Diode(2, 0, "green")])
    i = (v[1] - v[2]) / 330
    d = Diode(2, 0, "green")
    back = d.nvt * math.log(i / d.isat + 1) + i * d.r
    expect(3.5e-3 < i < 5e-3 and abs(back - v[2]) < 1e-3, f"一只电阻一只灯：{1000 * i:.2f} mA，灯上 {v[2]:.3f} V，公式倒回去 {back:.3f} V")
    b = board.load("count4")
    t = Bench(b, {"open": ["U2.16"]}).on()
    expect(2.5 < t.volt("U2.16") < 3.1 and abs(t.volt("U2.16p") - 3.3) < 0.01, f"计数器的电源脚没有焊：脚上还有 {t.volt('U2.16'):.2f} V，是从别的脚溜进来的")
    # 一颗芯片装反了：只有保护二极管在导电
    row = [smoke.worst(b, {"turn": {"U2": {str(k + 1): str((k + 8) % 16 + 1) for k in range(16)}}}, a) for a in (0.05, 3.0)]
    expect(not row[0][5] and row[1][5], f"芯片装反：限流 50 mA 时 {row[0][4]}，给 3 A 时 {row[1][4]}")
    # 焊接
    got, want, tau = oven_ng.plain()
    expect(abs(got - want) < 0.05, f"光板进炉子：公式说落后 {want:.1f} °C，程序算 {got:.1f} °C")
    whole = oven.grid(board.load("g1"))[2]
    expect(all(abs(sum(w for _, w in p[5]) - 1) < 1e-9 for p in whole), f"{len(whole)} 个零件，每一个的重量都压在板子上")
    # 对半分
    a = atlas.load("count4")
    who = [k for k, r in enumerate(a["rows"]) if not all(atlas.same(x, y, n) for x, y, n in zip(r, a["good"], a["names"]))]
    out = {}
    halve.tree(a["rows"], who, a["names"], 0, out)
    expect(halve.mean(out) < 4, f"{len(who)} 种毛病，挑信息量最大的量，平均 {halve.mean(out):.1f} 表")
    # 探头：公式；LeCroy 的文章里 200 nH、9.5 pF 响在 115 MHz 附近（data/SOURCE.txt）
    f, over = probe.formula(100e-9, 10.0, 10e-12)
    rows = probe.ring(100e-9, 10.0, 10e-12, edge=1e-12)
    top, _, heard = probe.look(rows)
    expect(abs(heard / f - 1) < 0.03 and abs(top / probe.V - 1 - over) < 0.02, f"铃声 {heard / 1e6:.0f} MHz，公式 {f / 1e6:.0f}；过冲 {top / probe.V - 1:.0%}，公式 {over:.0%}")
    lecroy = 1 / (2 * math.pi * math.sqrt(200e-9 * 9.5e-12)) / 1e6
    expect(abs(lecroy - 115) < 2, f"LeCroy 量出来大约 115 MHz，公式 {lecroy:.0f}")
    pairs = [(25, 24), (25, 100), (25, 40), (12.5, 24), (12, 10)]
    expect(all(abs(probe.counted(probe.sampled(x, fs, 6000), fs) - probe.alias(x, fs)) < 0.02 * fs for x, fs in pairs), "采样太慢时看到的假频率，数出来的和公式一样")
    expect(all(wobble.dice(1 / k, wobble.needed(1 / k)) < 0.056 for k in (2, 5, 10)), "时好时坏：没有修好的板子，混过去的都不到 5% 左右")
    expect(wobble.needed(0.01) == 299 and abs(wobble.least_rate(1, 10) - (1 - 0.95 ** 0.1)) < 1e-6, "1% 的机会要连着好 299 次，口诀说 300")


def whole():
    """要网表里全部毛病的图鉴，要外面的工具。"""
    for f in sorted((HERE / "bugs").glob("cart_*.csv")):
        found = order.cart(f, 5)
        expect(len(found) == 1, f"购物车 {f.name}：{'；'.join(found) or '没有看出来'}")
    b = board.load("g1")
    at = {q["pad"]: q["at"] for q in b.pads if q["ref"] == "J2"}
    gap = [round(abs(at[p][1] - at[q][1]), 2) for p, q in (("6", "1"), ("11", "6"))]
    jack = [q["at"] for q in b.pads if q["ref"] == "J5"]
    mid = [sum(p[k] for p in jack) / len(jack) for k in (0, 1)]
    pegs = [h["drill"] for h in sorted((h for h in b.data["holes"] if not h["plated"]), key=lambda h: math.dist(h["at"], mid))[:2]]
    expect(gap == [1.98, 1.98] and pegs == [1.0, 1.0], f"照厂家的图画的焊盘：VGA 插座三排针隔 {gap[0]}、{gap[1]} mm，耳机插座的定位孔 {pegs[0]}、{pegs[1]} mm")
    for f in sorted((HERE / "bugs").glob("recipe_*.py")):
        got = oven.judge(oven.bake(b, oven.curve(load(f.stem).RECIPE), "toaster"), oven.PASTE[0])
        expect(any(g[5] for g in got), f"炉子 {f.name}：{next((g[0] + '，' + g[5] for g in got if g[5]), '没有看出来')}")
    hot = [oven.lamp(oven.bake(b, oven.curve(r), way)) for way, r in (("oven", oven.RECIPES["oven", 0]), ("toaster", judge.module("recipe", "sol").RECIPE))]
    expect(hot[0] <= oven.LAMP[0][1] < hot[1], f"三色灯在 220 °C 以上：热风炉 {hot[0]} 秒，小烤箱 {hot[1]} 秒，手册画的是不超过 {oven.LAMP[0][1]} 秒")
    for name, need in (("count4", 80), ("g1", 320)):
        a = first.load(name)
        caught = first.walk(a, name)
        good = [all(lo <= x <= hi for (_, lo, hi), x in zip(step, [dict(zip(a["names"], a["good"]))[n] for n, _, _ in step])) for step in first.limits(a, name)]
        expect(all(good) and sum(c is not None for c in caught) >= need, f"{name} 的步骤表：好板子每一步都过，{len(caught)} 种毛病抓住 {sum(c is not None for c in caught)} 种")
    lim = [x for step in first.limits(first.load("g1"), "g1") for x in step]
    wrong = sum(not lo <= x <= hi for seed in range(20) for x, (_, lo, hi) in zip(five.readings(b, None, five.luck(b, seed)), lim))
    expect(not wrong, "二十块零件各有出入的好板子，步骤表一块也没有冤枉")
    row, up, alone = first.awake(first.load("g1"), "g1")
    out = [n for x, (n, lo, hi) in zip(five.readings(b, awake=True), lim) if not lo <= x <= hi]
    expect(out == ["通电 I"] and not alone, f"USB 桥没有睡的好板子，只有第 {row} 行不对，{1000 * up:.0f} mA；真的毛病，只错这一行的有 {alone} 种")
    got = [ng.compare(name, n) for name, n in (("count4", 0), ("count4", 2), ("g1", 0), ("g1", 2), ("g1", 7))]
    if got[0] is None:
        print(ng.MISSING)
    else:
        expect(max(r[4] for r in got) < 2, f"和 ngspice 比了 {len(got)} 块板，每个节点最多差 {max(r[4] for r in got):.2f} mV")
        for way in ("oven", "plate"):
            text = subprocess.run([sys.executable, "-B", "oven_ng.py", "--way", way], cwd=HERE, stdout=subprocess.PIPE, universal_newlines=True).stdout
            off = float(text.split("最多差 ")[1].split()[0])
            expect(off < 0.5, f"{way}：整块板和 ngspice 最多差 {off} °C")
    # touch.py 用的是 pcb/si 的模型，那边也有 show.py，所以另起一个进程
    seen = json.loads(subprocess.run([sys.executable, "-B", "touch.py", "--json"], cwd=HERE, stdout=subprocess.PIPE, universal_newlines=True).stdout)
    rows = seen["rows"]
    fast, slow = ([r[2][k] for r in rows if r[1] in (0, 5, 10)] for k in (0, 1))
    expect(fast[1] <= 1.5 < slow[1] and slow[0] <= 1.5 < fast[2],
           f"J7 上多 5 pF：FPGA 的沿 {fast[1]:.2f} ns 还行，自己的芯片 {slow[0]:.2f} 变成 {slow[1]:.2f} ns，太慢；多 10 pF，FPGA 也太慢，{fast[2]:.2f} ns")
    expect(all(a <= 1.5 < b for a, b in seen["edges"]), f"最多能夹 {seen['most'][0]:.1f} 和 {seen['most'][1]:.1f} pF：沿 {seen['edges'][0][0]:.3f} 和 {seen['edges'][1][0]:.3f} ns，再多 0.1 pF 就过了 1.5 ns")
    exe = selftest.build()
    if exe is None:
        print("SKIP  没有找到 Verilator，不跑自检程序")
        return
    good = selftest.play(exe, b, {}, "good")
    want = {0: "9 of 9 ok", 1: "no program in flash", 3: "BAD：PSRAM", 5: "BAD：EXT", 9: "9 of 9 ok", 11: "一个字也没有", 12: "9 of 9 ok"}
    said = {n: selftest.verdict(selftest.play(exe, b, selftest.CASES[n][0], f"check{n}"), good) for n in want}
    expect(all(w in said[n][0] for n, w in want.items()) and said[9][1], f"自检程序在 {len(want)} 块板上说的都和书上一样")
    sign = who.signs(selftest.wires(b, {}))
    noticed = {n: who.notice(sign, who.signs(selftest.wires(b, selftest.CASES[n][0]))) is not None for n in want}
    expect(all(noticed[n] == (said[n] != said[0]) for n in want), f"谁会发现毛病：照接线推的，和这 {len(want)} 块板上真的跑出来的一样")


def main():
    if given("bug"):
        plant(given("bug"))
        sums()
        sys.exit(1 if bad else 0)
    sums()
    for name in WRONG:
        p = subprocess.run([sys.executable, "-B", "check.py", "--bug", name], cwd=HERE, stdout=subprocess.PIPE, universal_newlines=True)
        hit = next((t[6:] for t in p.stdout.splitlines() if t.startswith("FAIL")), "")
        expect(p.returncode == 1 and hit, f"换上 bugs/{name}.py，被抓住了：{hit}")
    whole()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
