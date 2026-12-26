"""make check：每个程序的结论抽查几项，能和别人发表的数对的就对一遍；再确认故意弄坏以后，真的会被看出来。

    python3 check.py                  全部，大约一分钟
    python3 check.py --bug 名字       换上 bugs/ 里弄坏的零件，只查算数的几项；这时应当失败
"""
import importlib.util
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import boot
import budget
import cap
import dac
import first
import rules
import shifter
import small
import spread
import startup
from net import load
from show import HERE, given, rows

bad = 0
# 每条规矩至少有一种弄坏的办法。右边是对网表动的手脚
FAULTS = {
    "power": dict(cut=["U1.30"]), "caps": dict(without=["C14"]), "pll": dict(without=["R4"]), "order": dict(cut=["U8.3"]), "ramp": dict(without=["C6"]),
    "ldo": dict(without=["C5", "C29", "C25"]), "reset_up": dict(without=["R18"]), "reset_low": dict(swap=["U7.1", "U7.2"]), "done_up": dict(without=["R19"]),
    "sck_up": dict(without=["R7"]), "ss_up": dict(without=["R5"]), "flash": dict(swap=["U2.2", "U2.5"]), "hold": dict(without=["R9"]),
    "psram_ce": dict(without=["R6"]), "psram_cap": dict(without=["C20"]), "clock": dict(swap=["U1.35", "U1.36"]), "cc": dict(without=["R2"]),
    "vbus": dict(swap=["C2.1", "C7.1"]), "fuse": dict(edit=["F1=0.5A"]), "quiet": dict(swap=["U9.10", "U9.9"]), "high": dict(swap=["U1.25", "J3.5"]), "lamps": dict(swap=["D2.2", "C13.1"]),
}
# 时钟线上串着 R50，规矩要看得过去，可是不能因此看漏：(说法, 动的手脚, 哪几条应当不满足)
SERIES = (("换成 0 Ω", dict(edit=["R50=0"]), []), ("错焊成 10 kΩ", dict(edit=["R50=10k"]), ["sck_up", "flash"]), ("漏焊了", dict(without=["R50"]), ["sck_up", "flash"]),
          ("另一头的上拉搬到这一头", dict(edit=["R7.2=SCK_U1"]), []), ("另一头的上拉接到了 5 V", dict(edit=["R7.1=+5V"]), ["sck_up", "high"]))

# 正文里“谁抓得住谁”那张表：(弄错的地方, 动的手脚, 检查单看得出来吗, 仿真看得出来吗)。ERC 那一列是 record.py 记下来的
WHO = (("网络名打错", dict(edit=["U1.8=RSTN"]), True, True), ("flash 的数据线接反", dict(swap=["U2.2", "U2.5"]), True, True), ("PSRAM 的数据线接反", dict(swap=["U3.2", "U3.5"]), False, True),
       ("C6 用了 100 nF", dict(edit=["C6=100n"]), True, False), ("R50 用了 10 kΩ", dict(edit=["R50=10k"]), True, False), ("R5 漏了", dict(without=["R5"]), True, False),
       ("三色灯照着 KiCad 库里的符号画", dict(edit=["D1.1=Net-(D1-RK)", "D1.2=Net-(D1-GK)", "D1.3=Net-(D1-BK)"]), False, True),
       ("红色的高低两位接反", dict(swap=["R22.1", "R23.1"]), False, False))


def expect(good, what):
    global bad
    bad += not good
    print(("ok    " if good else "FAIL  ") + what)


def close(a, b, part=0.01):
    return abs(a - b) <= part * abs(b)


def plant(name):
    """把 bugs/名字.py 里的东西换进对应的模块。"""
    spec = importlib.util.spec_from_file_location(name, HERE / "bugs" / f"{name}.py")
    wrong = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrong)
    for home, key in wrong.INTO:
        setattr({"budget": budget, "dac": dac, "startup": startup}[home], key, getattr(wrong, key))
    print(f"（故意弄坏了：bugs/{name}.py）")


