#!/usr/bin/env python3
"""并发断言的参考模型：把“序列”和“性质”的含义直接写成 Python，和任何仿真器都无关。

    python3 -B sva_ref.py             对 features/a_*.sv 里的每条断言算出“应该失败几次、匹配几次”，和文件里的期望值核对；
                                      还要求每段波形里既有失败的、也有成立的：只有一种结果的探针，工具错了它也看不出来
    python3 -B sva_ref.py --explain   再把每一次尝试的经过打印出来：第几拍起头、第几拍有了结论

做法：一个序列从某一拍开始匹配，每走一拍，回答两件事：
    1. 这一拍它有没有匹配完？
    2. 还剩下哪些“后续”要从下一拍接着匹配？
后续的集合空了而又从没匹配过，就是失败；到仿真结束集合还不空，就是“没有结论”（弱性质不算失败）。
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

INF = 10**9
Bool = Callable[[int], bool]                 # 第 t 拍这个条件成立吗


# ── 序列。step(t) 返回（这一拍匹配完了吗, 从下一拍接着匹配的后续集合） ─────────────

@dataclass(frozen=True)
class B:
    """一个布尔条件，占一拍"""
    f: Bool
    def step(self, t): return self.f(t), frozenset()


@dataclass(frozen=True)
class Wait:
    """再等 lo 到 hi 拍，然后开始 s（lo = 0 表示这一拍就可以开始）"""
    lo: int
    hi: int
    s: object
    def step(self, t):
        done, rest = (False, frozenset())
        if self.lo == 0:
            done, rest = self.s.step(t)
        if self.hi > 0:
            rest |= {Wait(max(0, self.lo - 1), self.hi if self.hi >= INF else self.hi - 1, self.s)}
        return done, rest


@dataclass(frozen=True)
class Cat:
    """a ##[lo:hi] b"""
    a: object
    lo: int
    hi: int
    b: object
    def step(self, t):
        da, ra = self.a.step(t)
        done, rest = False, frozenset(Cat(r, self.lo, self.hi, self.b) for r in ra)
        if da:                               # a 在这一拍匹配完：隔 lo–hi 拍开始 b，隔 0 拍就是同一拍
            if self.lo == 0:
                done, rb = self.b.step(t)
                rest |= rb
            if self.hi > 0:
                lo, hi = max(1, self.lo), self.hi
                rest |= {Wait(lo - 1, hi if hi >= INF else hi - 1, self.b)}
        return done, rest


@dataclass(frozen=True)
class Or:
    a: object
    b: object
    def step(self, t):
        (da, ra), (db, rb) = self.a.step(t), self.b.step(t)
        return da or db, ra | rb


@dataclass(frozen=True)
class And:
    """两个都要匹配，后结束的那个说了算。None 表示那一边已经匹配完"""
    a: object
    b: object
    def step(self, t):
        da, ra = (True, frozenset()) if self.a is None else self.a.step(t)
        db, rb = (True, frozenset()) if self.b is None else self.b.step(t)
        done = da and db
        rest = {And(x, y) for x in ra for y in rb}
        if da: rest |= {And(None, y) for y in rb}
        if db: rest |= {And(x, None) for x in ra}
        return done, frozenset(rest)


@dataclass(frozen=True)
class Intersect:
    """同时开始，同时结束"""
    a: object
    b: object
    def step(self, t):
        (da, ra), (db, rb) = self.a.step(t), self.b.step(t)
        return da and db, frozenset(Intersect(x, y) for x in ra for y in rb)


@dataclass(frozen=True)
class First:
    """first_match：匹配一次就停"""
    alts: frozenset
    def step(self, t):
        res = [s.step(t) for s in self.alts]
        if any(d for d, _ in res):
            return True, frozenset()
        rest = frozenset().union(*[r for _, r in res]) if res else frozenset()
        return False, (frozenset({First(rest)}) if rest else frozenset())


