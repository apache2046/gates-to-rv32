"""两件小东西：移位器和分支比较器，手工搭。

    shift32()                 端口 a、sh、left、arith、y，和 rtl/shift32.sv 一样
    branch(nodes)             端口 a、b、f3、cond，和 rtl/branch.sv 一样；nodes 是 16 项的前缀网络，每一项两位
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import prefix  # noqa: E402
import rival  # noqa: E402
from alu_hand import include, shifter  # noqa: E402
from cellnet import Net  # noqa: E402


def lt_by_bits() -> dict:
    """第一版的小于：每一位先算 g、p，再两两合并。大，但是放大以后最快。"""
    n = Net("lt32", a=("input", 32), b=("input", 32), lt=("output", 1))
    na = [n.inv_1(x) for x in n.a]
    part, low = [(n.nand2_1(na[i], n.b[i]), n.nor2_1(na[i], n.b[i])) for i in range(32)], True
    while len(part) > 1:
        out = []
        for k in range(0, len(part), 2):
            (g0, p0), (g1, p1) = part[k], part[k + 1]
            out.append(((n.o21ai_1 if low else n.a21oi_1)(p1, g0, g1), (n.nor2_1 if low else n.nand2_1)(p1, p0) if k else None))
        part, low = out, not low
    n.lt[0] = n.inv_1(part[0][0]) if low else part[0][0]
    n.drop_unused()
    return n.module()


def shift32(order=(4, 3, 2, 1, 0), merge: bool = False) -> dict:
    """merge：最后一排用同相的 o22a_1，把后面的 32 只反相器吃进去，一位省 1.25 µm²。这是从工具的网表里学来的。"""
    t = Net("shift32", a=("input", 32), sh=("input", 5), left=("input", 1), arith=("input", 1), y=("output", 32))
    left, right = t.buf_4(t.left[0], name="sl"), t.inv_4(t.left[0], name="sr")
    sel = [(t.buf_4(t.sh[k], name=f"s{k}"), t.inv_4(t.sh[k], name=f"sn{k}")) for k in range(5)]
    fill = t.nor2_1(t.nand2_1(t.arith[0], t.a[31]), t.left[0], name="fill")
    for i, w in enumerate(shifter(t, t.a, sel, fill, left, right, order)):
        t.y[i] = t.inv_1(w, name=f"y{i}")                               # 单独用的时候要正的结果；在 ALU 里，这个反相正好由最后的 a21oi 完成
    if merge:
        prefix.merge_inverters(t)
    return t.module()


def shift_spec(v: dict) -> dict:
    a, s = v["a"], v["sh"]
    return {"y": a << s if v["left"] else (a - (1 << 32) if v["arith"] and a >> 31 else a) >> s}


def less(t, a, b, nodes=None) -> tuple:
    """无符号的 a < b，位数是奇数。返回低有效的三根线：a < b 就是 !(top_n + h_n)；每一位都 a[i] <= b[i] 就是 !(top_n + all_n)。

    每一位的产生 g = !a · b，传播 p = !a + b。g 是 1 的时候 p 一定是 1，所以最高位的 p 可以从整个式子里提出来（Ling，1981）：
        小于 = p30 · ( (g30 + g29) + p29·p28·(g28 + g27) + p29·p28·p27·p26·(g26 + g25) + … )
    括号里每两位一组，第一级门就能一口气吃进两位：产生用 a22oi，传播用 o22ai。后面的树只剩一半的项。"""
    an, n = [t.inv_1(x, name=f"an{i}") for i, x in enumerate(a)], len(a)
    e_n = [t.nand2_1(an[0], b[0], name="e0")] + [t.a22oi_1(an[k], b[k], an[k - 1], b[k - 1], name=f"e{k}") for k in range(2, n, 2)]
    q_n = [None] + [t.o22ai_1(an[k - 1], b[k - 1], an[k - 2], b[k - 2], name=f"q{k}") for k in range(2, n, 2)]
    last = len(e_n) - 1
    c = prefix.Carry(t, e_n, q_n, nodes or prefix.named("bk", last + 1), allp=True)
    return c.get(last, 0), c.at("P", (last, 0), 0), t.nor2_1(an[-1], b[-1], name="top")


def branch(nodes=None, fast: bool = False) -> dict:
    """最高位不进树：有符号还是无符号只影响它一位，和三根线一起交给最后几个门。fast：最后几个门要最快的那份，反相器也不合并。"""
    t = Net("branch", a=("input", 32), b=("input", 32), f3=("input", 3), cond=("output", 1))
    h_n, all_n, top_n = less(t, t.a[:31], t.b[:31], nodes)
    tries = [(r, d) for r in (("speed", "A3", "D0", "D4", "OS") if fast else ("area", "A2", "DS")) for d in ((300,) if fast else (1000, 100_000))]
    end = min((rival.synth("branch_end", ["asic/hand/gate/rtl/branch_end.sv"], "branch_end", "", r, d) for r, d in tries), key=rival.J.timing if fast else rival.C.area)
    t.cond[0] = include(t, end, "end", h_n=[h_n], all_n=[all_n], top_n=[top_n], a=[t.a[31]], b=[t.b[31]], f3=t.f3)["cond"][0]
    t.drop_unused()
    if not fast:
        prefix.merge_inverters(t)
    return t.module()


def branch_spec(v: dict) -> dict:
    a, b, f = v["a"], v["b"], v["f3"]
    sg = lambda x: x - (1 << 32) if x >> 31 else x
    r = {0: a == b, 1: a != b, 4: sg(a) < sg(b), 5: sg(a) >= sg(b), 6: a < b}.get(f, a >= b)
    return {"cond": int(r)}