def numbers():
    """算数的程序，和手册里的例题、别人的文章对一对。"""
    ti = {"volt": 3.3, "theta": 100.2}
    expect(close(budget.heat(ti, 4.3, 250, 99.95)[1], 125.0, 1e-4), "热：TLV755P 手册第 20 页的例题，4.3 V、250 mA，周围 99.95 °C 时结温正好 125 °C")
    expect(close(budget.heat({"volt": 1.8, "theta": 100.2}, 2.5, 600, 82.916)[1], 125.0, 1e-4), "热：TLV757P 手册第 20 页的例题，600 mA，周围 82.916 °C")
    small_one = budget.carry(budget.REGS["TLV75533PDBV"], 5.0, 40)
    expect(round(small_one) == 216, f"热：SOT-23-5 在 40 °C 的屋子里能送 {small_one:.0f} mA")
    ap, ams, u5 = (budget.REGS[n] for n in ("AP2112K-3.3", "AMS1117-3.3", "TLV75533PDRV"))
    worst = budget.heat(u5, 5.50, budget.total("3.3 V", "max"), 40)[1]
    expect(round(worst) == 113 and worst < u5["tj"], f"热：最坏的一天，USB 送来 5.50 V，屋子里 40 °C，WSON-6 的结温 {worst:.0f} °C，没有过 125")
    expect([round(budget.drop(ap, ma), 3) for ma in (10, 300, 600)] == [0.008, 0.2, 0.4] and round(budget.drop(ap, 150), 2) == 0.10,
           f"压差：AP2112K 手册第 8 页的三行都对得上；送 150 mA 要高出 {budget.drop(ap, 150):.2f} V")
    expect(budget.carry(ams, 4.40, 40) == 0 and round(budget.carry(ap, 3.5, 40)) == 300, "压差：AMS1117 高出 1.10 V 时，手册一毫安也不保证；AP2112K 高出 0.2 V 时保证 300 mA")
    t = budget.tree(5.0, 25, "TLV75533PDRV", "TLV75712PDBV")
    expect(round(t["max"]["USB"]) == 483 and round(t["typ"]["USB"]) == 210, "电的账：平时 210 mA，最多 483 mA")
    guide = 3.3 * 75 / (1 / (1 / 499 + 1 / 1000 + 1 / 2000 + 1 / 4020 + 1 / 8060) + 75)
    mine = dac.level((499, 1000, 2000, 4020, 8060), (1,) * 5, pad=0)[0]
    expect(close(mine, guide, 1e-6) and round(mine, 2) == 0.74, f"数模转换：RP2040 硬件指南第 22 页的五个电阻，全亮 {mine:.2f} V，指南说 0.74")
    white = 3 * sum(dac.level((390, 820), (1, 1))[1]) * 1000
    screen = next(r["max"] for r in rows("loads.csv") if "屏幕" in r["name"])
    expect(round(white, 1) == screen, f"数模转换：三种颜色全亮 {white:.1f} mA，电的账里写的也是 {screen}")
    expect(dac.best()[0][1:] == (390, 820), "数模转换：E24 系列里最好的一对就是 390 和 820")
    expect(round(1900 / (150e-3 / 47e-6 / 1000)) in (594, 595), "开关：TPS22917 手册第 18 页的例题，47 µF 不超过 150 mA，CT 要 594 pF")
    ways = cap.ways(0)["加两只 100 nF"]
    hand = 1000 * cap.STEP / cap.EDGE / sum(1 / ind for _, _, ind in ways)
    dip = 1000 * (cap.V - min(v for _, v in cap.simulate(ways, 1.5e-9)))
    expect(close(dip, hand, 0.05), f"去耦：头 1 ns 跌 {dip:.0f} mV；手算，电感 × 电流的变化率，{hand:.0f} mV")
    deep = 1000 * (cap.V - min(v for _, v in cap.simulate(cap.ways(40)["再加一只 4.7 µF"], 1e-6)))
    expect(dip < 60 < deep, f"去耦：同样的电容放到 40 mm 以外，跌 {deep:.0f} mV，超过允许的 60")
    c, r = startup.farads(), startup.simulate()
    top = max(x[4] for x in r)
    expect(top < 1.55 + 0.72, f"开机：两只稳压器一共最多送 {top:.2f} A，没有越过它们的限流")
    wild = startup.simulate(ct=0)
    given_out = sum((x[4] - startup.used(x)) * 1e-5 for x in wild)
    stored = c["1.2"] * wild[-1][1] + c["in"] * wild[-1][2] + c["3.3"] * wild[-1][3]
    expect(close(given_out, stored, 0.05), f"开机：送出去的电荷减去用掉的，{given_out * 1e6:.0f} µC；存在电容上的 {stored * 1e6:.0f} µC")
    expect(max(x[4] for x in wild) < 0.75, f"开机：CT 空着的时候，稳压器自己的限流拦着，最多 {max(x[4] for x in wild):.2f} A")


