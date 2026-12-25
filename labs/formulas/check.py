"""每条公式用另一种办法再算一遍：模拟、穷举、数格子、解微分方程，都不用公式本身。

    python3 check.py            全部
    python3 check.py fifo hit   只看几条
    python3 check.py --break    先把每条公式的结果改掉 15%，看这些核对抓不抓得住
每行前一列是公式给的，后一列是另一种办法得到的；一条公式有几个结果，就依次写几个。对不上就返回 1。
"""
from __future__ import annotations

import math
import random
import struct
import sys
from fractions import Fraction

from formulas import BY_ID, FORMULAS, evaluate

R = random.Random(2026)


def case(x: str, **v) -> list[float]:
    """公式在这组输入下给出的全部结果。没有写的输入用例子里的值。"""
    base = {k: d for k, _, d, _ in BY_ID[x]["inputs"]}
    assert set(v) <= set(base), (x, set(v) - set(base))
    return evaluate(BY_ID[x], base | v)


# 每个函数返回 (公式的结果, 另一种办法的结果, 允许的相对误差, 用了什么办法)。结果按 formulas.py 里 outputs 的次序，可以只查前几个
def setup():
    ps = next(t for t in range(1, 20000) if t + 100 - 250 >= 340 + 8000 + 120)          # 接收沿到了，数据已经稳定了建立时间那么久
    return case("setup", tcq=0.34, tl=8.0, tsu=0.12, tunc=0.25, tsk=0.1), [ps / 1000, 1e6 / ps], 1e-9, "周期从 1 ps 起往上试，直到赶得上"


def fmax():
    path = 10.62
    return case("fmax", t=10, s=10 - path), [path, 1000 / path], 1e-9, "直接用路径的长度"


def hold():
    arrive, need = 210 + 40, 300 - 20
    return case("hold", tcq=0.21, tl=0.04, th=-0.02, tsk=0.3), [(arrive - need) / 1000], 1e-9, "数据到达的时刻减去还要保持到的时刻"


def pipe():
    k, seg, ov, n = 5, 2000, 500, 200
    done, free = [], [0] * k
    for _ in range(n):
        t = free[0]
        for s in range(k):
            t = max(t, free[s]) + seg + ov
            free[s] = t
        done.append(t)
    gap = (done[-1] - done[-101]) / 100
    return case("pipe"), [gap / 1000, 1e6 / gap, (10000 + ov) / gap, done[0] / 1000], 1e-9, "逐级送 200 条数据，量完成的间隔"


def pipecyc():
    k, n, stall, stages, sent, done, cyc = 5, 100, 12, [0] * 5, 0, 0, 0                # 第 40 条之后插入 12 个空泡
    while done < n:
        cyc += 1
        bubble = 40 <= sent < 41 and stall > 0
        stall -= bubble
        new = 1 if sent < n and not bubble else 0
        sent += new
        stages = [new] + stages[:-1]
        done += stages[-1]
    return case("pipecyc"), [cyc, cyc / n], 1e-9, f"{k} 级流水逐周期模拟"


def mtbf():
    """数据沿均匀地落在时钟周期里。离临界点的距离是 δ，就要多等 τ·ln((T_W / 2) / δ)。数一数有多少次等了 S 还没安定。"""
    tau, tw, fc, fd, ov = 56.1, 33.3, 500, 50, 1800               # 周期 2000 ps，S 只有 200 ps：错得够多，才数得准
    period, n, bad = 1e6 / fc, 4_000_000, 0
    for _ in range(n):
        gap = abs(R.random() - 0.5) * period                       # 到临界点的距离，早到晚到都算
        bad += gap < tw / 2 and tau * math.log(tw / 2 / max(gap, 1e-12)) > period - ov
    return case("mtbf", tau=tau, tw=tw, fc=fc, fd=fd, ov=ov)[:1], [1 / (bad / n * fd * 1e6)], 0.08, f"随机撒 400 万个沿，{bad} 次没有安定"


def baud():
    n = min(range(1, 400), key=lambda k: abs(k / 12e6 - 1 / 115200))
    ideal, real = 9.5 / 115200, 9.5 * n / 12e6
    return case("baud"), [n, 12e6 / n / 115200 - 1, (ideal - real) * 115200], 1e-9, "分频数逐个试，再比第 9.5 位的时刻"


