"""证明乘法器没有算错：SAT 求解器做不到的事，用初中代数做。

等价性检查把两个电路拆成与门去比。加法器这样比一两秒就完；两个结构不同的 32 位乘法器，比到明天也没有结果。换一个角度：

  一  一根线只取 0 和 1，当成一个数。一个单元就是一个多项式：与门 y = a·b，反相器 y = 1 − a，与非门 y = 1 − a·b。
  二  全加器最听话：COUT 的两倍加上 SUM，恰好等于三个输入之和，一次式，没有乘积项。
  三  从乘法器的压缩结果 Σ 2^列 · 线 出发，从后往前把每根线换成它的单元的多项式。碰到全加器，2·COUT + SUM 整个换成 A + B + CIN。
      一直换到只剩输入，应当恰好是 a·b 的多项式。0/1 变量的多项式写法是唯一的，所以“系数全都相同”就是证明，不是抽查。
  四  最后那个 64 位加法器没有这种好性质，但它正好是 SAT 的拿手戏：单独剪下来，证明它等于 +。

    ok, 说明 = prove(m)        m 是 mult.multiplier 给的网表（带着 m["cut"]：压缩完剩下哪几根线）
    resized(m, 调过的)          调过大小号、插过缓冲器的那一份，和证明过的是不是同一个电路
"""
from __future__ import annotations

import hashlib
import itertools
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
from power import truth  # noqa: E402

W = 64
MOD = 1 << W
_poly: dict[str, list[dict]] = {}


def cell_poly(short: str) -> list[dict]:
    """一个单元的每个输出写成输入的多项式：{输入编号的集合: 系数}。从真值表一格一格减出来（莫比乌斯变换）。"""
    if short not in _poly:
        n, out = len(C.INS[short]), []
        for t in truth(short):
            f = [t >> v & 1 for v in range(1 << n)]
            for i in range(n):
                for v in range(1 << n):
                    if v >> i & 1:
                        f[v] -= f[v ^ 1 << i]
            out.append({frozenset(i for i in range(n) if v >> i & 1): x for v, x in enumerate(f) if x})
        _poly[short] = out
    return _poly[short]


def order(m: dict) -> list[str]:
    """单元从输入往输出排。"""
    drv = {c["connections"][q][0]: i for i, c in m["cells"].items() for q in C.OUTS[C.INFO[c["type"]]["short"]] if c["connections"].get(q)}
    out, seen = [], set()
    for start in m["cells"]:
        todo = [(start, False)]
        while todo:
            i, done = todo.pop()
            if done:
                out.append(i)
            elif i not in seen:
                seen.add(i)
                c = m["cells"][i]
                todo.append((i, True))
                todo += [(drv[b], False) for q in C.INS[C.INFO[c["type"]]["short"]] for b in c["connections"][q] if b in drv]
    return out


def rewrite(m: dict, poly: dict) -> tuple[dict, str | None]:
    """poly：{线的集合: 系数}。从后往前把线换成单元的多项式，直到只剩输入。返回（多项式，哪里换不下去）。"""
    use: dict = {}                                                      # 每根线出现在哪几项里
    for k in poly:
        for b in k:
            use.setdefault(b, set()).add(k)

    def add(k, x):
        x = (poly.get(k, 0) + x) % MOD
        if x:
            if k not in poly:
                for b in k:
                    use.setdefault(b, set()).add(k)
            poly[k] = x
        elif k in poly:
            del poly[k]
            for b in k:
                use[b].discard(k)

    for i in reversed(order(m)):
        c = m["cells"][i]
        s, k = C.INFO[c["type"]]["short"], c["connections"]
        ins, outs = [k[q][0] for q in C.INS[s]], [k.get(q, [None])[0] for q in C.OUTS[s]]
        if C.INFO[c["type"]]["base"] in ("fa", "ha"):
            co, su = outs
            tc, ts = use.get(co, set()), use.get(su, set())
            if not tc and not ts:
                continue
            x = poly.get(frozenset([su]), 0)
            if tc - {frozenset([co])} or ts - {frozenset([su])} or poly.get(frozenset([co]), 0) != 2 * x % MOD:
                return poly, f"{s} {i} 的进位和本位，权不是二比一"
            for b in (co, su):
                if frozenset([b]) in poly:
                    add(frozenset([b]), -poly[frozenset([b])])
            for b in ins:
                add(frozenset([b]) if b not in ("0", "1") else frozenset(), x if b != "0" else 0)
            continue
        for b, p in zip(outs, cell_poly(s)):
            for t in list(use.get(b, ())):
                x, rest = poly[t], t - {b}
                add(t, -x)
                for mono, y in p.items():
                    w = {ins[q] for q in mono}
                    if "0" in w:
                        continue
                    add(rest | (w - {"1"}), x * y)
        if len(poly) > 200_000:
            return poly, "式子太长了，结构不对"
    return {k: v for k, v in poly.items() if v}, None