def stories():
    """正文里讲到的结论。"""
    board = load()
    wrong = [t[1] for t in rules.run(board) if t[3]]
    expect(not wrong, f"检查单：G1 的 {len(board.parts)} 个器件全部满足" + "".join(f"；没有满足：{t}" for t in wrong))
    expect(set(FAULTS) == {r[0] for r in rules.RULES}, f"检查单：{len(rules.RULES)} 条规矩，每条都准备了一处错误")
    lazy = [name for name, change in FAULTS.items() if not next(t[3] for t in rules.run(board.changed(**change)) if t[0] == name)]
    expect(not lazy, "检查单：每一处错误都被对应的那条规矩发现了" + "".join(f"；没有发现：{t}" for t in lazy))
    slow = startup.simulate()
    typ, spill = sum(r["typ"] for r in rows("loads.csv")), sum(startup.rush(slow))
    expect(close(sum(startup.rush(slow, 0.8)), spill) and close(sum(startup.rush(slow, 2.3)), spill), "开机：头一下冲进电容的电荷，算到 0.8 ms 还是 2.3 ms 都一样多：充完了，开关还没有接通")
    high = [n for n in ("6", "5", "2", "3", "7") if rules.pull_up(board, f"U3.{n}")]
    expect(len(rules.UNMET) == 3 and typ > 100 and not board.net("U4.60") and spill > 50e-6 and high == ["6", "3", "7"],
           f"检查单：明知没有做到的三条还是那样：一插上就要 {typ:.0f} mA，PWREN# 空着；头 1.5 ms 冲进电容 {spill * 1e6:.0f} µC；PSRAM 的 {'、'.join(high)} 号脚上电时被拉高")
    for text, change, want in SERIES:
        got = [t[0] for t in rules.run(board.changed(**change)) if t[3]]
        expect(got == want, f"检查单：时钟线上的 R50 {text}，{'没有意见' if not want else '发现了：' + ' '.join(want)}" + ("" if got == want else f"；说的却是 {got}"))
    refs = [r for _, group in rules.steps() for r in group]
    rest = {r for r in board.parts if not r.startswith(("TP", "H"))} ^ set(refs)
    expect(not rest and len(refs) == len(set(refs)), "检查单：data/steps.txt 里的器件不多不少" + (f"，对不上：{' '.join(sorted(rest))}" if rest else ""))
    grow = [len(s["bad"]) for s in rules.grow(board)]
    expect(grow[0] == 10 and grow[5:] == [0] * (len(grow) - 5), f"检查单：一步一步搭，还缺的条数是 {' '.join(map(str, grow))}")
    for text, opts, want in (("CT = 1 nF", {}, [True] * 3), ("CT 空着", {"ct": 0}, [True, True, False]), ("CT = 10 nF", {"ct": 10000, "ms": 60}, [True, True, False]),
                             ("不要开关", {"switch": False}, [False, True, True])):
        got = [g for g, _ in startup.judge(startup.simulate(**opts))]
        expect(got == want, f"开机：{text}，次序、1.2 V 的快慢、3.3 V 的快慢：{' '.join('对' if g else '不对' for g in got)}")
    if shifter.run(["V1 a 0 1", "R1 a 0 1"], "op", ["v(a)"]) is None:
        print(shifter.MISSING)
    else:
        worst = max(abs(a / b - 1) for _, a, b in shifter.part())
        expect(worst < 0.05, f"电平转换：晶体管的模型和手册的曲线最多差 {100 * worst:.0f} %")
        for direct, low, high in ((False, 3.2, 3.6), (True, 3.7, 4.2)):
            r = shifter.run(shifter.board(direct=direct), "tran 50n 140u", ["v(kbd)", "v(pin)", "i(V33)"])
            pin, both = shifter.at(r, 15e-6, 2), max(shifter.at(r, 45e-6, 2), shifter.at(r, 105e-6, 1))
            expect(low < pin < high and both < 0.4, f"电平转换：{'一根线直接接' if direct else '经过晶体管'}，芯片引脚上 {pin:.2f} V，两个方向拉低以后最多 {both:.2f} V")


