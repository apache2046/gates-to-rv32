#!/usr/bin/env python3
"""几个单元拼起来的小电路：多大、多快、对不对。电路写成一行文字，一个单元一句：

    python3 mini.py 'n = nand2_1(a, b); y = inv_1(n)'
    python3 mini.py --load 10 --slew 0.05 'p = xor2_1(a, b); s = xor2_1(p, c)' 's = xor3_1(a, b, c)'

括号里照单元的输入引脚次序写（python3 mini.py --pins mux2_1 会列出来）；输出多于一个的单元，左边写几个名字：
    co, s = fa_1(a, b, ci)
没有用的那个输出写成 -。
没有人用的结果就是电路的输出。同时给几个电路时，会检查它们的功能是不是一样。

快慢的算法和时序分析一样：每一级查延迟表，输出的边沿有多缓传给下一级；每根线的负载是它接的引脚电容之和，输出再加 --load（fF）。
没有算连线。延迟取最慢的那条路，“快”“慢”两列是最快和最慢的那个输入。
"""
from __future__ import annotations

import re
import sys

from lib import arcs, column, inputs, load, look, outputs, sites, value

SLEW, LOAD = 0.05, 5.0            # ns、fF


def parse(text: str, L: dict) -> list[tuple[dict, list[str], list[str]]]:
    """[(单元, 输出接的线, 输入接的线)]，按给出的次序；一句里可以套着写，会自动拆开。"""
    out, fresh = [], [0]

    def split(s):
        parts, depth, cur = [], 0, ""
        for ch in s:
            if ch == "," and not depth:
                parts.append(cur)
                cur = ""
                continue
            depth += (ch == "(") - (ch == ")")
            cur += ch
        return [x.strip() for x in parts + [cur]]

    def term(s, names=None):
        m = re.fullmatch(r"(\w+)\s*\((.*)\)", s.strip(), re.S)
        if not m:
            return s.strip()
        if m[1] not in L:
            sys.exit(f"库里没有 {m[1]}")
        c, args = L[m[1]], [term(x) for x in split(m[2])]
        if len(args) != len(inputs(c)):
            sys.exit(f"{m[1]} 有 {len(inputs(c))} 个输入（{' '.join(inputs(c))}），这里给了 {len(args)} 个")
        if names is None:
            fresh[0] += 1
            names = [f"_{fresh[0]}"]
        out.append((c, names, args))
        return names[0]
    for one in re.split(r"[;\n]", text):
        if one.strip():
            left, _, right = one.partition("=")
            term(right, [x.strip() for x in left.split(",")])
    return out


class Mini:
    def __init__(self, text: str, L: dict | None = None):
        self.L = L or load()
        self.cells = parse(text, self.L)
        made = [w for _, ys, _ in self.cells for w in ys]
        used = [w for _, _, xs in self.cells for w in xs]
        self.ins = sorted({w for w in used if w not in made and w not in ("0", "1")})
        self.outs = [w for w in made if w not in used and w != "-"]

    def area(self) -> int:
        return sum(sites(c) for c, _, _ in self.cells)

    def truth(self) -> dict[str, int]:
        n = len(self.ins)
        mask = (1 << (1 << n)) - 1
        v = {"0": 0, "1": mask, **{w: column(i, n) for i, w in enumerate(self.ins)}}
        for c, ys, xs in self.cells:
            pins = {p: v[x] for p, x in zip(inputs(c), xs)}
            for y, w in zip(outputs(c), ys):
                v[w] = value(c["pins"][y]["function"], pins, mask)
        return {w: v[w] for w in self.outs}

    def caps(self, out_load: float) -> dict[str, float]:
        """每根线的负载，pF。"""
        cap = {w: 0.0 for _, ys, _ in self.cells for w in ys}
        for c, _, xs in self.cells:
            for p, x in zip(inputs(c), xs):
                cap[x] = cap.get(x, 0.0) + c["pins"][p]["cap"]
        for w in self.outs:
            cap[w] += out_load / 1000
        return cap

    def cin(self) -> dict[str, float]:
        cap = self.caps(0)
        return {w: 1000 * cap[w] for w in self.ins}

    def run(self, start: dict[str, float] | None = None, slew: float = SLEW, out_load: float = LOAD, only: str | None = None) -> dict[str, list]:
        """每根线：[(最晚到达, 边沿) 上升, 同样 下降]，ns。only：只有这个输入在变。"""
        cap = self.caps(out_load)
        at: dict = {w: [((start or {}).get(w, 0.0), slew)] * 2 for w in self.ins if only in (None, w)}
        for c, ys, xs in self.cells:
            for y, w in zip(outputs(c), ys):
                best = [None, None]
                for p, x in zip(inputs(c), xs):
                    if x not in at:
                        continue
                    for k in arcs(c, p, y):
                        for e, d, t in ((0, "cell_rise", "rise_transition"), (1, "cell_fall", "fall_transition")):
                            src = (e,) if k["sense"] == "positive_unate" else (1 - e,) if k["sense"] == "negative_unate" else (0, 1)
                            for q in src:
                                if at[x][q] is None or not k.get(d):
                                    continue
                                late, s = at[x][q][0] + look(k[d], at[x][q][1], cap[w]), look(k[t], at[x][q][1], cap[w])
                                best[e] = (late, s) if best[e] is None else (max(best[e][0], late), max(best[e][1], s))
                if any(best):
                    at[w] = best
        return at

    def delay(self, **kw) -> float:
        at = self.run(**kw)
        return 1000 * max(v[0] for w in self.outs if w in at for v in at[w] if v)

    def pins(self, **kw) -> dict[tuple[str, str], float]:
        """（输入, 输出）→ 最慢的延迟，ps。"""
        out = {}
        for a in self.ins:
            at = self.run(only=a, **kw)
            for w in self.outs:
                if w in at:
                    out[a, w] = 1000 * max(v[0] for v in at[w] if v)
        return out


def main(argv: list[str]) -> int:
    L = load()
    if argv[:1] == ["--pins"]:
        for n in argv[1:]:
            print(f"{n}：输入 {' '.join(inputs(L[n]))}，输出 {' '.join(outputs(L[n]))}")
        return 0
    kw = {"slew": SLEW, "out_load": LOAD}
    texts = []
    while argv:
        a = argv.pop(0)
        if a == "--load":
            kw["out_load"] = float(argv.pop(0))
        elif a == "--slew":
            kw["slew"] = float(argv.pop(0))
        else:
            texts.append(a)
    if not texts:
        print(__doc__)
        return 2
    ms = [Mini(t, L) for t in texts]
    print(f"输入的边沿 {1000 * kw['slew']:g} ps，每个输出带 {kw['out_load']:g} fF，没有算连线")
    print("面积（格）  单元  最慢 ps   哪条路                输入电容 fF")
    for m, t in zip(ms, texts):
        p = m.pins(**kw)
        (a, y), d = max(p.items(), key=lambda x: x[1])
        print(f"{m.area():>6}  {len(m.cells):>6}  {d:>7.0f}   {a + ' → ' + y:<20}  " + " ".join(f"{w} {c:.1f}" for w, c in m.cin().items()) + f"     {t}")
    if len(ms) > 1:
        ref = ms[0]
        # 输出的名字一样，就按名字比；名字不同，只要求功能凑得上
        same = all(m.ins == ref.ins and (m.truth() == ref.truth() if sorted(m.outs) == sorted(ref.outs) else sorted(m.truth().values()) == sorted(ref.truth().values())) for m in ms[1:])
        print("PASS  功能都一样" if same else "FAIL  功能不一样")
        return 0 if same else 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