def cputime():
    t = sum(1.4 / 50e6 for _ in range(200_000)) * 10
    return case("cputime"), [t, 2 / t], 1e-6, "一条一条地加"


def cpi():
    n, load, branch = 400_000, 0, 0
    for _ in range(n):
        r = R.random()
        load += r < 0.25 and R.random() < 0.4
        branch += 2 * (0.25 <= r < 0.45 and R.random() < 0.3)
    return case("cpi"), [1 + (load + branch) / n, load / n, branch / n], 0.03, "40 万条随机指令，一条一条算"


def amdahl():
    return case("amdahl"), [1000 / (200 + 800 / 10), 1000 / (200 + 800 / 1e12)], 1e-6, "两段分开加；再让那一段快一万亿倍"


def little():
    gap, lat = 32 / 1.6, 100.0
    starts = [i * gap for i in range(3000)]
    seen = [sum(s <= t < s + lat for s in starts) for t in (20000 + 7.3 * k for k in range(400))]
    return case("little"), [sum(seen) / len(seen), max(seen)], 0.01, "逐笔模拟，数路上同时有几笔"


def loop():
    def run(bits: int) -> float:
        top, c, ok, tot = 2 ** bits - 1, 0, 0, 0
        for _ in range(2000):
            for i in range(10):
                taken = i < 9
                ok += (c > top // 2) == taken
                tot += 1
                c = min(top, c + 1) if taken else max(0, c - 1)
        return ok / tot
    return case("loop"), [run(2), run(1)], 0.001, "两种计数器各模拟两万次分支"


def geomean():
    old, new, ref = [10.0, 8.0, 9.0], [10 / 1.1, 8 / 2.0, 9 / 0.9], [3.0, 7.0, 5.0]

    def g(v):
        return math.exp(sum(math.log(r / x) for r, x in zip(ref, v)) / 3)
    return case("geomean")[:1], [g(new) / g(old)], 1e-9, "换第三台机器当基准，再求比值"


def addr():
    line, ways, size = 32, 4, 16384
    sets = len({(a // line) % (size // (line * ways)) for a in range(size)})
    off = len({a % line for a in range(size)})
    return case("addr"), [math.log2(off), math.log2(sets), 32 - math.log2(off * sets)], 1e-9, "走遍 16384 个地址，数组号和行内的位置"


def cachebits():
    data = sum(8 * 32 for _set in range(128) for _way in range(4))
    extra = sum(20 + 1 + 1 for _set in range(128) for _way in range(4))
    return case("cachebits"), [(data + extra) / 1024, extra / data], 1e-9, "一行一行地数"


def amat():
    n, t, plain = 400_000, 0, 0
    for _ in range(n):
        t += 1
        plain += 1
        if R.random() < 0.04:
            t += 10
            plain += 100
            if R.random() < 0.5:
                t += 100
    return case("amat"), [t / n, plain / n], 0.03, "40 万次随机访问"


def mpki():
    n = 1_000_000
    return case("mpki"), [40 * sum(R.random() < 0.0211 for _ in range(n)) / n], 0.03, "一百万条随机指令"


def dram():
    n = 166_005
    beats = sum(1 for c in range(n) if c % 15 < 8)
    return case("dram"), [16 / 8 * 166, beats * 2 / 1e6 / (n / 166e6), beats / n], 0.001, "逐拍数 1 ms 里传了几拍"


def fifo():
    worst = 0
    for phase in range(40):
        w = [(i * 10.0, 1) for i in range(120)]
        r = [(phase * 0.5 + i * 20.0, -1) for i in range(400)]
        level = 0
        for _, d in sorted(w + r):
            level = max(0, level + d) if d < 0 else level + 1
            worst = max(worst, level)
    return case("fifo"), [worst], 0.02, "两个时钟、40 种相位，记下最大的积压"


def width():
    return case("width", n=16) + case("width", n=500_000), [(15).bit_length(), (16).bit_length(), (499_999).bit_length(), (500_000).bit_length()], 1e-9, "N 取 16 和 500000，数二进制的位数"


def fixed():
    codes = [Fraction(i, 32768) for i in range(-32768, 32768)]                         # Q1.15 能写出的每一个数
    return case("fixed", i=-24576), [float(codes[-24576 + 32768]), float(codes[1] - codes[0]), float(codes[-1])], 1e-9, "把 65536 个数全部列出来"


def float_():
    bits = (131 << 23) | 4718592
    return case("float"), [struct.unpack(">f", bits.to_bytes(4, "big"))[0]], 1e-9, f"把 0x{bits:08X} 交给机器解释"


def ecc():
    r = 1
    while sum(1 for c in range(1, 2 ** r) if c & (c - 1)) < 64:                        # r 位能编出几个号码，去掉校验位自己占的（只有一个 1 的）
        r += 1
    return case("ecc"), [r, r + 1, (r + 1) / 64], 1e-9, "给 64 个数据位各编一个不同的号码"


def lfsr():
    s, n = 1, 0
    while True:
        s = (s >> 1) ^ (0xB400 if s & 1 else 0)
        n += 1
        if s == 1:
            break
    return case("lfsr", n=16, fr=100), [n, n / 100e6], 1e-9, "16 位的真的转一圈"


def gray():
    g = [int(case("gray", b=b)[0]) for b in range(256)]
    ones = max(bin(g[b] ^ g[(b + 1) % 256]).count("1") for b in range(256))
    return [ones, len(set(g))], [1, 256], 1e-9, "走一圈：相邻的差几位，有几个不同的"


def dyn():
    c, v, rr, dt, u, q = 200e-12, 1.8, 10.0, 1e-12, 0.0, 0.0
    for _ in range(40_000):
        i = (v - u) / rr
        q += i * dt
        u += i * dt / c
    return case("dyn"), [q * v * 0.1 * 50e6 * 1e3, q * v * 0.1 * 1e12], 0.001, "一步一步积出充电的电荷"


def dvfs():
    a, b = case("dyn", v=1.6, fr=40), case("dyn", v=1.8, fr=50)
    return case("dvfs"), [a[0] / b[0], a[1] / b[1], (1 / 40) / (1 / 50)], 1e-9, "两组条件各算一次功耗，再相除"


def epc():
    joule = 9e-3 * (1.4 * 1e6 / 50e6)
    return case("epc"), [joule / 1.4e6 * 1e12, joule / 1e6 * 1e12], 1e-9, "一百万条的总能量，除以周期数、条数"


def gating():
    t = next(k for k in range(1, 100_000) if 2e-6 < 50e-6 * k * 1e-5 + 1e-15)
    return case("gating"), [t * 1e-5], 0.001, "时间一点一点加长，直到省下的更多"


def temp():
    t = 25.0
    for _ in range(200_000):                                       # 热容随便取一个，最后停下来的温度与它无关
        t += (2.0 - (t - 25) / 30) * 0.001
    return case("temp"), [t], 0.002, "一步一步升温，直到不再变"


def ge():
    return case("ge", a=3.7536 * 1234), [1234], 1e-9, "1234 个与非门"


def side():
    x = next(x for x in range(1, 5000) if x * x * 0.5 >= 56566)
    return case("side"), [x * x / 1e6, x], 0.005, "边长一微米一微米地加"


def dies():
    a, best = 20 ** 0.5, 0
    for ox in range(20):
        for oy in range(20):
            n = 0
            for i in range(-24, 24):
                x = max(abs((i + ox / 20) * a), abs((i + 1 + ox / 20) * a))
                if x < 100:
                    h = math.sqrt(10000 - x * x)
                    n += max(0, math.floor(h / a - oy / 20) - math.ceil(-h / a - oy / 20))
            best = max(best, n)
    return case("dies"), [best], 0.02, "真的在圆里摆方格，挑最好的摆法"


def yield_():
    out = []
    for size in (1, 2, 10):
        chips = 40_000 // size
        hit = [False] * chips
        for _ in range(int(40_000 * 0.2 * 0.5)):                   # 同一片晶圆，缺陷一样多
            hit[R.randrange(chips)] = True
        out.append(hit.count(False) / chips)
    return case("yield"), out, 0.04, "在晶圆上随机撒缺陷，数一个也没挨上的"


def rc():
    v, t, tau, dt = 0.0, 0.0, 100.0, 0.001
    while v < 0.5:
        v += (1 - v) / tau * dt
        t += dt
    return case("rc"), [t], 0.001, "一步一步充电，充到一半为止"


def wire():
    n = 60
    r, c, dt = 900 / n, 200e-15 / n, 2e-15
    v, t = [0.0] * n, 0.0
    while v[-1] < 0.5:
        i = [(1.0 if k == 0 else v[k - 1]) - v[k] for k in range(n)]
        v = [v[k] + (i[k] - (i[k + 1] if k + 1 < n else 0.0)) / r / c * dt for k in range(n)]
        t += dt
    return case("wire")[:1], [t * 1e12], 0.03, "切成 60 段，逐步解每段的电压"


def effort():
    d, n = min((n * 64 ** (1 / n) + n, n) for n in range(1, 9))
    return case("effort"), [n, 64 ** (1 / n), d / 5], 1e-9, "级数从 1 试到 8，看哪一种最快"


def ring():
    t, node, val, times = 0.0, 0, [k % 2 for k in range(11)], []
    for _ in range(11 * 40):
        node = (node + 1) % 11
        t += 33.6
        val[node] ^= 1
        if node == 5 and val[5]:
            times.append(t)
    return case("ring"), [1e6 / ((times[-1] - times[0]) / (len(times) - 1))], 1e-6, "让一个沿绕着环跑，量两次上升"


def hit():
    miss, n, first = 1.0, 0, 0.0
    while 1 - miss < 0.99:
        miss *= 1 - 0.001
        n += 1
        first = 1 - miss if n == 1000 else first
    return case("hit"), [first, n], 1e-9, "一次一次地乘，直到有 99% 的把握"


def three():
    """真的错误率正好是 3/n 时，n 次全过的机会应当是 5%。"""
    return [(1 - case("three", n=1000)[0]) ** 1000], [0.05], 0.02, "错误率取 3/n，算全部通过的机会"


def coupon():
    runs, need = 20_000, []
    for _ in range(runs):
        seen, n = set(), 0
        while len(seen) < 41:
            seen.add(R.randrange(41))
            n += 1
        need.append(n)
    need.sort()
    return case("coupon")[:2], [sum(need) / runs, need[int(runs * 0.95)]], 0.02, "碰两万遍：平均，和第 95 百分位"


def exhaust():
    return case("exhaust"), [2 ** 64 / 1e8, 4_294_967_296 / 1e8], 1e-9, "直接除"


CHECKS = {k.strip("_"): v for k, v in globals().items() if callable(v) and k.strip("_") in BY_ID}


def main(argv: list[str]) -> int:
    broken = "--break" in argv
    want = [a for a in argv if not a.startswith("-")] or [x["id"] for x in FORMULAS]
    miss = [x["id"] for x in FORMULAS if x["id"] not in CHECKS]
    if miss or set(want) - set(BY_ID):
        print("没有核对：" + " ".join(miss) if miss else "没有这条公式：" + " ".join(set(want) - set(BY_ID)))
        return 1
    bad = 0
    print("      公式      公式给的" + " " * 16 + "另一种办法" + " " * 14 + "怎样算的")
    for k in want:
        a, b, tol, how = CHECKS[k]()
        assert len(a) == len(b), k
        a = [x * 1.15 for x in a] if broken else a
        ok = all(abs(x - y) <= tol * max(abs(y), 1e-30) for x, y in zip(a, b))
        bad += not ok
        left, right = ("  ".join(f"{x:.4g}" for x in v) for v in (a, b))
        print(f"{'对上' if ok else '不对'}  {k:<10}{left:<24}{right:<24}{how}")
    if broken:
        print(f"{'PASS' if bad == len(want) else 'FAIL'}  每条都改动 15%，{len(want)} 条里抓住 {bad} 条")
        return 0 if bad == len(want) else 1
    print(f"{'FAIL' if bad else 'PASS'}  {len(want)} 条公式，{bad} 条对不上")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