def package_heat():
    """格子取得粗，几秒钟；正文里的数用细一些的格子。"""
    for kind, says in spread.PUBLISHED.items():
        m = spread.build(kind, 0.56, fine=0.5)
        off = [v for box in m.boxes for a in range(3) for v in box[a] if min(abs(v - g) for g in m.axes[a]) > 1e-4]
        r = m.solve()
        theta, out = r.hot("结") / 0.56, (r.lost["上面"] + r.lost["下面"]) * 2 / 0.56
        expect(not off, f"散热：{kind} 的每一条边都在格线上" + (f"，漏了 {off[:4]}" if off else ""))
        expect(close(out, 1, 1e-3) and 0.7 < theta / says < 1.1, f"散热：{kind} 进去 0.56 W，散走 {0.56 * out:.2f} W；算出来 {theta:.0f} K/W，手册 {says:.0f}")


def simulations():
    first.build()
    got = [(s, first.run(s, 0)[-1][:4], first.run(s, 1)[-1][:4]) for s in (0.6, 1.4, 1.6, 10.0)]
    expect([g[1] for g in got] == ["FAIL", "FAIL", "PASS", "PASS"] and {g[2] for g in got} == {"PASS"},
           "复位：只有上拉的时候，每毫秒 1.4 V 就起不来，1.6 V 才行（手算的分界是 1.55）；有复位芯片，都起得来")
    net = HERE / "reset" / "out" / "reset.net"
    expect(small.simulate(net)[0] and not small.simulate(net, swap=[("D1.1", "D1.2")])[0] and not small.simulate(net, without=["R1"])[0],
           "复位小板：仿真通过；灯焊反了、上拉漏焊了，都发现了")
    cases = (("整块板", {}, 0, "PASS"), ("flash 的两根数据线接反", dict(swap=["U2.2", "U2.5"]), 1, "不认识的命令 ff"),
             ("PSRAM 的两根数据线接反", dict(swap=["U3.2", "U3.5"]), 1, "命令里有不定的位"), ("没有复位芯片", dict(without=["U7"]), 1, "没有人给它复位"))
    with ThreadPoolExecutor(3) as pool:
        for (name, change, want, word), (rc, text) in zip(cases, pool.map(lambda k: boot.simulate(load().changed(**cases[k][1]), quick=True, folder=f"check{k}"), range(len(cases)))):
            expect((rc != 0) == bool(want) and word in text, f"通电：{name}，{'灯都对' if not want else '发现了：' + word}")
        for (name, change, by_rules, by_sim), (rc, _) in zip(WHO, pool.map(lambda k: boot.simulate(load().changed(**WHO[k][1]), quick=True, folder=f"who{k}"), range(len(WHO)))):
            seen = any(t[3] for t in rules.run(load().changed(**change)))
            expect((seen, rc != 0) == (by_rules, by_sim), f"谁抓得住：{name}，检查单{'看出来了' if seen else '没有看出来'}，仿真{'看出来了' if rc else '没有看出来'}")


def main():
    if given("bug"):
        plant(given("bug"))
        numbers()
        sys.exit(1 if bad else 0)
    numbers()
    stories()
    package_heat()
    simulations()
    for bug in sorted((HERE / "bugs").glob("*.py")):
        r = subprocess.run([sys.executable, "-B", "check.py", "--bug", bug.stem], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        hit = next((t[6:] for t in r.stdout.splitlines() if t.startswith("FAIL")), "")
        expect(r.returncode == 1 and hit, f"bugs/{bug.name} 被抓住了（{hit}）" if hit else f"bugs/{bug.name} 没有被发现：\n{r.stdout}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