def true(t): return True
def rep(s, lo, hi):
    """s[*lo:hi]，lo ≥ 1"""
    if hi >= INF:
        return Rep(s, lo)
    out = None
    for n in range(lo, hi + 1):
        one = s
        for _ in range(n - 1):
            one = Cat(one, 1, 1, s)
        out = one if out is None else Or(out, one)
    return out


@dataclass(frozen=True)
class Rep:
    """s[*lo:$]，lo ≥ 1"""
    s: object
    lo: int
    def step(self, t):
        d, r = self.s.step(t)
        rest = frozenset(Cat(x, 1, 1, Rep(self.s, max(1, self.lo - 1))) for x in r)
        if self.lo <= 1:
            rest |= r
        if d:
            rest |= {Rep(self.s, max(1, self.lo - 1))}
        return d and self.lo <= 1, rest


def goto(b: Bool, n: int):
    """b[->n]：第 n 次出现的那一拍"""
    nb = B(lambda t: not b(t))
    one = Or(B(b), Cat(Rep(nb, 1), 1, 1, B(b)))
    out = one
    for _ in range(n - 1):
        out = Cat(out, 1, 1, one)
    return out


def nonconsec(b: Bool, n: int):
    """b[=n]：b[->n] 之后还可以再空几拍"""
    nb = B(lambda t: not b(t))
    return Or(goto(b, n), Cat(goto(b, n), 1, 1, Rep(nb, 1)))


def throughout(b: Bool, s): return Intersect(Rep(B(b), 1), s)
def within(s1, s2):
    any1 = Rep(B(true), 1)
    pad = Or(s1, Or(Cat(any1, 1, 1, s1), Or(Cat(s1, 1, 1, any1), Cat(any1, 1, 1, Cat(s1, 1, 1, any1)))))
    return Intersect(pad, s2)


# ── 跑一遍 ───────────────────────────────────────────────────────────────────

def matches(s, t0: int, end: int) -> tuple[list[int], int | None]:
    """从 t0 起头：返回（所有匹配完的拍，后续集合变空的那一拍；到最后还没空就是 None）"""
    cur, ends = {s}, []
    for t in range(t0, end):
        nxt = set()
        hit = False
        for x in cur:
            d, r = x.step(t)
            hit |= d
            nxt |= r
        if hit:
            ends.append(t)
        if not nxt:
            return ends, t
        cur = nxt
    return ends, None


def check_seq(s, t0: int, end: int) -> tuple[str, int | None]:
    """序列当性质用：匹配到一次就算成立；没有希望了就是失败；否则没有结论"""
    ends, dead = matches(s, t0, end)
    if ends:
        return "成立", ends[0]
    return ("失败", dead) if dead is not None else ("没有结论", None)


def implies(ante, cons, end: int, gap: int, negate: bool = False, log: list | None = None) -> tuple[int, int]:
    """ante |-> cons（gap = 0）或 ante |=> cons（gap = 1）：返回（失败的尝试数，前件匹配了并且成立的尝试数）"""
    fails = passes = 0
    for t0 in range(end):
        ends, _ = matches(ante, t0, end)
        verdicts = [(e, *check_seq(cons, e + gap, end)) for e in ends if e + gap < end]
        bad = [v for v in verdicts if v[1] == ("成立" if negate else "失败")]
        if bad:
            fails += 1
        elif verdicts and all(v[1] != "没有结论" for v in verdicts):
            passes += 1
        if log is not None and ends:
            log.append(f"    第 {t0:>2} 拍起头：前件在 {ends} 匹配 → " + "，".join(
                f"{v}{'' if w is None else f'（第 {w} 拍）'}" for _, v, w in verdicts))
    return fails, passes


def covers(s, end: int) -> tuple[int, int]:
    """（cover property 算几次：每次起头最多一次；cover sequence 算几次：每个匹配都算）"""
    all_ends = [matches(s, t, end)[0] for t in range(end)]
    return sum(1 for e in all_ends if e), sum(len(e) for e in all_ends)


