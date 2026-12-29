"""余数 0、1、2 用两根线表示，怎样编码最省？让程序把所有的编码试一遍。

    python3 coding.py bit [J]        “余数，再来一位”：r' = (2r + x) % 3。一位一位接成一条链
    python3 coding.py pair [J]       “两个余数合成一个”：r' = (高 + 低) % 3。搭成树
    python3 coding.py rtl            找到的链条和树写成 RTL，也交给工具去做
    python3 coding.py show           录下来的结果：每一步用什么编码、哪几个单元

两根线有四种样子，每一种可以表示 0、1、2，或者“从来不出现”；三个余数都要有人表示。两根线对调算同一种，一共 33 种。
前一级的编码和后一级的编码各挑一种，1089 对，每一对都让打磨程序从最笨的写法做起，看最小能到多少。
然后从头走到尾，每一步都可以换编码：动态规划挑出总和最小的一路。结果存进 data/coding.json。
"""
from __future__ import annotations

import concurrent.futures as cf
import itertools
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import pdks  # noqa: E402

FILE = HERE / "data/coding.json"
PLAIN = (0, 1, 2, 0)                                                   # x 的两位直接当一个数字：00 是 0，01 是 1，10 是 2，11 也是 0
LAST = (0, 1, 2, None)                                                 # 最后要交出去的样子
ALL = [c for c in itertools.product((0, 1, 2, None), repeat=4) if {0, 1, 2} <= set(c)]
CODES = [c for c in ALL if str(c) <= str((c[0], c[2], c[1], c[3]))]


def watcher(code: tuple) -> dict:
    """看输出的人：只分得出是哪个余数，分不出是哪一种写法；不该出现的写法一眼就认得出来。"""
    g = C.Net("see", y=("input", 2), o=("output", 3 if None in code else 2))
    a, b = g.y
    pick = {(3,): lambda: g.and2_0(a, b), (0,): lambda: g.nor2_1(a, b), (1,): lambda: g.nor2b_1(b, a), (2,): lambda: g.nor2b_1(a, b), (1, 2): lambda: g.xor2_1(a, b), (0, 3): lambda: g.xnor2_1(a, b),
            (1, 3): lambda: g.buf_1(a), (0, 2): lambda: g.inv_1(a), (2, 3): lambda: g.buf_1(b), (0, 1): lambda: g.inv_1(b)}
    for i, r in enumerate((1, 2, None)[:len(g.o)]):
        g.o[i] = pick[tuple(k for k in range(4) if code[k] == r)]()
    return g.module()


def value(kind: str, cin: tuple, k: int):
    """第 k 种输入时的正确余数；输入里有不该出现的写法，就返回 None。"""
    if kind == "bit":
        return None if cin[k & 3] is None else (2 * cin[k & 3] + (k >> 2)) % 3
    return None if None in (cin[k & 3], cin[k >> 2]) else (cin[k & 3] + cin[k >> 2]) % 3


def one(job: tuple) -> tuple:
    import decoder
    import polish as Q
    os.nice(5)
    kind, cin, cout, moves = job
    wide = 3 if kind == "bit" else 4
    best = None
    for seed in (1, 2):
        n = C.Net("step", a=("input", 2), b=("input", wide - 2), y=("output", 2))
        v = [*n.a, *n.b]
        inv = [n.inv_1(q) for q in v]
        rows: list[list] = [[], []]
        for k in range(1 << wide):
            r = value(kind, cin, k)
            for j in (0, 1):
                if r is not None and cout.index(r) >> j & 1:
                    rows[j].append((n.and3_1 if wide == 3 else n.and4_1)(*[q if k >> i & 1 else inv[i] for i, q in enumerate(v)]))
        for j in (0, 1):
            while len(rows[j]) > 1:
                rows[j].append(n.or2_0(rows[j].pop(0), rows[j].pop(0)))
        if not rows[0] or not rows[1]:
            return cin, cout, None
        n.y[0], n.y[1] = rows[0][0], rows[1][0]
        m, ghost = decoder.watched(n.module(), watcher(cout), {"y": "y"})
        legal = None if None not in cin else (lambda s: cin[s["a"]] is not None and (kind == "bit" or cin[s["b"]] is not None))
        r = decoder.clean(Q.whole(m, 0, 0.0, moves, seed, ghost=ghost, legal=legal, proof=False))
        full = (1 << (1 << wide)) - 1
        sig = [sum(1 << k for k in range(1 << wide) if k >> i & 1) for i in range(wide)]
        y = J.value(r, {"a": sig[:2], "b": sig[2:]}, full)["y"]
        for k in range(1 << wide):
            want = value(kind, cin, k)
            if want is not None and cout[(y[0] >> k & 1) | (y[1] >> k & 1) << 1] != want:
                raise RuntimeError(f"{kind} {cin} → {cout} 算错了")
        if best is None or (C.area(r), J.timing(r)) < best[:2]:
            best = (round(C.area(r), 2), round(J.timing(r)), text(r))
    return cin, cout, best


