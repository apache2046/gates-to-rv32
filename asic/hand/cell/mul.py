#!/usr/bin/env python3
"""16 × 16 无符号乘法器：同一种搭法，全加器分别用库里的 fa_1 和自己画的 hand__fan_1。

    python3 mul.py                       同样快的时候各多大（没有算连线），并检查功能
    python3 mul.py --all                 旋钮全试一遍，列出每种做法的面积、延迟边界
    python3 mul.py --raw                 跳过第二步，看它省了多少
    python3 mul.py --bug carry | half | pp        故意弄坏一处，检查必须能发现

三步：
1 排   一列一列地加，每次拿最早凑得齐的三位送进一个全加器，和留在本列，进位送到左边一列，直到每列剩两位。
       自己的全加器收三个正的就吐两个反的，收三个反的就吐两个正的；三个里混了一种，就要补反相器，算晚到 45 ps。
2 调   这样排完，极性对不上的地方还是不少。
       同一列里两个位置上的线可以对调，每个加法器收正的还是收反的也可以挑：随机地试，留下反相器更少、又不更晚的。
3 搭   放单元。部分积两种极性一样便宜：nand2(a, b) 是反的，nor2(!a, !b) 是正的，都是 3 格，缺哪种做哪种；半加器也有收正、收反两种。
       最后两行用一棵前缀树加起来。
"""
from __future__ import annotations

import argparse
import math
import random
import sys

import own
import cellnet as C
import judge as J

M = 16
# 从输入到输出大约多少 ps，只用来决定先加谁：（到和，到进位）；三只脚从慢到快，最晚到的接最快的那只
DELAY = {"own": ((470, 440, 440), (270, 260, 250)), "fa_1": ((420, 420, 400), (330, 320, 300)), "half": ((190, 190), (90, 90))}
INV, PP = 45, 90


