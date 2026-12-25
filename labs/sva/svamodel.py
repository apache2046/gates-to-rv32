"""并发断言的参考模型：读一条性质和几串 0 / 1，说出每个周期起头的那次检查是什么结论。

    python3 -B svamodel.py "a |-> ##[1:3] b" a=0100100 b=0001000

它和任何仿真器都无关，照 IEEE 1800 里序列和性质的定义写成。结论有四种：
    成立 · 失败（同时给出是第几个周期失败的） · 空洞（前件不成立，什么也没查） · 没有结论（波形放完了还在等）

做法：一段序列从某个周期开始匹配，每走一个周期回答两件事：这个周期匹配完了吗？还剩哪些“后续”要从下一个周期接着匹配？
后续一个都不剩而又从来没有匹配完过，就是失败。

支持：! && || ( ) 1 0，$rose $fell $stable $changed $past(x[, n])，##n ##[m:n] ##[m:$]，[*n] [*m:n] [->n]，
      throughout  first_match  or  and  intersect，|-> |=> not until until_with
"""
from __future__ import annotations

import re
import sys

INF = 10**9
TOKEN = re.compile(r"\s*(?:(\$rose|\$fell|\$stable|\$changed|\$past)|(\|->|\|=>|##|&&|\|\||\[\*|\[->|[!()\[\],:$])|(\d+'b[01]+|\d+)|([A-Za-z_]\w*))")
RESERVED = {"or", "and", "not", "until", "until_with", "throughout", "intersect", "first_match"}


def tokenize(s: str) -> list[str]:
    s, out, i = s.strip(), [], 0
    while i < len(s):
        m = TOKEN.match(s, i)
        if not m:
            raise SyntaxError(f"认不出这里：{s[i:]}")
        out.append(m.group(m.lastindex))
        i = m.end()
        while i < len(s) and s[i].isspace():
            i += 1
    return out


class S:
    """一段序列。k 是种类：bool 一个条件、wait 等几个周期、cat 前后相接、or / and / intersect、rep 重复不限次数、first 只认第一次匹配"""
    __slots__ = ("k", "a", "b", "lo", "hi")

    def __init__(self, k, a=None, b=None, lo=0, hi=0):
        self.k, self.a, self.b, self.lo, self.hi = k, a, b, lo, hi

    def key(self):
        return (self.k, self.a, self.b, self.lo, self.hi)

    def __eq__(self, other):
        return isinstance(other, S) and self.key() == other.key()

    def __hash__(self):
        return hash(self.key())

    def step(self, ev, t):
        """走一个周期：返回（这个周期匹配完了吗，从下一个周期接着匹配的后续集合）"""
        if self.k == "bool":
            return ev(self.a, t), frozenset()
        if self.k == "wait":                              # 等 lo – hi 个周期，然后开始 a
            done, rest = self.a.step(ev, t) if self.lo == 0 else (False, frozenset())
            if self.hi > 0:
                rest |= {S("wait", self.a, None, max(0, self.lo - 1), self.hi if self.hi >= INF else self.hi - 1)}
            return done, rest
        if self.k == "cat":                               # a ##[lo:hi] b
            da, ra = self.a.step(ev, t)
            done, rest = False, frozenset(S("cat", r, self.b, self.lo, self.hi) for r in ra)
            if da:
                if self.lo == 0:
                    done, rb = self.b.step(ev, t)
                    rest |= rb
                if self.hi > 0:
                    rest |= {S("wait", self.b, None, max(1, self.lo) - 1, self.hi if self.hi >= INF else self.hi - 1)}
            return done, rest
        if self.k == "or":
            (da, ra), (db, rb) = self.a.step(ev, t), self.b.step(ev, t)
            return da or db, ra | rb
        if self.k == "and":                               # 两边都要匹配完，None 表示那一边已经完了
            da, ra = (True, frozenset()) if self.a is None else self.a.step(ev, t)
            db, rb = (True, frozenset()) if self.b is None else self.b.step(ev, t)
            rest = {S("and", x, y) for x in ra for y in rb}
            if da:
                rest |= {S("and", None, y) for y in rb}
            if db:
                rest |= {S("and", x, None) for x in ra}
            return da and db, frozenset(rest)
        if self.k == "intersect":                         # 同时开始，同时结束
            (da, ra), (db, rb) = self.a.step(ev, t), self.b.step(ev, t)
            return da and db, frozenset(S("intersect", x, y) for x in ra for y in rb)
        if self.k == "rep":                               # a[*lo:$]
            d, r = self.a.step(ev, t)
            again = S("rep", self.a, None, max(1, self.lo - 1))
            rest = frozenset(S("cat", x, again, 1, 1) for x in r) | (r if self.lo <= 1 else frozenset())
            return d and self.lo <= 1, rest | ({again} if d else frozenset())
        res = [s.step(ev, t) for s in self.a]             # first
        if any(d for d, _ in res):
            return True, frozenset()
        rest = frozenset().union(*[r for _, r in res])
        return False, frozenset({S("first", rest)}) if rest else frozenset()