def text(m: dict) -> list[str]:
    """小网表写成几行字：n1 = nand2_1(a0, b0)。"""
    name = {b: f"{p}{i}" for p in ("a", "b") for i, b in enumerate(m["ports"][p]["bits"])}
    todo, out = dict(m["cells"]), []
    while todo:
        for i, c in list(todo.items()):
            s = pdks.short_of(C.PDK, c["type"])
            if all(c["connections"][q][0] in name for q in C.INS[s]):
                name[c["connections"][C.OUTS[s][0]][0]] = f"n{len(out) + 1}"
                out.append(f"n{len(out) + 1} = {s}({', '.join(name[c['connections'][q][0]] for q in C.INS[s])})")
                del todo[i]
    return out + [" ".join(name[b] for b in m["ports"]["y"]["bits"])]


def put(n: C.Net, lines: list[str], a, b) -> tuple:
    """把那几行字放进大网表。"""
    wire = {**{f"a{i}": w for i, w in enumerate(a)}, **{f"b{i}": w for i, w in enumerate(b)}}
    for x in lines[:-1]:
        y, cell, args = re.fullmatch(r"(\w+) = (\w+)\((.*)\)", x).groups()
        wire[y] = getattr(n, cell)(*[wire[q] for q in args.split(", ")])
    p, q = lines[-1].split()
    return wire[p], wire[q]


def walk(good: dict, times: list[int]) -> tuple[float, list]:
    """从 PLAIN 走到 LAST，第 i 步要用 times[i] 份：每一步挑哪种编码，总面积最小。"""
    cost = {PLAIN: (0.0, [])}
    for n in times:
        new = {}
        for (a, b), r in good.items():
            if a in cost:
                c = cost[a][0] + n * r[0]
                if b not in new or c < new[b][0]:
                    new[b] = (c, [*cost[a][1], [list(b), r[0], r[2]]])
        cost = new
    return cost[LAST]


def nets() -> dict[str, dict]:
    """照录下来的结果搭出整个电路：一条链，一棵树。"""
    d, out = json.loads(FILE.read_text(encoding="utf-8")), {}
    for kind in ("bit", "pair"):
        if kind not in d:
            continue
        n = C.Net("mod3", x=("input", 32), r=("output", 2))
        if kind == "bit":
            s = (n.x[30], n.x[31])
            for i, (_, _, lines) in enumerate(d[kind]["steps"]):
                s = put(n, lines, s, [n.x[29 - i]])
        else:
            line = [(n.x[2 * i], n.x[2 * i + 1]) for i in range(16)]
            for _, _, lines in d[kind]["steps"]:
                line = [put(n, lines, line[i], line[i + 1]) for i in range(0, len(line), 2)]
            s = line[0]
        n.r[0], n.r[1] = s
        out["chain" if kind == "bit" else "codetree"] = n.module()
    return out


