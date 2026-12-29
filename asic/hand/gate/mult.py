"""手工乘法器：32 × 32 位，两个操作数各自可以是有符号或无符号，给出全部 64 位。

    m = multiplier("booth", nodes=…)          "plain"：一位乘一位；"booth"：基 4 的 Booth 编码

端口：a[31:0]、b[31:0]、sa、sb（1 表示那个操作数有符号）、p[63:0]。RISC-V 的 mul、mulh 是 1、1，mulhu 是 0、0，mulhsu 是 1、0。

一列一列地加（三维法，Oklobdzija、Villeger、Liu；最优性见 Stelling 等，1998）：
    每一列有自己的部分积，还有右边一列送来的进位，每一位都记着什么时候到。每次拿最早到的三位送进一个全加器：和留在本列，进位送到左边一列。剩两位就停。
    最右边几列位数少、到得早，一路加到只剩一位，最后的加法器就不用管它们。

反着算（plain）：全加器的三个输入全部取反，两个输出正好也都取反。所以部分积用 nand2（3.75 µm²）不用 and2（6.26），整棵树算的都是反码，
    最后一级的异或门换成同或就反回来了，一分钱不花。要补的常数算在 plain_rows 里。

Booth 的部分积也只用便宜的门：a 的两种极性全体共用，选“正还是反”、选“一倍还是两倍”各用一个 o22ai_1，一位两个，12.51 µm²。
"""
from __future__ import annotations

import heapq
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import prefix  # noqa: E402
from cellnet import Net  # noqa: E402

N, W = 32, 64
# 从哪只脚到哪个输出大约要多久（ps），只用来决定先加谁；真正的时序由时序程序算
FA_S, FA_C, HA_S, HA_C = (560, 540, 520), (400, 380, 360), 350, 250


class Columns:
    """64 列，每列一堆（到达时间，线）。"""

    def __init__(self, t: Net):
        self.t, self.col, self.k = t, [[] for _ in range(W)], 0

    def put(self, i: int, wire, at: float) -> None:
        if i < W:
            self.k += 1
            heapq.heappush(self.col[i], (at, self.k, wire))

    def take(self, i: int, n: int) -> tuple:
        got = [heapq.heappop(self.col[i]) for _ in range(n)]
        return [g[0] for g in got], [g[2] for g in got]

    def add3(self, i: int) -> None:
        at, w = self.take(i, 3)                                         # 最早的三位；其中最晚的接 CIN，那只脚最快
        s_at, c_at = (max(x + d for x, d in zip(at, D)) for D in (FA_S, FA_C))
        if i == W - 1:                                                  # 最左一列用不着进位：两个异或比一个全加器小
            self.put(i, self.t.xor2_1(self.t.xor2_1(w[0], w[1]), w[2]), s_at)
            return
        co, s = self.t.fa_1(*w, name=f"fa{i}_{self.k}")
        self.put(i, s, s_at)
        self.put(i + 1, co, c_at)

    def add2(self, i: int) -> None:
        at, w = self.take(i, 2)
        co, s = self.t.ha_1(*w, name=f"ha{i}_{self.k}")
        self.put(i, s, max(at) + HA_S)
        self.put(i + 1, co, max(at) + HA_C)

    def add2one(self, i: int) -> None:
        """两位再加一个常数 1：和是同或，进位是或。"""
        at, (a, b) = self.take(i, 2)
        g = self.t.nand2_1(a, b, name=f"hg{i}")
        s, co = self.t.o21ai_1(a, b, g, name=f"hs{i}"), self.t.or2_0(a, b, name=f"hc{i}")
        self.put(i, s, max(at) + 230)
        self.put(i + 1, co, max(at) + 280)

    def reduce(self, ones: int, single: int) -> None:
        """ones：哪些列另有一个常数 1。single：从第 0 列起，这么多列一直加到只剩一位。"""
        for i in range(W):
            one, want = ones >> i & 1, 1 if i < single else 2
            if one:
                if len(self.col[i]) >= 2:
                    self.add2one(i)
                else:
                    self.put(i, "1", 0.0)
            while len(self.col[i]) > want:
                n = len(self.col[i]) - want
                self.add3(i) if n >= 2 or want == 1 and len(self.col[i]) == 3 else self.add2(i)


def plain_rows(t: Net, c: Columns) -> int:
    """一位乘一位，线上放的是反码。返回要补的常数：Σ 线 · 2^列 + 常数 = −1 − 积（模 2^64）。

    正的一项 −ab = (1 − ab) − 1，用 nand2；操作数有符号时，最高位那一行、那一列的权是负的，要送 ab，用 xor2 按符号反过来。
    把各项的 −1 合起来，常数是第 1 – 30 列各一个 1，再加三个跟着 sa、sb 变的位。"""
    n, a, b, sa, sb = N, t.a, t.b, t.sa[0], t.sb[0]
    for i in range(n - 1):
        for j in range(n - 1):
            c.put(i + j, t.nand2_1(a[i], b[j], name=f"pp{i}_{j}"), 110)
    for x, s, y, name in ((a[n - 1], sa, b, "ra"), (b[n - 1], sb, a, "rb")):
        for j in range(n - 1):
            c.put(n - 1 + j, t.xor2_1(t.nand2_1(x, y[j], name=f"{name}n{j}"), s, name=f"{name}{j}"), 330)
    odd = t.xor2_1(sa, sb, name="odd")                                  # 两个符号不同时，两个最高位相乘的权是负的
    c.put(2 * n - 2, t.xor2_1(t.nand2_1(a[n - 1], b[n - 1], name="topn"), odd, name="top"), 330)
    c.put(n - 1, t.inv_1(odd, name="k31"), 0)
    c.put(n, t.nand2_1(sa, sb, name="k32"), 0)
    c.put(2 * n - 1, t.or2_0(sa, sb, name="k63"), 0)
    return sum(1 << i for i in range(1, n - 1))