def wanted(m: dict) -> dict:
    """积的多项式：Σ ±2^(i+j) a_i b_j，最高位的权在有符号时是负的。x·(1 − 2s) 写成 x − 2sx。"""
    a, b, (sa,), (sb,) = (m["ports"][k]["bits"] for k in ("a", "b", "sa", "sb"))
    n, out = len(a), {}
    one = lambda bits, s, i: {frozenset([bits[i]]): 1 << i, **({frozenset([bits[i], s]): -(2 << i)} if i == n - 1 else {})}
    for i in range(n):
        for j in range(n):
            for u, x in one(a, sa, i).items():
                for v, y in one(b, sb, j).items():
                    out[u | v] = (out.get(u | v, 0) + x * y) % MOD
    return {k: v for k, v in out.items() if v}


def adder_part(m: dict) -> dict:
    """从 cut 到输出的那一段，单独成一份网表：端口 x、y（剪开的两排线）和 p。"""
    x, y = [r[0] for r in m["cut"]], [r[1] if len(r) > 1 else "0" for r in m["cut"]]
    top = max(b for c in m["cells"].values() for (b,) in c["connections"].values() if isinstance(b, int)) + 1
    fake = [b if b != "0" else top + i for i, b in enumerate(y)]
    stop = set(x) | set(y)
    need, todo, drv = {}, list(m["ports"]["p"]["bits"]), {c["connections"][q][0]: i for i, c in m["cells"].items() for q in C.OUTS[C.INFO[c["type"]]["short"]] if c["connections"].get(q)}
    while todo:
        b = todo.pop()
        if b in stop or b not in drv or drv[b] in need:
            continue
        need[drv[b]] = c = m["cells"][drv[b]]
        todo += [c["connections"][q][0] for q in C.INS[C.INFO[c["type"]]["short"]]]
    ports = {"x": {"direction": "input", "bits": x}, "y": {"direction": "input", "bits": fake}, "p": {"direction": "output", "bits": list(m["ports"]["p"]["bits"])}}
    return {"attributes": {"top": "1"}, "top": "finaladd", "ports": ports, "cells": need, "netnames": {k: {"bits": p["bits"], "hide_name": 0} for k, p in ports.items()}}


def prove(m: dict, flipped: bool = False) -> tuple[bool, str]:
    """flipped：压缩的结果是反码，最后一级把 −1 − 积 反回来（mult.py 的 plain）。"""
    if bad := C.faults(m):
        return False, bad[0]
    cut = m["cut"]
    poly: dict = {}
    for i, r in enumerate(cut):
        for b in r:
            k = frozenset([b]) if b != "1" else frozenset()
            if b != "0":
                poly[k] = (poly.get(k, 0) + (1 << i)) % MOD
    got, bad = rewrite(m, poly)
    if bad:
        return False, bad
    want = wanted(m)
    if flipped:                                                         # 压缩的结果应当是 −1 − 积
        want = {k: -v % MOD for k, v in want.items()}
        want[frozenset()] = MOD - 1
    if got != want:
        name = {b: f"{k}[{i}]" if len(p["bits"]) > 1 else k for k, p in m["ports"].items() if p["direction"] == "input" for i, b in enumerate(p["bits"])}
        k = min((k for k in {*got, *want} if got.get(k, 0) != want.get(k, 0)), key=lambda k: (len(k), sorted(name.get(b, str(b)) for b in k)))
        say = " · ".join(sorted(name.get(b, f"线 {b}") for b in k)) or "常数项"
        return False, f"多项式对不上：{say} 的系数应当是 {want.get(k, 0):#x}，网表给出 {got.get(k, 0):#x}"
    single = sum(len(r) < 2 for r in cut)                               # 最右边这么多列只剩一位，y 在那里是 0
    ok, msg = J.prove(adder_part(m), str((HERE / "rtl/finaladd.sv").relative_to(C.ROOT)), "finaladd", params={"S": single, "FLIP": int(flipped)})
    return ok, f"{len(want):,} 项的系数全都相同；最后的加法器：{msg}"


