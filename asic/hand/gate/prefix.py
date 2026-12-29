"""前缀网络：用一组“节点”表示，变成库单元的网表。加法器、ALU 里的进位、比较器都用它。

一个节点 (i, j) 管第 i 位到第 j 位这一段。每一位 i 有一串节点，j 从 i 一路降到 0；节点 (i, j) 由同一串里的上一个 (i, k) 和 (k−1, j) 合成。
所以只要列出有哪些节点，整个网络就定了：
    行波进位      每一位只有 (i, 0)
    Brent-Kung、Sklansky、Kogge-Stone …      named(名字, 位数)
"""
from __future__ import annotations


def legal(nodes, n: int) -> frozenset:
    """补上缺的：每一位都要有 (i, i) 和 (i, 0)；每个节点要用到的低段 (k−1, j) 也要有。"""
    row = [sorted({j for i2, j in nodes if i2 == i and j <= i} | {i, 0}, reverse=True) for i in range(n)]
    for i in range(n - 1, -1, -1):
        for k, j in zip(row[i], row[i][1:]):
            if j not in row[k - 1]:
                row[k - 1] = sorted(row[k - 1] + [j], reverse=True)
    return frozenset((i, j) for i in range(n) for j in row[i])


def named(kind: str, n: int) -> frozenset:
    s, d = {(i, i) for i in range(n)}, 1
    if kind == "ripple":
        pass
    elif kind == "sklansky":
        while d < n:
            s |= {(i, i // (2 * d) * 2 * d) for i in range(n) if i // d % 2}
            d *= 2
    elif kind == "ks":
        while d < n:
            s |= {(i, max(0, i - 2 * d + 1)) for i in range(d, n)}
            d *= 2
    elif kind == "bk":
        while d < n:
            s |= {(i, i - 2 * d + 1) for i in range(2 * d - 1, n, 2 * d)}
            d *= 2
    elif kind == "hc":
        while d < n:
            s |= {(i, max(0, i - 2 * d + 1)) for i in range(n) if i % 2 and i >= d}
            d *= 2
    elif kind.startswith("skip"):                                       # skip4：每 4 位一组，组里行波，组和组之间一段一段接
        g = int(kind[4:])
        s |= {(i, i // g * g) for i in range(n)}
    elif kind.startswith("sk"):                                         # sk2、sk4：隔 g 位才有一棵 Sklansky，中间的位行波补上
        g, d = int(kind[2:]), int(kind[2:])
        s |= {(i, i // g * g) for i in range(n) if i % g == g - 1}
        while d < n:
            s |= {(i, i // (2 * d) * 2 * d) for i in range(n) if i // d % 2 and i % g == g - 1}
            d *= 2
    else:
        raise ValueError(kind)
    return legal(s, n)


def parents(nodes, n: int) -> dict:
    """节点 → （高段，低段）。"""
    out = {}
    for i in range(n):
        row = sorted((j for i2, j in nodes if i2 == i), reverse=True)
        for k, j in zip(row, row[1:]):
            out[(i, j)] = ((i, k), (k - 1, j))
    return out


def depth(nodes, n: int) -> int:
    par, lev = parents(nodes, n), {(i, i): 0 for i in range(n)}
    for x in sorted(par, key=lambda x: x[0] - x[1]):
        lev[x] = 1 + max(lev[p] for p in par[x])
    return max(lev.values())


class Carry:
    """把节点变成单元。g_n、p_n：每一位的产生、传播，低电平有效（nand2、nor2 直接给出来的样子）；cin：从最右边进来的进位（没有就写 None）。

    一级反相门吃进低有效的，给出高有效的，下一级反过来：
        吃低有效   G = !(g_n · (p_n + 低段 g_n))   o21ai        P = !(p_n + 低段 p_n)    nor2
        吃高有效   G = !(g + p · 低段 g)           a21oi        P = !(p · 低段 p)        nand2
    两边极性对不上时补一个反相器，同一根线只补一次。any(i) 拿到第 i 位往左送的进位，哪种极性现成就给哪种；get(i, pol) 指定极性。"""

    def __init__(self, net, g_n: list, p_n: list, nodes, cin=None, pol: dict | None = None, allp: bool = False):
        """allp：连到第 0 位为止的段也算出 P（比较器要用：全都传播）；第 0 位的 p_n 写 None，表示那里没有传播可言，当成一直成立。nodes：节点；pol：{节点: 吃哪种极性}，不写就照“高段现成是哪种就吃哪种”。cin：(线, 极性)。"""
        n = len(g_n)
        self.net, self.G, self.P, self.used, self.native = net, {}, {}, set(), {}
        for i in range(n):
            self.G[(i, i)], self.P[(i, i)], self.native[(i, i)] = {0: g_n[i]}, {0: p_n[i]} if p_n[i] is not None else None, 0
        if cin:                                                         # 进位并进第 0 位
            self.first(cin, g_n[0], p_n[0])
        par = parents(nodes, n)
        needP = {hi for hi, _ in par.values()} | {lo for x, (_, lo) in par.items() if x[1] != 0} | ({(i, 0) for i in range(n)} if allp else set())
        for x in sorted(par, key=lambda x: (x[0] - x[1], x)):
            hi, lo = par[x]
            q = (pol or {}).get(x, self.native[hi])
            gh, ph, gl = self.at("G", hi, q), self.at("P", hi, q), self.at("G", lo, q)
            self.native[x] = 1 - q
            self.G[x] = {1 - q: (net.a21oi_1 if q else net.o21ai_1)(ph, gl, gh, name=f"g{x[0]}_{x[1]}")}
            if x in needP and (x[1] != 0 or allp) and self.P[lo] is None:
                self.P[x] = self.P[hi]
            elif x in needP and (x[1] != 0 or allp):
                self.P[x] = {1 - q: (net.nand2_1 if q else net.nor2_1)(ph, self.at("P", lo, q), name=f"p{x[0]}_{x[1]}")}

    def first(self, cin, g_n, p_n):
        w, q = cin
        t = self.net.o21ai_1(p_n, w, g_n, name="c0") if q == 0 else self.net.a21oi_1(self.at("P", (0, 0), 1), w, self.at("G", (0, 0), 1), name="c0")
        self.G[(0, 0)], self.P[(0, 0)], self.native[(0, 0)], self.used = {1 - q: t}, {}, 1 - q, set()

    def at(self, kind: str, x, q: int):
        sig = getattr(self, kind)
        if q not in sig[x]:
            sig[x][q] = self.net.inv_1(sig[x][1 - q], name=f"i{kind.lower()}{x[0]}_{x[1]}")
        self.used.add((kind, x, q))
        return sig[x][q]

    def any(self, i: int) -> tuple:
        """（线, 极性）。反过来的那种极性已经有了、原来那种没有别人用时，用反过来的：两个门能合成一个同相的单元。"""
        x, q = (i, 0), self.native[(i, 0)]
        if 1 - q in self.G[x] and ("G", x, q) not in self.used:
            q = 1 - q
        return self.at("G", x, q), q

    def get(self, i: int, q: int = 1):
        return self.at("G", (i, 0), q)


class Open(Carry):
    """占位的进位网络：什么也不搭，只记下两头接在哪里。search.py 用它拿到“除了进位网络以外”的部分。"""

    def __init__(self, net, g_n, p_n, nodes, cin=None, pol=None):
        self.net, self.n, self.hole = net, len(g_n), {}
        self.leaf = [(g, 0, p, 0) for g, p in zip(g_n, p_n)]
        if cin:
            self.G, self.P, self.used, self.native = {(0, 0): {0: g_n[0]}}, {(0, 0): {0: p_n[0]}}, set(), {(0, 0): 0}
            self.first(cin, g_n[0], p_n[0])
            q = self.native[(0, 0)]
            self.leaf[0] = (self.G[(0, 0)][q], q, None, 0)
        net.open = self

    def any(self, i: int) -> tuple:
        return self.hole.setdefault(i, self.net.wire()), 1

    def get(self, i: int, q: int = 1):
        w = self.any(i)[0]
        return w if q else self.net.inv_1(w)


def merge_inverters(net, keep=()) -> int:
    """一个反相门的输出如果只送给一个反相器，两个合成一个同相的单元：a21oi + inv → a21o，省 1.25 µm²。keep：这些线要留着。"""
    pair = {"a21oi_1": "a21o_1", "o21ai_1": "o21a_1", "nand2_1": "and2_0", "nor2_1": "or2_0", "nand3_1": "and3_1", "nor3_1": "or3_1", "a31oi_1": "a31o_1", "a211oi_1": "a211o_1", "o22ai_1": "o22a_1"}
    short = lambda c: c["type"].split("__")[1]
    use, n = {}, 0
    for i, c in net.cells.items():
        for q, (b,) in c["connections"].items():
            if q not in ("X", "Y", "COUT", "SUM"):
                use.setdefault(b, []).append(i)
    outs = {b for p in net.ports.values() if p["direction"] == "output" for b in p["bits"]}
    for i in list(net.cells):
        c = net.cells.get(i)
        if not c or short(c) not in pair:
            continue
        y = c["connections"]["Y"][0]
        u = use.get(y, [])
        if y not in outs and y not in keep and len(u) == 1 and short(net.cells[u[0]]) == "inv_1":
            x = net.cells.pop(u[0])["connections"]["Y"]
            c["type"] = c["type"].replace(short(c), pair[short(c)])
            del c["connections"]["Y"]
            c["connections"]["X"] = x
            n += 1
    return n
