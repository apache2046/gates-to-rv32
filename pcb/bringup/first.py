"""第一次通电：一步一步量什么，应当看到什么，不是这样多半是谁。

    python3 first.py --board g1            印出步骤表。每个数都从网表算出来，板子改了，表跟着改
    python3 first.py --board g1 --all 1    再把全部毛病走一遍：每一步抓住多少种，剩下多少种一步也没有抓住
    python3 first.py --board g1 --form 5   五块板用的空白记录，打印出来带到桌边
"""
import atlas
import board
from bench import Bench, supposed
from show import amps, answer, given, ohms, option, order, table, volts

METER = (0.005, 0.002)                            # 手持万用表 6 V 挡：读数的 0.5 %，再加 2 毫伏（data/SOURCE.txt）
MADE = 0.015                                      # 两只稳压器出厂的误差，全温度 1.5 %（SBVS320A、ZHCSH76A 第 5 页）


def rail(v):
    """这一路电压读到多少算对：稳压器的误差加上表的误差。"""
    d = v * (MADE + METER[0]) + METER[1]
    return v - d, v + d


# 怎样算对：给好的板子的读数，返回下限和上限
def least(x):
    return x / 10, 9e9


def about(x):
    return x / 2, x * 2


def low(_):
    return -0.1, 0.4


def lamp(x):
    return x - 0.5, x + 0.5


def high(_):
    return 3.0, 3.6


def small(_):
    return -1.0, 1e-3


def lights(when):
    return " ".join(f"{when}/灯/{d}" for d in atlas.LEDS["count4"])


# 每一步：（做什么，看哪里，读数的名字，怎样算对）。读数的名字就是 atlas.py 里的，空格写成了 /；一眼看四只灯的，四个名字写在一起
G1 = [("断电", "TP1 对 TP5", "断电/R/+5V", least), ("", "TP2 对 TP5", "断电/R/+3V3_IN", least),
      ("", "TP3 对 TP5", "断电/R/+3V3", least), ("", "TP4 对 TP5", "断电/R/+1V2", least),
      ("电源夹在 TP1、TP5，5.00 V，限流 200 mA", "电流，USB 桥睡着时", "通电/I", about),
      ("", "TP4，1.2 V", "通电/V/TP4.1", rail), ("", "TP2，给 USB 桥的 3.3 V", "通电/V/TP2.1", rail),
      ("", "TP3，过了开关的 3.3 V", "通电/V/TP3.1", rail), ("", "电源灯 D2", "通电/灯/D2", lamp),
      ("", "复位，J7 的 4 号针", "通电/V/J7.4", high), ("按住 SW6", "J7 的 4 号针", "按住/SW6/V/RST_N", low),
      ("松开。时钟要用示波器", "R17 芯片一侧，低的时候", "时钟/低", low), ("", "同一处，高的时候", "时钟/高", high),
      ("flash 还是空的", "DONE，J7 的 2 号针", "通电/V/J7.2", low), ("", "DONE 灯 D3", "通电/灯/D3", lamp),
      ("拿掉电源，插上电脑", "USB 的电流", "USB/I", about), ("", "电脑看见两个串口", "USB/认出", lamp),
      ("问 flash 是谁", "应当答 ef 40 18", "flash/编号", lamp), ("烧写，松开复位", "DONE 灯 D3", "烧写后/灯/D3", lamp)]
COUNT4 = [("断电", "J1 的 1 对 2", "断电/R/+3V3", least), ("电源夹在 J1，3.30 V，限流 50 mA", "电源上的电流", "清零/I", small),
          ("", "C2 两头", "通电/V/C2.1", rail), ("按住 SW2，按一下 SW1", "D4 D3 D2 D1", lights("清零"), lamp),
          ("松开 SW2，按 SW1 五下", "D4 D3 D2 D1", lights("数到/5"), lamp), ("", "电源上的电流", "数到/5/I", about),
          ("再按五下", "D4 D3 D2 D1", lights("数到/10"), lamp), ("", "电源上的电流", "数到/10/I", about)]
STEPS = {"g1": G1, "count4": COUNT4}


def names(step):
    return [n.replace("/", " ") for n in step[2].split()]


def say(name, x):
    if " R " in name:
        return ohms(None if x > 5e6 else x)
    if name.endswith(" I"):
        return amps(x)
    if " 灯 " in name:
        return ("不亮", "很暗", "亮")[round(x)]
    if name in ("USB 认出", "flash 编号"):
        return "是" if x else "否"
    return volts(x)