# ───────────── 1 排 ─────────────
class Plan:
    """nodes[k] = (列, 几个输入)；src[(k, j)] = 第 k 个加法器第 j 个输入接谁；src[("end", 列, j)] = 剩下来的。
    线的名字：("pp", i, j)、(k, "s")、(k, "c")。"""

    def __init__(self, kind: str, single: int):
        self.kind, self.single, self.nodes, self.src = kind, single, [], {}
        self.pol: list = []                                                  # 每个加法器收反的（1）还是收正的（0）
        col = [[] for _ in range(2 * M + 1)]
        for i in range(M):
            for j in range(M):
                col[i + j].append((PP, ("pp", i, j), None))                   # 部分积两种极性都现成，没有定
        for i in range(2 * M):
            want = 1 if i < single else 2
            while len(col[i]) > want:
                n = len(col[i]) - want
                n = 3 if n >= 2 or want == 1 and len(col[i]) == 3 else 2
                pick = lambda pol: sorted(((x[0] + (0 if x[2] in (None, pol) else INV), q) for q, x in enumerate(col[i])))[:n]
                pol = min((1, 0) if kind == "own" or n == 2 else (1,), key=lambda q: (pick(q)[-1][0], -q))
                use = pick(pol)
                got, col[i] = [(at, col[i][q][1]) for at, q in use], [x for q, x in enumerate(col[i]) if q not in {q for _, q in use}]
                k = len(self.nodes)
                self.nodes.append((i, n))
                self.pol.append(pol)
                for j, (_, w) in enumerate(got):
                    self.src[k, j] = w
                s, c = (max(a + d for (a, _), d in zip(got, x)) for x in DELAY[kind if n == 3 else "half"])
                out = pol ^ (n == 2 or kind == "own")
                col[i].append((s, (k, "s"), out))
                col[i + 1].append((c, (k, "c"), out))
            for j, (_, w, _) in enumerate(col[i]):
                self.src["end", i, j] = w
        self.ends = [[k for k in self.src if k[0] == "end" and k[1] == i] for i in range(2 * M)]
        self.sinks: list = [[] for _ in range(2 * M)]                        # 每一列有哪些位置，对调只在同一列里
        for k in self.src:
            self.sinks[k[1] if k[0] == "end" else self.nodes[k[0]][0]].append(k)

    def comes(self, w: tuple):
        """这根线是正的（0）还是反的（1）；部分积没有定，返回 None。"""
        if w[0] == "pp":
            return None
        return self.pol[w[0]] ^ (self.nodes[w[0]][1] == 2 or self.kind == "own")

    def end_pol(self, i: int) -> int:
        """第 i 列剩下来的线要什么极性：单独一位的直接输出，要正的；两位的随便，一样就行。"""
        if i < self.single:
            return 0
        return next((p for p in (self.comes(self.src[k]) for k in self.ends[i]) if p is not None), 1)

    def flips(self) -> int:
        """一共要补几个反相器。"""
        n = 0
        for k, w in self.src.items():
            p = self.comes(w)
            n += p is not None and p != (self.end_pol(k[1]) if k[0] == "end" else self.pol[k[0]])
        return n

    def arrive(self) -> dict | None:
        """每根线什么时候到；有环就返回 None。"""
        at: dict = {}
        state: dict = {}
        for start in range(len(self.nodes)):
            stack = [start]
            while stack:
                x = stack[-1]
                if state.get(x) == 2:
                    stack.pop()
                    continue
                src = [self.src[x, j] for j in range(self.nodes[x][1])]
                need = [w[0] for w in src if w[0] != "pp" and state.get(w[0]) != 2]
                if need:
                    if state.get(x) == 1 or any(state.get(q) == 1 for q in need):          # 等着的东西又在等自己
                        return None
                    state[x] = 1
                    stack += need
                    continue
                t = sorted((PP if w[0] == "pp" else at[w]) + (INV if self.comes(w) not in (None, self.pol[x]) else 0) for w in src)
                sd, cd = DELAY[self.kind if len(src) == 3 else "half"]
                at[x, "s"], at[x, "c"], state[x] = max(a + d for a, d in zip(t, sd)), max(a + d for a, d in zip(t, cd)), 2
                stack.pop()
        return at

    def late(self, at: dict) -> float:
        return max(at.get(w, PP) for k, w in self.src.items() if k[0] == "end")

    # ───────────── 2 调 ─────────────
    def polish(self, moves: int, seed: int = 1) -> None:
        r, limit = random.Random(seed), self.late(self.arrive())
        now = best = self.flips()
        keep = dict(self.src), list(self.pol)
        for step in range(moves):
            heat = 1.2 * (1 - step / moves) + 0.05
            k = a = b = None
            if r.random() < 0.4:
                k = r.randrange(len(self.nodes))
                self.pol[k] ^= 1
            else:
                s = self.sinks[r.randrange(2 * M)]
                if len(s) < 2:
                    continue
                a, b = r.sample(s, 2)
                if a[0] == b[0]:
                    continue
                self.src[a], self.src[b] = self.src[b], self.src[a]
            new = self.flips()
            good = new <= now or r.random() < math.exp((now - new) / heat)
            if good:
                at = self.arrive()
                good = at is not None and self.late(at) <= limit + 1
            if not good:                                                     # 退回去
                if k is not None:
                    self.pol[k] ^= 1
                else:
                    self.src[a], self.src[b] = self.src[b], self.src[a]
                continue
            now = new
            if now < best:
                best, keep = now, (dict(self.src), list(self.pol))
        self.src, self.pol = keep


