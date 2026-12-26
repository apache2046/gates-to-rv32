"""插上 USB 以后的头几毫秒：1.2 V 和 3.3 V 怎样升起来，芯片手册画的线有没有越过。

    python3 startup.py                  G1 的接法：3.3 V 经过开关 U8，1.2 V 到了才接通，CT 脚上 1 nF
    python3 startup.py --CT 0           CT 脚空着；--CT 10000 是 10 nF（单位 pF）
    python3 startup.py --SWITCH 0       不要开关，3.3 V 的稳压器直接接到芯片上
电容有多大是从 G1 的网表里数出来的。每 0.2 µs 算一步：电容上的电压变化 = 流进来的电流 × 时间 ÷ 电容。
"""
from net import load
from rules import on_5v
from show import answer, given, option, table

DT = 0.2e-6
RON = 0.09                                          # U8 接通以后的电阻，TPS22917 第 6 页
LOW, HIGH = 0.6, 10.0                               # FPGA 要的斜率，V/ms（手册 30 页）
# 稳压器：额定电压，输出是 0 时最多送多少安，快到额定电压时最多多少安（TLV755P 第 5 页，TLV757P 第 5 页）
U5, U6 = (3.3, 0.355, 0.720), (1.2, 0.755, 1.55)


def ldo(v, t):
    """使能以后 t 秒，稳压器想要的输出：先等 0.2 ms，再用 0.3 ms 升到 94 %，剩下的慢慢来。
    两种电压的曲线都是这样（TLV755P 第 8 页图 11，TLV757P 第 20 页图 32），所以电压越高，升得越快。"""
    x = (t - 0.2e-3) / 0.3e-3
    return 0.0 if x <= 0 else v * 0.94 * x if x < 1 else v * (1 - 0.06 * 2.718 ** (-(x - 1) * 3))


def push(want, have, spec, c, load):
    """稳压器这一步送出多少电流：想追上目标，可是有上限；它只会送，不会往回收。"""
    v, short, full = spec
    return max(0.0, min((want - have) * c / DT + load, short + (full - short) * have / v))


def farads():
    """网表里每一路电源对地的电容，磁珠后面的也算进来。"""
    b = load()
    size = lambda net: sum(c.size for c in b.between("C", net, "GND"))                     # noqa: E731
    return {"1.2": size("+1V2"), "in": size("+3V3_IN") + size("VPLL") + size("VPHY"), "3.3": size("+3V3")}


def simulate(ct=1000.0, switch=True, ms=6.0):
    """返回每 10 µs 一行：(毫秒, 1.2 V, 开关前的 3.3 V, 芯片的 3.3 V, 从 USB 来的安)。"""
    c = farads()
    slew = (1900 / ct if ct else 44.0) * 1e3        # V/s，TPS22917 第 7 页：1900 ÷ CT（pF），单位 V/ms
    wait = (2.0e-6 * ct) if ct else 52e-6           # 接通命令到开始动：第 7 页的 tON（到 90 %）减去升的时间
    v12 = vin = v33 = gate = 0.0
    on, out = None, []
    for k in range(int(ms * 1e-3 / DT)):
        t = k * DT
        i12 = push(ldo(1.2, t), v12, U6, c["1.2"], 0.015)
        v12 += (i12 - 0.015 * (v12 > 0.5)) * DT / c["1.2"]
        if switch:
            if on is None and v12 >= 1.0:           # ON 脚认 1.0 V 是高：1.2 V 自己就是命令
                on = t
            if on is not None and t > on + wait:
                gate = min(gate + slew * DT, 5.0)
            i33 = max(0.0, min(gate, vin) - v33) / RON
        load5 = 0.100 * vin / 3.3
        i5 = push(ldo(3.3, t), vin, U5, c["in"] + (0 if switch else c["3.3"]), load5 + (i33 if switch else 0.074 * v33 / 3.3))
        if switch:
            vin += (i5 - i33 - load5) * DT / c["in"]
            v33 += (i33 - 0.074 * v33 / 3.3) * DT / c["3.3"]
        else:
            vin += (i5 - load5 - 0.074 * vin / 3.3) * DT / (c["in"] + c["3.3"])
            v33 = vin
        if k % 50 == 0:
            out.append((t * 1e3, v12, vin, v33, i12 + i5))
    return out


def when(rows, col, v):
    """这一列第一次到 v 伏是第几毫秒。"""
    return next((r[0] for r in rows if r[col] >= v), None)