def rtl() -> None:
    """把找到的链条和树写成 RTL：编码不变，用不用这几个单元由工具定。"""
    d = json.loads(FILE.read_text(encoding="utf-8"))
    info = {pdks.short_of(C.PDK, k): v for k, v in C.INFO.items()}
    for kind, name, say in (("bit", "chain", "余数再接一位，一位一位接成链条；每一步的编码是程序挑的"), ("pair", "codetree", "两个余数合成一个，搭成树；每一层的编码是程序挑的")):
        o, n = [], 0

        def step(lines: list[str], a: tuple, b: tuple) -> tuple:
            nonlocal n
            w = {**{f"a{i}": x for i, x in enumerate(a)}, **{f"b{i}": x for i, x in enumerate(b)}}
            for x in lines[:-1]:
                y, cell, args = re.fullmatch(r"(\w+) = (\w+)\((.*)\)", x).groups()
                pins = dict(zip(C.INS[cell], (w[q] for q in args.split(", "))))
                f = next(p["function"] for p in info[cell]["pins"] if p["direction"] == "output")
                w[y], n = f"n{n}", n + 1
                o.append(f"    wire {w[y]} = {re.sub('[A-Z][A-Z0-9_]*', lambda q: pins[q[0]], f).replace('!', '~')};")
            p, q = lines[-1].split()
            return w[p], w[q]

        code = lambda c: " ".join(f"{k >> 1}{k & 1}={'-' if v is None else v}" for k, v in enumerate(c))
        if kind == "bit":
            s = ("x[30]", "x[31]")
            for i, (c, _, lines) in enumerate(d[kind]["steps"]):
                s = step(lines, s, (f"x[{29 - i}]",))
                o[-1] += f"        // 到第 {29 - i} 位为止的余数：{{{s[1]}, {s[0]}}}，{code(c)}"
        else:
            row = [(f"x[{2 * i}]", f"x[{2 * i + 1}]") for i in range(16)]
            for c, _, lines in d[kind]["steps"]:
                o.append(f"    // {len(row)} 个数字合成 {len(row) // 2} 个，编码 {code(c)}")
                row = [step(lines, row[i], row[i + 1]) for i in range(0, len(row), 2)]
            s = row[0]
        text = [f"// 余数：{say}。由 coding.py 生成", "module mod3 (", "    input  logic [31:0] x,", "    output logic [1:0]  r", ");", *o, f"    assign r = {{{s[1]}, {s[0]}}};", "endmodule"]
        (HERE / f"rtl/mod3_{name}.sv").write_text("\n".join(text) + "\n", encoding="utf-8")


def main() -> int:
    a = sys.argv[1:]
    if a == ["rtl"]:
        rtl()
        return 0
    if a[:1] in (["bit"], ["pair"]):
        import polish as Q
        Q.binary(), Q.lib_file()
        jobs = [(a[0], p, q, 4000 if a[0] == "bit" else 12000) for p in CODES for q in CODES]
        with cf.ProcessPoolExecutor(int(a[1]) if len(a) > 1 else 2) as ex:
            good = {(p, q): r for p, q, r in ex.map(one, jobs, chunksize=8) if r}
        total, steps = walk(good, [1] * 30 if a[0] == "bit" else [8, 4, 2, 1])
        d = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
        same = min(r[0] for (p, q), r in good.items() if p == q)
        d[a[0]] = {"tried": len(good), "best": min(r[0] for r in good.values()), "same": same, "plain": good[PLAIN, PLAIN][0], "total": round(total, 2), "steps": steps}
        FILE.write_text(json.dumps(d, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
        a = ["show"]
    if a != ["show"]:
        sys.exit(__doc__)
    d, made = json.loads(FILE.read_text(encoding="utf-8")), nets()
    import mod3
    for kind, say, name in (("bit", "余数再接一位", "chain"), ("pair", "两个余数合成一个", "codetree")):
        if kind in d:
            r, m = d[kind], made[name]
            ok, why = mod3.all_inputs(m)
            print(f"{say}：{r['tried']} 对编码。前后都用顺手的编码 {r['plain']:.2f} µm²，前后同一种编码最小 {r['same']:.2f}，随便换最小 {r['best']:.2f}")
            print(f"    搭成整个电路：{len(m['cells'])} 个单元，{C.area(m):.0f} µm²，{J.timing(m):.0f} ps，{why}")
            code, _, lines = r["steps"][len(r["steps"]) // 2]
            print("    中间的一步：" + "；".join(lines[:-1]) + f"；输出 {lines[-1]}，编码 " + " ".join(f"{k >> 1}{k & 1}={'不用' if v is None else v}" for k, v in enumerate(code)))
            if not ok:
                return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