# ───────────── 3 搭 ─────────────
class Build:
    def __init__(self, plan: Plan):
        self.p, self.neg, self.wire = plan, {}, {}
        t = self.t = C.Net("mul16", a=("input", M), b=("input", M), p=("output", 2 * M))
        self.used = {"inv": 0, "adder": sum(n == 3 for _, n in plan.nodes), "half": sum(n == 2 for _, n in plan.nodes)}
        at = plan.arrive()
        for k in sorted(range(len(plan.nodes)), key=lambda k: at[k, "c"]):   # 先到的先搭，用到的线就都已经有了
            i, n = plan.nodes[k]
            pol = plan.pol[k]
            w = [self.bit(x, pol) for x in sorted((plan.src[k, j] for j in range(n)), key=lambda w: at.get(w, PP))]          # 最晚到的接最快的脚
            if n == 3 and plan.kind == "own":
                c, s = t.cell("hand__fan_1", name=f"fa{i}_{k}", A=w[0], B=w[1], CI=w[2])
            elif n == 3:
                c, s = t.fa_1(*w, name=f"fa{i}_{k}")                         # 三个输入都取反，两个输出正好也都取反
            elif pol:                                                        # 半加器，收反的，吐正的
                c = t.nor2_1(*w, name=f"hc{i}_{k}")
                s = t.a21oi_1(*w, c, name=f"hs{i}_{k}")
            else:
                c = t.nand2_1(*w, name=f"hc{i}_{k}")
                s = t.o21ai_1(*w, c, name=f"hs{i}_{k}")
            self.wire[k, "s"], self.wire[k, "c"] = s, c
        self.last([[(plan.comes(plan.src[k]), plan.src[k]) for k in e] for e in plan.ends], plan.single)
        t.drop_unused()

    def bit(self, w: tuple, pol: int) -> int:
        """线 w 的 pol 极性的那一份。"""
        t = self.t
        if w[0] == "pp":
            _, i, j = w
            if pol:
                return t.nand2_1(t.a[i], t.b[j], name=f"pp{i}_{j}")
            for n, x, k in (("an", t.a, i), ("bn", t.b, j)):
                if (n, k) not in self.neg:
                    self.neg[n, k] = t.inv_2(x[k], name=f"{n}{k}")
            return t.nor2_1(self.neg["an", i], self.neg["bn", j], name=f"pp{i}_{j}")
        if self.p.comes(w) == pol:
            return self.wire[w]
        self.used["inv"] += 1
        return t.inv_1(self.wire[w], name=f"flip{self.used['inv']}")

    def last(self, col: list, single: int) -> None:
        """单独一位的列直接输出；其余两行用 Sklansky 前缀树加。只用反相的门，一级高有效、一级低有效。"""
        t = self.t
        for i in range(single):
            t.p[i] = self.bit(col[i][0][1], 0) if col[i] else "0"
        n = 2 * M - single
        G: list = []
        P: list = []
        half: list = []
        for i in range(n):
            x = col[i + single]
            if not x:
                G.append(None), P.append(None), half.append(None)
                continue
            pol = next((p for p, _ in x if p is not None), 1)
            w = [self.bit(q, pol) for _, q in x]
            if len(w) == 1:                                                  # 只有一位：自己不产生进位，进位来了就传过去
                G.append(None), P.append({pol: w[0]}), half.append({pol: w[0]})
            elif pol:                                                        # 两位是反的：nor 得到“都是 1”，nand 得到“至少一个 1”
                g, q = t.nor2_1(*w, name=f"g{i}"), t.nand2_1(*w, name=f"q{i}")
                G.append({0: g}), P.append({0: q}), half.append({0: t.a21oi_1(*w, g, name=f"x{i}")})
            else:
                g, q = t.nand2_1(*w, name=f"g{i}"), t.nor2_1(*w, name=f"q{i}")
                G.append({1: g}), P.append({1: q}), half.append({1: t.o21ai_1(*w, g, name=f"x{i}")})

        def get(sig: dict, pol: int) -> int:
            if pol not in sig:
                sig[pol] = t.inv_1(sig[1 - pol])
            return sig[pol]

        def join(gh, ph, gl, pl, first: bool):
            """高段 (gh, ph) 并上低段 (gl, pl)：g = gh | ph·gl，p = ph·pl。没有的就是 0。"""
            pol = next(iter(gh or gl or ph or {0: 0}))
            if ph is None or gl is None:
                new = gh
            elif gh is None:
                a, b = get(ph, pol), get(gl, pol)
                new = {1 - pol: (t.nor2_1 if pol else t.nand2_1)(a, b)}
            else:
                a, b, c = get(ph, pol), get(gl, pol), get(gh, pol)
                new = {1 - pol: (t.o21ai_1 if pol else t.a21oi_1)(a, b, c)}
            q = None
            if not first and ph is not None and pl is not None:
                a, b = get(ph, pol), get(pl, pol)
                q = {1 - pol: (t.nor2_1 if pol else t.nand2_1)(a, b)}
            return new, q
        G, P, d = [dict(x) if x else None for x in G], [dict(x) if x else None for x in P], 1
        while d < n:
            nG, nP = list(G), list(P)
            for i in range(n):
                if i // d % 2:
                    j = i // d * d - 1
                    nG[i], nP[i] = join(G[i], P[i], G[j], P[j], j < d)
            G, P, d = nG, nP, 2 * d
        for i in range(n):
            c, h = G[i - 1] if i else None, half[i]
            if h is None:                                                    # 最左一列空着：就是右边来的进位
                t.p[i + single] = get(c, 0) if c else "0"
            elif c is None:
                t.p[i + single] = get(h, 0)
            else:
                hp, cp = next(iter(h)), next(iter(c))
                t.p[i + single] = (t.xor2_1 if hp == cp else t.xnor2_1)(h[hp], c[cp], name=f"s{i}")