# ── features/a_*.sv：激励和期望值从文件里读，性质的含义在这里另写一遍 ──────────────────

N = 16
FEATURES = Path(__file__).resolve().parent / "features"


class File:
    """一个特性文件：f.a 是文件里 localparam A 那串激励，f.want("fails") 是期望值，f.prop("fails") 是断言的原文。"""

    def __init__(self, name: str):
        self.text = (FEATURES / f"{name}.sv").read_text(encoding="utf-8")
        for k, bits in re.findall(r"localparam logic \[0:15\] (\w) = 16'b([01_]+);", self.text):
            setattr(self, k.lower(), self.sig(bits.replace("_", "")))

    @staticmethod
    def sig(b: str) -> Bool:
        assert len(b) == N, b
        return lambda t: t < N and b[t] == "1"

    def want(self, counter: str) -> int:
        return int(re.search(rf"`CHECK\({counter}, (\d+)\)", self.text).group(1))

    def prop(self, counter: str) -> str:
        """计数器 counter 数的是哪条断言：取“@(posedge clk) …”到“else counter++”或“counter++”之间的文字"""
        m = re.search(rf"@\(posedge clk\) *(.*?)\)\s*(?:else )?{counter}\+\+", self.text)
        return m.group(1) if m else "（见文件）"


def rose(f: Bool) -> Bool: return lambda t: f(t) and t > 0 and not f(t - 1)
def fell(f: Bool) -> Bool: return lambda t: t > 0 and not f(t) and f(t - 1)
def neg(f: Bool) -> Bool: return lambda t: not f(t)


LOG: list[str] | None = [] if "--explain" in sys.argv else None
def imp(a, c, gap=0, **k): return implies(a, c, N, gap, log=LOG, **k)                  # （失败几次，成立几次）
def hit(s, every=0): return covers(s, N)[every], N - covers(s, N)[0]                    # （命中几次，没命中几次）


def until(r: Bool, k: Bool):                 # r 一直到 k 出现的前一拍
    return Or(B(k), Cat(Rep(B(lambda t: r(t) and not k(t)), 1), 1, 1, B(k)))


def past(n: int):                            # a_past.sv 的 d：0 1 2 3 9 10 11 …，在第 4 拍跳了一下
    d = [t if t < 4 else t + 5 for t in range(N)]
    return imp(B(lambda t: t >= n), B(lambda t: d[t] == d[t - n] + n))


