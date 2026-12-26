"""电的账：谁要多少，从哪里来，稳压器有多热。数据在 data/loads.csv 和 data/regulators.csv。

    python3 budget.py                       用电清单、供电的树、两只稳压器的温度
    python3 budget.py --TA 40 --VIN 5.5     周围 40 °C，USB 送来 5.50 V
    python3 budget.py --U5 TLV75533PDBV     3.3 V 那一只换成别的
    python3 budget.py --carry 1             标着 500 mA 的稳压器，实际能送多少
"""
from show import answer, given, option, rows, table

LOADS = rows("loads.csv")
REGS = {r["name"]: r for r in rows("regulators.csv")}
for reg in REGS.values():                   # "300:0.2 600:0.4" 变成 [(300, 0.2), (600, 0.4)]
    reg["drop"] = [tuple(float(x) for x in p.split(":")) for p in reg["drop"].split()]
ALWAYS = "USB 桥"                           # 接在开关前面的：一插上就有电
LEAST = 4.40                                # 插座上只剩这么多，设备也得能被电脑认出来（USB 2.0 §7.2.1.4）


def total(rail, key):
    """一路电源上的电流，毫安。key 是 typ 或者 max。"""
    return sum(r[key] for r in LOADS if r["rail"] == rail)


def heat(reg, vin, ma, ta):
    """线性稳压器把多出来的电压变成热。返回 (瓦, 结温 °C)。"""
    watt = (vin - reg["volt"]) * ma / 1000
    return watt, ta + reg["theta"] * watt


def line(points, x):
    """几个点连成的折线，在 x 那里多高；两头以外，用头上那一点的。"""
    for (a, u), (b, v) in zip(points, points[1:]):
        if a <= x <= b:
            return u + (v - u) * (x - a) / (b - a)
    return points[0][1] if x < points[0][0] else points[-1][1]


def drop(reg, ma):
    """送 ma 毫安，输入要比输出高出几伏，手册才肯保证。比手册写的电流还小，就用它写的最小那一点：会低一些，低多少它没有说。"""
    return line(reg["drop"], ma)


def carry(reg, vin, ta):
    """最多能送多少毫安：不过最高结温，不过额定电流，压差也够。"""
    head = vin - reg["volt"]
    if head <= 0 or head < reg["drop"][0][1]:
        return 0.0                          # 手册一毫安也不保证
    return min(1000 * reg["imax"], line([(v, ma) for ma, v in reg["drop"]], head), 1000 * (reg["tj"] - ta) / reg["theta"] / head)


def tree(vin, ta, u5, u6):
    """USB 送来的电流，每只稳压器的热。线性稳压器进来多少电流，出去还是多少。"""
    out = {}
    for key in ("typ", "max"):
        a33, a12, a5 = (total(r, key) for r in ("3.3 V", "1.2 V", "5 V"))
        out[key] = {"3.3 V": a33, "1.2 V": a12, "5 V": a5, "USB": a33 + a12 + a5,
                    "U5": heat(REGS[u5], vin, a33, ta), "U6": heat(REGS[u6], vin, a12, ta)}
    return out


def cover(vin):
    """封面和实际。"""
    need, regs = total("3.3 V", "max"), [r for r in REGS.values() if r["volt"] == 3.3]
    if answer({"need": need, "rows": [[r["name"], r["package"], 1000 * r["imax"], carry(r, vin, 25), carry(r, vin, 40)] for r in regs]}):
        return
    print(f"从 {vin:g} V 变成 3.3 V，结温到 125 °C 为止，25 °C、40 °C 的屋子里能送多少毫安？板子最多要 {need:.0f}。")
    print(f"最后两列：送 {need:.0f} mA 时，输入要比输出高出几伏；USB 只剩 {LEAST:.2f} V，高出 {LEAST - 3.3:.2f} V，手册还保证吗。")
    got = []
    for r in regs:
        want, first = drop(r, need), r["drop"][0][0]
        got.append([r["name"], r["package"], f"{1000 * r['imax']:.0f}", f"{r['theta']:g}", f"{carry(r, vin, 25):.0f}", f"{carry(r, vin, 40):.0f}",
                    "够" if carry(r, vin, 40) >= need else "不够", f"{want:.2f}{'*' if need < first else ' '}", "保证" if LEAST - r["volt"] >= want else "不保证"])
    table(["", "封装", "封面 mA", "热阻", "25 °C", "40 °C", f"够 {need:.0f} 吗", "要高出 V", f"{LEAST:.2f} V 时"], got)
    for r in regs:
        if need < r["drop"][0][0]:
            print(f"  * 手册只写了送 {r['drop'][0][0]:.0f} mA 的时候。电流小一些会低一些，低多少没有写")


def main():
    vin, ta = option("VIN", 5.0), option("TA", 25.0)
    u5, u6 = given("U5", "TLV75533PDRV"), "TLV75712PDBV"
    if u5 not in REGS:
        raise SystemExit(f"没有 {u5}；data/regulators.csv 里有 {' '.join(REGS)}")
    if given("carry"):
        return cover(vin)
    t = tree(vin, ta, u5, u6)
    if answer({"loads": LOADS, "tree": t, "vin": vin, "ta": ta}):
        return
    table(["", "平时 mA", "最多 mA"], [[f"{r['rail']:<5}  {r['name']}{' *' * ('假设' in r['source'])}", f"{r['typ']:g}", f"{r['max']:g}"] for r in LOADS])
    print("  * 有一个数是假设的。每个数的出处在 data/loads.csv")
    a, b = t["typ"], t["max"]
    print(f"\n  USB 送来 {vin:g} V：平时 {a['USB']:.0f} mA，全部同时最大 {b['USB']:.0f} mA（USB 2.0 的插座最多给 500）")
    print(f"  ├─ 键盘                          {a['5 V']:4.0f} {b['5 V']:5.0f}")
    for ref, name, rail in (("U5", u5, "3.3 V"), ("U6", u6, "1.2 V")):
        r = REGS[name]
        print(f"  ├─ {ref} {name} -> {rail}      {a[rail]:4.0f} {b[rail]:5.0f}   热 {a[ref][0]:.2f} / {b[ref][0]:.2f} W，"
              f"{ta:g} °C 的屋子里结温 {a[ref][1]:.0f} / {b[ref][1]:.0f} °C{'，超过 125' if b[ref][1] > r['tj'] else ''}")
    first = next(r for r in LOADS if r["name"].startswith(ALWAYS))
    print(f"  │    其中 USB 桥一直有电 {first['typ']:g} / {first['max']:g} mA，其余 {a['3.3 V'] - first['typ']:.0f} / "
          f"{b['3.3 V'] - first['max']:.0f} mA 经过开关 U8")
    use = 3.3 * a["3.3 V"] + 1.2 * a["1.2 V"] + vin * a["5 V"]
    print(f"  平时 {vin * a['USB'] / 1000:.2f} W 里，{use / 1000:.2f} W 到了芯片手上，其余在稳压器里变成了热")


if __name__ == "__main__":
    main()