MOVES = 12000


def multiplier(kind: str = "own", single: int = 8, seed: int = 1, moves: int = MOVES) -> dict:
    p = Plan(kind, single)
    if moves:
        p.polish(moves, seed)
    b = Build(p)
    m = b.t.module()
    m["used"] = b.used
    return m


def every(kind: str, moves: int = MOVES, seeds=(1, 2)) -> list[tuple]:
    """右边几列一直加到只剩一位（0 到 15），每种换两个随机种子。→ [(面积, 延迟, (单列, 种子), 网表)]"""
    out = []
    for s in range(16):
        for seed in seeds if moves else seeds[:1]:
            m = multiplier(kind, s, seed, moves)
            out.append((C.area(m), J.timing(m), (s, seed), m))
    return out


def best(kind: str, moves: int = MOVES) -> tuple:
    """面积 × 延迟最小的一种。"""
    return min(every(kind, moves), key=lambda x: x[0] * x[1])


def pair(moves: int = MOVES) -> dict:
    """拿来做版图的一对：fa_1 取面积 × 延迟最小的；自己的取不比它慢的里面最小的。"""
    a = best("fa_1", moves)
    return {"fa_1": a, "own": min((r for r in every("own", moves) if r[1] <= a[1]), key=lambda r: r[0])}


def front(rows: list[tuple]) -> list[tuple]:
    return sorted((r for r in rows if not any(q[0] <= r[0] and q[1] <= r[1] and q[:2] != r[:2] for q in rows)), key=lambda r: r[0])


BUGS = {"carry": "一个全加器的和、进位接反", "half": "一个半加器用错了门", "pp": "一个部分积的两个输入接成了同一位"}


def break_it(m: dict, bug: str) -> None:
    c = m["cells"]
    if bug == "carry":
        x = c[[i for i in c if i.startswith("fa")][30]]["connections"]
        k, s = ("CON", "SN") if "CON" in x else ("COUT", "SUM")
        x[s], x[k] = x[k], x[s]
    elif bug == "half":
        k = next(j for j in c if j.startswith("hs"))
        c[k]["type"] = {"sky130_fd_sc_hd__a21oi_1": "sky130_fd_sc_hd__o21ai_1", "sky130_fd_sc_hd__o21ai_1": "sky130_fd_sc_hd__a21oi_1"}[c[k]["type"]]
    else:
        k = c["pp7_8"]["connections"]
        k["B"] = list(k["A"])


def report(kind: str, m: dict, knob: tuple) -> bool:
    say = J.check(m, lambda v: {"p": v["a"] * v["b"]})
    print(f"{'PASS' if say is None else 'FAIL'}  {kind:<6}{len(m['cells']):>5} 个单元，全加器 {m['used']['adder']}，半加器 {m['used']['half']}，补极性的反相器 {m['used']['inv']:>2}；"
          f"{C.area(m):.0f} µm²，{J.timing(m):.0f} ps（单列 {knob[0]}，种子 {knob[1]}）" + (f"  {say}" if say else ""), flush=True)
    return say is None


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bug", choices=sorted(BUGS))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--raw", action="store_true")
    a = ap.parse_args()
    ok = True
    if not (a.bug or a.all or a.raw):
        for kind, r in pair().items():
            ok &= report(kind, r[3], r[2])
        sys.exit(not ok)
    for kind in ("fa_1", "own"):
        if a.bug:
            m = multiplier(kind)
            break_it(m, a.bug)
            ok &= report(kind, m, (8, 1))
        else:
            moves = 0 if a.raw else MOVES
            for r in front(every(kind, moves)) if a.all else [best(kind, moves)]:
                ok &= report(kind, r[3], r[2])
    sys.exit(not ok)