def repeat(s: S, lo: int, hi: int) -> S:
    if hi >= INF:
        return S("rep", s, None, lo)
    out = None
    for n in range(lo, hi + 1):
        one = s
        for _ in range(n - 1):
            one = S("cat", one, s, 1, 1)
        out = one if out is None else S("or", out, one)
    return out


def goto(cond, n: int) -> S:
    """cond[->n]：第 n 次出现的那个周期"""
    yes = S("bool", cond)
    one = S("or", yes, S("cat", S("rep", S("bool", ("!", cond)), None, 1), yes, 1, 1))
    out = one
    for _ in range(n - 1):
        out = S("cat", out, one, 1, 1)
    return out


class Parser:
    def __init__(self, text: str):
        self.t, self.i = tokenize(text), 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def eat(self, want=None):
        v = self.peek()
        if v is None or want is not None and v != want:
            raise SyntaxError(f"这里应当是 {want or '更多内容'}，却是 {v or '（没有了）'}")
        self.i += 1
        return v

    def prop(self):
        if self.peek() == "not":
            self.eat()
            return ("not", self.prop())
        s = self.seq()
        op = self.peek()
        if op in ("|->", "|=>"):
            self.eat()
            return ("imp", s, 0 if op == "|->" else 1, self.prop())
        if op in ("until", "until_with"):
            self.eat()
            return (op, s, self.seq())
        return ("seq", s)

    def seq(self, level=0):
        """从低到高：or、and、intersect、throughout、## 和重复"""
        ops = ("or", "and", "intersect")
        if level < 3:
            s = self.seq(level + 1)
            while self.peek() == ops[level]:
                self.eat()
                s = S(ops[level], s, self.seq(level + 1))
            return s
        s = self.chain()
        if self.peek() == "throughout":
            self.eat()
            r = self.seq(3)
            if s.k != "bool":
                raise SyntaxError("throughout 左边只能是一个条件")
            return S("intersect", S("rep", s, None, 1), r)
        return s

    def span(self):
        """已经吃掉左括号：n]  m:n]  m:$]"""
        lo = int(self.eat())
        hi = lo
        if self.peek() == ":":
            self.eat()
            v = self.eat()
            hi = INF if v == "$" else int(v)
        self.eat("]")
        return lo, hi

    def delay(self):
        self.eat("##")
        if self.peek() == "[":
            self.eat()
            return self.span()
        n = int(self.eat())
        return n, n

    def chain(self):
        if self.peek() == "##":
            lo, hi = self.delay()
            s = S("wait", self.piece(), None, lo, hi)
        else:
            s = self.piece()
        while self.peek() == "##":
            lo, hi = self.delay()
            s = S("cat", s, self.piece(), lo, hi)
        return s

    def piece(self):
        if self.peek() == "first_match":
            self.eat()
            self.eat("(")
            s = S("first", frozenset({self.seq()}))
            self.eat(")")
        else:
            save = self.i
            try:
                s = S("bool", self.cond("||"))
            except SyntaxError:                           # 括号里不是一个条件，那就是一段序列
                self.i = save
                self.eat("(")
                s = self.seq()
                self.eat(")")
        while self.peek() in ("[*", "[->"):
            op = self.eat()
            lo, hi = self.span()
            if op == "[*":
                s = repeat(s, lo, hi)
            elif s.k == "bool":
                s = goto(s.a, lo)
            else:
                raise SyntaxError("[->n] 左边只能是一个条件")
        return s

    def cond(self, op):
        """条件：|| 最低，&& 其次，! 最高"""
        lower = (lambda: self.cond("&&")) if op == "||" else self.atom
        x = lower()
        while self.peek() == op:
            self.eat()
            x = (op, x, lower())
        return x

    def atom(self):
        v = self.eat()
        if v == "!":
            return ("!", self.atom())
        if v == "(":
            x = self.cond("||")
            self.eat(")")
            return x
        if v[0] == "$" and len(v) > 1:
            self.eat("(")
            x, n = self.cond("||"), 1
            if self.peek() == ",":
                self.eat()
                n = int(self.eat())
            self.eat(")")
            return (v, x, n)
        if v in ("1", "0", "1'b1", "1'b0"):
            return ("const", v.endswith("1"))
        if re.fullmatch(r"[A-Za-z_]\w*", v) and v not in RESERVED:
            return ("sig", v)
        raise SyntaxError(f"这里应当是一个条件，却是 {v}")