def span(name, lo, hi, good):
    """应当看到什么，写成人话。"""
    if " R " in name:
        return "10 MΩ 以上" if lo > 1e7 else f"≥ {ohms(lo)}"
    if name.endswith(" I"):
        return f"{1000 * lo:.0f} – {1000 * hi:.0f} mA" if lo > 0 else f"不到 {1000 * hi:.0f} mA"
    if " 灯 " in name or name in ("USB 认出", "flash 编号"):
        return say(name, good)
    return f"{lo:.2f} – {hi:.2f} V" if lo > 0 else f"低于 {hi:.1f} V"


def limits(a, name):
    """每一步要看的 [(读数的名字, 下限, 上限)]。"""
    good = dict(zip(a["names"], a["good"]))
    return [[(n, *step[3](supposed(a["net"][n.split()[-1]]) if step[3] is rail else good[n])) for n in names(step)] for step in STEPS[name]]


def wrong(a, name):
    """每一种毛病，哪几步会读到不对的数。"""
    col = {n: k for k, n in enumerate(a["names"])}
    lim = [[(col[n], lo, hi) for n, lo, hi in step] for step in limits(a, name)]
    return [[k for k, step in enumerate(lim) if not all(lo <= row[c] <= hi for c, lo, hi in step)] for row in a["rows"]]


def walk(a, name):
    """每一种毛病，走到第几步第一次读到不对的数；一步也没有的是 None。"""
    return [w[0] if w else None for w in wrong(a, name)]


def awake(a, name):
    """好板子，可是 USB 桥没有照规矩睡下：（第几行会不对，那一行读到多少安，真的毛病有几种也只错这一行）。没有桥的板子是 None。"""
    k = next((k for k, step in enumerate(STEPS[name]) if step[2] == "通电/I"), None)
    return None if k is None else (k + 1, Bench(board.load(name), awake=True).on().amps(), sum(w == [k] for w in wrong(a, name)))


def load(name):
    a, b = atlas.load(name), board.load(name)
    a["net"] = {p: n for n, pins in b.nets.items() for p in pins}
    return a


def suspects(a, who, most=4):
    """这一步抓住的毛病里，谁出现得最多。"""
    n = {}
    for k in who:
        n[a["faults"][k]["part"]] = n.get(a["faults"][k]["part"], 0) + 1
    return sorted(n, key=lambda r: (-n[r], order(r)))[:most]


def sheet(a, name):
    """步骤表的每一行：（做什么，看哪里，好板子的读数，这样算对）"""
    good, out = dict(zip(a["names"], a["good"])), []
    for (act, where, *_), step in zip(STEPS[name], limits(a, name)):
        out.append((act, where, " ".join(say(n, good[n]) for n, _, _ in step), " ".join(span(n, lo, hi, good[n]) for n, lo, hi in step)))
    return out


def main():
    name = given("board", "g1")
    a = load(name)
    rows, caught = sheet(a, name), walk(a, name)
    hits = [[k for k, c in enumerate(caught) if c == s] for s in range(len(rows))]
    missed, up = [k for k, c in enumerate(caught) if c is None], awake(a, name)
    if answer({"steps": [[*r, suspects(a, h), len(h)] for r, h in zip(rows, hits)], "total": len(caught), "missed": len(missed), "awake": up,
               "eye": sum(f["eye"] for f in a["faults"]), "missed_eye": sum(a["faults"][k]["eye"] for k in missed)}):
        return
    note = f"  第 {up[0]} 行算的是 USB 桥睡着的时候。它要是醒着，好板子也读到 {amps(up[1])}，别的行都对：不是毛病，接着往下量\n" if up else ""
    if option("form", 0):
        boards = range(1, int(option("form", 5)) + 1)
        table(("", "怎么做", "看哪里", "这样算对", *(f"{n} 号板" for n in boards)),
              [(k + 1, act, where, right, *("________" for _ in boards)) for k, (act, where, _, right) in enumerate(rows)], left=(1, 2, 3))
        print(note, end="")
        print("  日期、温度、电源和表的型号：____________________   改过什么：____________________")
        return
    if not option("all", 0):
        table(("", "怎么做", "看哪里", "算出来", "这样算对", "不对，先查"),
              [(k + 1, act, where, got, right, " ".join(suspects(a, h))) for k, ((act, where, got, right), h) in enumerate(zip(rows, hits))], left=(1, 2, 5))
        print(note, end="")
        return
    done, out = 0, []
    for k, (r, h) in enumerate(zip(rows, hits)):
        done += len(h)
        out.append((k + 1, r[1], len(h), done))
    table(("", f"{len(caught)} 种毛病，在哪一步第一次露馅", "这一步", "一共"), out, left=(1,))
    print(f"  一步也没有抓住的：{len(missed)} 种，其中 {sum(a['faults'][k]['eye'] for k in missed)} 种用放大镜看得见")


if __name__ == "__main__":
    main()