def slope(rows, col, v):
    """从 10 % 到 90 %，平均每毫秒几伏。"""
    a, b = when(rows, col, 0.1 * v), when(rows, col, 0.9 * v)
    return None if b is None else 0.8 * v / max(b - a, 0.01)


def judge(rows):
    """手册的两条要求：先后，快慢。返回 [(合格, 一句话)]。"""
    begin = when(rows, 3, 0.05)
    at = next(r[1] for r in rows if r[0] >= begin) if begin is not None else 0.0
    out = [(at >= 0.5, f"3.3 V 动身的时候，1.2 V 已经到了 {at:.2f} V（要 0.5 V 以上）")]
    for name, col, v in (("1.2 V", 1, 1.2), ("3.3 V", 3, 3.3)):
        s = slope(rows, col, v)
        out.append((s is not None and LOW <= s <= HIGH, f"{name} 每毫秒升 {s:.2f} V（要 0.6 – 10）" if s else f"{name} 还没有升完"))
    return out


def used(r):
    """这一刻负载自己用掉几安；其余的电流都进了电容。"""
    return 0.015 * (r[1] > 0.5) + 0.100 * r[2] / 3.3 + 0.074 * r[3] / 3.3


def rush(rows, ms=1.5):
    """插上的头 1.5 ms，冲进电容多少库仑：(5 V 上直接接着的, 稳压器后面的)。
    USB 2.0 §7.2.4.1 许可的负载是一只 10 µF 的电容并着 44 Ω：50 µC，外加 100 mA 左右。所以稳压器后面的，只算电流过了 100 mA、又不是负载用掉的那一部分。"""
    step = (rows[1][0] - rows[0][0]) * 1e-3
    return on_5v(load()) * 5.0, sum(max(0.0, r[4] - max(0.100, used(r))) for r in rows if r[0] <= ms) * step


VARIANTS = (("G1 的接法：经过开关，CT 是 1 nF", {}, 6.0), ("CT 空着", {"ct": 0}, 2.0), ("不要开关", {"switch": False}, 2.0), ("CT 是 10 nF", {"ct": 10000, "ms": 60.0}, 50.0))


def main():
    if given("all"):                                # 画图用：四种接法一起算
        runs = [(name, simulate(**kw), end) for name, kw, end in VARIANTS]
        answer([{"name": name, "rows": [x for x in r if x[0] <= end][::1 + int(end) // 5], "judge": judge(r), "end": end} for name, r, end in runs])
        return
    ct, switch = option("CT", 1000), bool(option("SWITCH", 1))
    rows = simulate(ct, switch, 60.0 if ct > 3000 else 6.0)
    near, far = rush(rows)
    if answer({"rows": rows[::2], "judge": judge(rows), "farads": farads(), "on5": on_5v(load()), "rush": [near, far]}):
        return
    c = farads()
    print(f"要充的电容：1.2 V 一路 {c['1.2'] * 1e6:.1f} µF，开关前面 {c['in'] * 1e6:.1f} µF，芯片的 3.3 V 一路 {c['3.3'] * 1e6:.1f} µF")
    peak, awake = max(rows, key=lambda r: r[4]), when(rows, 3, 1.53)
    steps = [("0", "插头插上，5 V 到了"), (when(rows, 1, 0.05), "1.2 V 开始升"), (when(rows, 1, 1.0), "1.2 V 过了 1.0 V" + ("：U8 接到命令" if switch else "")),
             (when(rows, 3, 0.05), "芯片的 3.3 V 开始升"), (awake, "FPGA 里面的上电复位最晚在这时放手（3.3 V 到 1.53 V）"),
             (when(rows, 3, 2.7), "flash 有电了，再过 0.02 ms 才能读"), (when(rows, 3, 2.93), "复位芯片开始数 140 – 280 ms")]
    steps.sort(key=lambda s: 0 if s[0] == "0" else 1e9 if s[0] is None else s[0])
    table(["毫秒", "发生了什么"], [[t if t == "0" else "没有到" if t is None else f"{t:.2f}", s] for t, s in steps], left=(1,))
    print(f"  两只稳压器一共送出的电流，最大 {1000 * peak[4]:.0f} mA，在 {peak[0]:.2f} ms")
    for good, text in judge(rows):
        print(("  ok    " if good else "  不对  ") + text)
    print(("  ok    " if near + far <= 50e-6 else "  不对  ") + f"头 1.5 ms 冲进电容 {(near + far) * 1e6:.1f} µC（要 50 以下）：5 V 上的 {near * 1e6:.1f}，稳压器后面的 {far * 1e6:.1f}")


if __name__ == "__main__":
    main()
