"""五块板一起量：同一批焊出来的，坏的那块和兄弟们不一样。

    python3 five.py                  五块 G1，照第一次通电的步骤表各量一遍，排在一起；其中两块有毛病
    python3 five.py --count 1        只看步骤表的范围，和跟兄弟比，各抓得住多少种毛病
    python3 five.py --answer 1       是哪两块，什么毛病
同一批零件也有出入：电阻差 1% 以内，稳压器差 1% 以内，芯片吃的电差 15% 以内，每块板随机抽。
"""
import random

import board
import first
from bench import Bench
from show import answer, option, table

# 毛病的写法和 faults.py 一样
SICK = {2: {"short": [["U3.3", "U3.4"]]}, 5: {"open": ["R18.1"]}}


def luck(b, seed):
    """这一块板抽到的零件。"""
    r = random.Random(seed)
    out = {}
    for ref, p in sorted(b.parts.items()):
        spread = 0.01 if p.kind == "R" or p.value.startswith("TLV") else 0.15 if p.kind in ("U", "Y") else 0.0
        out[ref] = 1 + r.uniform(-spread, spread)
    return out


def readings(b, fault=None, chance=None, awake=None):
    """照步骤表量一遍，次序和 first.G1 一样。"""
    t, out = Bench(b, fault, luck=chance, awake=awake), {}
    for net in ("+5V", "+3V3_IN", "+3V3", "+1V2"):
        r = t.ohm(net)
        out[f"断电 R {net}"] = 1e9 if r is None else r
    t.on()
    out["通电 I"] = t.amps()
    for pin in ("TP4.1", "TP2.1", "TP3.1", "J7.4", "J7.2"):
        out[f"通电 V {pin}"] = t.volt(pin)
    out["通电 灯 D2"], out["通电 灯 D3"] = float(t.lit("D2")), float(t.lit("D3"))
    out["时钟 低"], out["时钟 高"] = t.swing("U1.35")
    t.press("SW6")
    out["按住 SW6 V RST_N"] = t.volt("RST_N")
    u = Bench(b, fault, usb=True, flash=True, luck=chance).on()
    out["USB I"], out["USB 认出"], out["flash 编号"] = u.amps(), float(u.seen()), float(u.flash_id())
    out["烧写后 灯 D3"] = float(u.lit("D3"))
    return [out[n] for step in first.G1 for n in first.names(step)]


def family(b, count=20):
    """量二十块好的板子，每个读数的最小、最大，两头再放宽一点。"""
    rows = [readings(b, None, luck(b, 100 + k)) for k in range(count)]
    out = []
    for x in zip(*rows):
        lo, hi = min(x), max(x)
        slack = 0.25 * (hi - lo) + 0.003 + 0.002 * abs(hi) if hi < 1e6 else 0.0
        out.append((lo - slack, hi + slack))
    return out


def main():
    b, names = board.load("g1"), [n for step in first.G1 for n in first.names(step)]
    if option("answer", 0):
        print("  " + "；".join(f"{n} 号板：{next(f['say'] for f in first.load('g1')['faults'] if all(f.get(k) == v for k, v in bad.items()))}" for n, bad in SICK.items()))
        return
    a = first.load("g1")
    lim = [x for step in first.limits(a, "g1") for x in step]
    if option("count", 0):
        col, kin = {n: k for k, n in enumerate(a["names"])}, family(b)
        table_only = both = 0
        for row in a["rows"]:
            x = [row[col[n]] for n in names]
            wide = any(not lo <= v <= hi for v, (_, lo, hi) in zip(x, lim))
            table_only += wide
            both += wide or any(not lo <= v <= hi for v, (lo, hi) in zip(x, kin))
        if not answer({"all": len(a["rows"]), "table": table_only, "kin": both}):
            print(f"  {len(a['rows'])} 种毛病：照步骤表的范围，抓住 {table_only} 种；再和二十块好板子的读数比，抓住 {both} 种")
        return
    boards = {n: readings(b, SICK.get(n), luck(b, n)) for n in range(1, 6)}
    rows = [(k + 1, where, *(first.say(names[k], boards[m][k]) for m in boards), right) for k, (_, where, _, right) in enumerate(first.sheet(a, "g1"))]
    if not answer({"rows": rows, "sick": list(SICK)}):
        table(("", "看哪里", *(f"{m} 号" for m in boards), "表上的范围"), rows, left=(1, 7))


if __name__ == "__main__":
    main()