def booth_rows(t: Net, c: Columns) -> int:
    """基 4 Booth：b 每两位一组，看三位，得到 −2 – 2 中的一个数，乘 a，一共 16 行，再加一行管无符号数的最高位。返回要补的常数：Σ 线 · 2^列 + 常数 = 积。"""
    n, b, sa, sb = N, t.b, t.sa[0], t.sb[0]
    a = list(t.a) + [t.and2_0(sa, t.a[n - 1], name="a32")]              # 33 位有符号数
    an, k0 = [t.inv_1(x, name=f"an{j}") for j, x in enumerate(a)], 0
    for k in range(n // 2):
        x, y = b[2 * k + 1], b[2 * k]
        if k:
            one_n = t.xnor2_1(y, b[2 * k - 1], name=f"one{k}")
        else:
            one_n = t.inv_1(y, name="one0")
        two_n = t.nand2_1(one_n, t.xor2_1(x, y, name=f"ne{k}"), name=f"two{k}")
        neg, neg_n = t.buf_2(x, name=f"neg{k}"), t.inv_2(x, name=f"negn{k}")
        v = [t.o22ai_1(a[j], neg, an[j], neg_n, name=f"v{k}_{j}") for j in range(n + 1)]                       # 正的给 !a，负的给 a
        for j in range(n + 1):
            c.put(2 * k + j, t.o22ai_1(v[j], one_n, v[j - 1] if j else neg_n, two_n, name=f"pp{k}_{j}"), 520)   # 0 倍时两边都是 1，输出 0
        c.put(2 * k + n + 1, t.a21o_1(one_n, two_n, v[n], name=f"sg{k}"), 480)                                 # 符号位取反送出去，差的 −1 归进常数
        k0 -= 1 << (2 * k + n + 1)
        c.put(2 * k, t.a21oi_1(one_n, two_n, neg_n, name=f"inc{k}"), 330)                                      # 负数：取反以后还要加一
    last = t.nor2b_1(sb, b[n - 1], name="last")                         # b 无符号而最高位是 1：再加一个 a · 2^32
    for j in range(n):
        c.put(n + j, t.and2_0(t.a[j], last, name=f"pl{j}"), 350)
    return k0 & ((1 << W) - 1)


def multiplier_net(kind: str = "booth", nodes=None, pol=None, single: int = 0, carry=prefix.Carry, half: str = "g", **_) -> Net:
    t = Net("mul32", a=("input", N), b=("input", N), sa=("input", 1), sb=("input", 1), p=("output", W))
    c = Columns(t)
    ones = (plain_rows if kind == "plain" else booth_rows)(t, c)
    c.reduce(ones, single)
    t.cut = [[w for _, _, w in sorted(c.col[i])] for i in range(W)]                                            # 压缩的结果，每列一位或两位：证明时在这里剪开
    t.when = [[at for at, _, _ in sorted(c.col[i])] for i in range(W)]
    flip = kind == "plain"
    for i in range(single):
        t.p[i] = t.inv_1(t.cut[i][0], name=f"p{i}") if flip else t.cut[i][0]
    x, y = [r[0] for r in t.cut[single:]], [r[1] if len(r) > 1 else "0" for r in t.cut[single:]]
    w = W - single
    half = half * w if len(half) == 1 else half
    g_n, p_n = [t.nand2_1(x[i], y[i], name=f"gn{i}") for i in range(w)], [t.nor2_1(x[i], y[i], name=f"pn{i}") for i in range(w)]
    net = carry(t, g_n, p_n, nodes, None, pol)
    for i in range(w):
        h, hp = (t.a21oi_1(x[i], y[i], p_n[i], name=f"h{i}"), 1) if half[i] == "p" else (t.o21ai_1(x[i], y[i], g_n[i], name=f"h{i}"), 0)
        ci, q = net.any(i - 1) if i else (None, 1)
        if i == 0:
            t.p[single] = h if hp != flip else t.inv_1(h, name="s0")
        else:
            t.p[i + single] = (t.xor2_1 if (hp == q) != flip else t.xnor2_1)(h, ci, name=f"s{i}")              # 反着算的，这里把异或换成同或
    return t


def multiplier(kind: str = "booth", nodes=None, **k) -> dict:
    t = multiplier_net(kind, nodes, **k)
    t.drop_unused()
    prefix.merge_inverters(t, {b for r in t.cut for b in r})
    m = t.module()
    m["cut"] = t.cut
    return m


def spec(v: dict) -> dict:
    sg = lambda x, s: x - (1 << 32) if s and x >> 31 else x
    return {"p": sg(v["a"], v["sa"]) * sg(v["b"], v["sb"]) & ((1 << W) - 1)}