# （文件, 计数器, 按参考模型算）
CASES = [
    ("a_overlap", "fails", lambda f: imp(B(f.a), B(f.b))),
    ("a_nonoverlap", "fails", lambda f: imp(B(f.a), B(f.b), 1)),
    ("a_not", "fails", lambda f: imp(B(true), Cat(B(f.a), 1, 1, B(f.b)), negate=True)),
    ("a_not3", "fails", lambda f: imp(B(true), Cat(B(f.a), 1, 1, Cat(B(f.b), 1, 1, B(f.c))), negate=True)),
    ("a_delay", "fails", lambda f: imp(B(f.a), Wait(2, 2, B(f.b)))),
    ("a_delay", "hits", lambda f: hit(Cat(B(f.a), 3, 3, B(f.b)))),
    ("a_delay_range", "fails", lambda f: imp(B(f.a), Wait(1, 3, B(f.b)))),
    ("a_delay_range", "hits", lambda f: hit(Cat(B(f.a), 1, INF, B(f.b)))),
    ("a_repeat", "fails", lambda f: imp(B(rose(f.a)), rep(B(f.a), 3, 3))),
    ("a_repeat_range", "fails", lambda f: imp(B(rose(f.a)), Cat(rep(B(f.a), 2, 3), 1, 1, B(neg(f.a))))),
    ("a_goto", "fails", lambda f: imp(Cat(B(f.s), 1, 1, goto(f.b, 2)), B(f.d), 1)),
    ("a_goto_cons", "fails", lambda f: imp(B(f.s), Cat(goto(f.b, 2), 1, 1, B(f.d)), 1)),
    ("a_nonconsec", "fails", lambda f: imp(B(f.s), Cat(nonconsec(f.b, 2), 1, 1, B(f.d)), 1)),
    ("a_throughout", "fails", lambda f: imp(B(rose(f.r)), throughout(f.r, goto(f.k, 1)))),
    ("a_throughout_delay", "fails", lambda f: imp(B(f.a), throughout(f.b, Wait(3, 3, B(f.c))))),
    ("a_within", "fails", lambda f: imp(B(f.s), within(Cat(B(f.x), 1, 1, B(f.y)), rep(B(true), 5, 5)))),
    ("a_intersect", "fails", lambda f: imp(B(f.s), Intersect(Cat(rep(B(f.a), 1, 5), 1, 1, B(f.b)), Cat(B(true), 3, 3, B(true))))),
    ("a_and", "fails", lambda f: imp(B(f.s), And(Wait(1, 1, B(f.x)), Wait(3, 3, B(f.y))))),
    ("a_and_or_one", "f1", lambda f: imp(B(f.a), Or(B(f.b), B(f.c)), 1)),
    ("a_and_or_one", "f2", lambda f: imp(B(f.a), And(B(f.b), B(f.c)), 1)),
    ("a_or", "fails", lambda f: imp(B(f.s), Or(Wait(1, 1, B(f.x)), Wait(3, 3, B(f.y))))),
    ("a_first_match", "fails", lambda f: imp(First(frozenset({Cat(B(f.a), 1, 3, B(f.b))})), B(f.c))),
    ("a_multi_match", "fails", lambda f: imp(Cat(B(f.a), 1, 3, B(f.b)), B(f.c))),
    ("a_cover_seq", "np", lambda f: hit(Cat(B(f.a), 1, 2, B(f.b)))),
    ("a_cover_seq", "ns", lambda f: hit(Cat(B(f.a), 1, 2, B(f.b)), every=1)),
    ("a_sampled", "r", lambda f: hit(B(rose(f.x)))),
    ("a_sampled", "f", lambda f: hit(B(fell(f.x)))),
    ("a_sampled", "c", lambda f: hit(B(lambda t: t > 0 and f.x(t) != f.x(t - 1)))),
    ("a_sampled", "s", lambda f: hit(B(lambda t: t > 0 and f.x(t) == f.x(t - 1)))),
    ("a_past", "f1", lambda f: past(1)),
    ("a_past", "f2", lambda f: past(2)),
    ("a_named", "fails", lambda f: imp(B(rose(f.a)), Wait(1, 3, B(f.b)))),
    ("a_named_typed", "fails", lambda f: imp(B(rose(f.a)), Wait(1, 3, B(f.b)))),
    ("a_until", "f1", lambda f: imp(B(rose(f.r)), until(f.r, f.k))),
    ("a_until", "f2", lambda f: imp(B(rose(f.r)), Cat(Rep(B(f.r), 1), 0, 0, B(f.k)))),              # until_with：k 那一拍 r 也要在
    ("a_eventually", "fails", lambda f: imp(B(f.a), Wait(1, 4, B(f.b)))),
]


def main() -> int:
    bad = 0
    for name, counter, model in CASES:
        f = File(name)
        (got, other), want = model(f), f.want(counter)
        note = "" if got and other else "   ← 只有一种结果，这个探针不可能失败"
        bad += got != want or bool(note)
        print(f"{'ok  ' if got == want and not note else 'DIFF'} {name:<19}{f.prop(counter):<48} 参考模型 {got:>2}（另有 {other:>2} 次相反）  期望值 {want:>2}{note}")
        if LOG:
            print("\n".join(LOG))
            LOG.clear()
    print(f"PASS  {len(CASES)} 个期望值都和参考模型一致" if not bad else f"FAIL  {bad} 处不一致")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