def _same_pins(short: str) -> list[tuple[int, ...]]:
    """单元的输入怎样重排，功能不变：把真值表的行跟着重排，还和原来一样的就算。"""
    n, tables = len(C.INS[short]), truth(short)
    move = lambda v, o: sum((v >> o[k] & 1) << k for k in range(n))                 # noqa: E731
    return [o for o in itertools.permutations(range(n)) if all((x >> move(v, o) & 1) == (x >> v & 1) for x in tables for v in range(1 << n))]


def resized(before: dict, after: dict) -> str | None:
    """调大小号只许换大小、对调等价的脚、加减缓冲器。从输入一路往后，两份网表的每个门都对得上，就返回 None。

    做法：给每根线算一个指纹。输入的指纹是名字，缓冲器的输出和输入同一个指纹，别的门是（种类，各只脚的指纹）；
    等价的脚怎么接都算一样，取所有重排里最小的。两份网表的输出指纹相同，功能就相同。
    """
    pins: dict[str, list] = {}

    def prints(m: dict) -> dict:
        if bad := C.faults(m):
            raise ValueError(bad[0])
        mark = {b: f"{k}[{i}]" for k, p in m["ports"].items() if p["direction"] == "input" for i, b in enumerate(p["bits"])}
        mark.update({x: x for x in ("0", "1")})
        for i in order(m):
            info, k = C.INFO[m["cells"][i]["type"]], m["cells"][i]["connections"]
            short, base = info["short"], info["base"].replace("clk", "")
            got = [mark[k[q][0]] for q in C.INS[short]]
            outs = [q["name"] for q in info["pins"] if q["direction"] == "output" and k.get(q["name"])]
            if base == "buf":
                mark[k[outs[0]][0]] = got[0]
                continue
            if short not in pins:
                pins[short] = _same_pins(short)
            low = min(tuple(got[x] for x in o) for o in pins[short])
            for q in outs:
                mark[k[q][0]] = hashlib.sha256(repr((base, q, low)).encode()).hexdigest()
        return {f"{k}[{i}]": mark[b] for k, p in m["ports"].items() if p["direction"] == "output" for i, b in enumerate(p["bits"])}

    try:
        a, b = prints(before), prints(after)
    except (ValueError, KeyError) as e:
        return f"网表有错：{e}"
    odd = sorted({*a, *b} - {k for k in a if b.get(k) == a[k]})
    return f"{len(odd)} 个输出对不上，例如 {odd[0]}" if odd else None


def planted(m: dict) -> list[tuple[str, dict]]:
    """四种故意弄错的网表：每一种都是手工搭压缩树时真会犯的错。"""
    import copy
    import random
    r, out = random.Random(5), []
    fa = [x for x in m["cells"] if x.startswith("fa")]
    for k in range(4):
        w, i = copy.deepcopy(m), r.choice(fa)
        c = w["cells"][i]["connections"]
        if k == 0:
            c["COUT"], c["SUM"] = c["SUM"], c["COUT"]
            what = f"{i} 的进位和和对调"
        elif k == 1:
            c["A"], what = c["B"], f"{i} 的 A 接到了 B 的线上"
        elif k == 2:
            j = r.choice([x for x in fa if x != i])
            d = w["cells"][j]["connections"]
            c["A"], d["A"], what = d["A"], c["A"], f"{i} 和 {j} 的 A 互换"
        else:
            i = r.choice([x for x in m["cells"] if x.startswith("pp")])
            w["cells"][i]["type"] = w["cells"][i]["type"].replace("nand2_1", "nor2_1").replace("o22ai_1", "a22oi_1")
            what = f"部分积 {i} 换错了门"
        out.append((what, w))
    return out


if __name__ == "__main__":
    import time

    import mult
    import prefix
    bad = 0
    for kind, name in (("plain", "每一位都做部分积"), ("booth", "Booth 编码")):
        m = mult.multiplier(kind, prefix.named("sk2", 56), single=8)
        n, t = C.count(m), time.time()
        ok, say = prove(m, kind == "plain")
        bad += not ok
        print(f"{name}：{len(m['cells'])} 个单元（全加器 {n.get('fa_1', 0)}，半加器 {n.get('ha_1', 0)}），{C.area(m):,.0f} µm²，{J.timing(m):.0f} ps")
        print(f"  {'PASS' if ok else 'FAIL'}  {say}")
        for what, w in planted(m):
            ok, say = prove(w, kind == "plain")
            bad += ok
            print(f"  {'FAIL  没有发现' if ok else 'ok    发现了'}：{what}。{say[:90]}")
    sys.exit(bool(bad))