def sampler(trace: dict[str, str]):
    """返回 ev(条件, 周期)。波形开始之前的值都当作 0。"""
    def ev(e, t):
        k = e[0]
        if k == "sig":
            return t >= 0 and trace[e[1]][t] == "1"
        if k == "const":
            return e[1]
        if k == "!":
            return not ev(e[1], t)
        if k == "&&":
            return ev(e[1], t) and ev(e[2], t)
        if k == "||":
            return ev(e[1], t) or ev(e[2], t)
        now, was = ev(e[1], t), t >= e[2] and ev(e[1], t - e[2])
        return {"$rose": now and not was, "$fell": was and not now, "$stable": now == was, "$changed": now != was, "$past": was}[k]
    return ev


class Prop:
    def __init__(self, text: str):
        p = Parser(text)
        self.p = p.prop()
        if p.peek() is not None:
            raise SyntaxError(f"“{p.peek()}”之前就该结束了")

    def run(self, trace: dict[str, str]) -> list[tuple[str, int | None]]:
        """每个周期起头的那次检查：（pass / fail / vac / pend，在第几个周期知道的）"""
        n, ev = len(next(iter(trace.values()))), sampler(trace)

        def matches(s, t0):
            cur, ends = {s}, []
            for t in range(t0, n):
                res = [x.step(ev, t) for x in cur]
                if any(d for d, _ in res):
                    ends.append(t)
                cur = set().union(*[r for _, r in res])
                if not cur:
                    return ends, t
            return ends, None

        def check(p, t0):
            if t0 >= n:
                return "pend", None
            if p[0] == "seq":
                ends, dead = matches(p[1], t0)
                return ("pass", ends[0]) if ends else ("fail", dead) if dead is not None else ("pend", None)
            if p[0] == "not":
                v, t = check(p[1], t0)
                return {"pass": "fail", "vac": "fail", "fail": "pass", "pend": "pend"}[v], t
            if p[0] == "imp":                             # 前件有几个匹配，就查几次后件
                ends, dead = matches(p[1], t0)
                if not ends:
                    return ("vac", dead) if dead is not None else ("pend", None)
                res = [check(p[3], e + p[2]) for e in ends]
                bad = [t for v, t in res if v == "fail"]
                if bad:
                    return "fail", min(bad)
                if dead is None or any(v == "pend" for v, _ in res):
                    return "pend", None
                return "pass", max(t for _, t in res)
            for t in range(t0, n):                        # until、until_with
                a, b = p[1].step(ev, t)[0], p[2].step(ev, t)[0]
                if p[0] == "until" and b:
                    return "pass", t
                if not a:
                    return "fail", t
                if b:
                    return "pass", t
            return "pend", None
        return [check(self.p, t) for t in range(n)]


if __name__ == "__main__":
    waves = dict(x.split("=") for x in sys.argv[2:])
    for start, (verdict, when) in enumerate(Prop(sys.argv[1]).run(waves)):
        if verdict != "vac":
            print(f"第 {start} 个周期起头：" + {"pass": f"第 {when} 个周期成立", "fail": f"第 {when} 个周期失败", "pend": "到最后还没有结论"}[verdict])
