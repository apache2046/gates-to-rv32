"""手工加法器：直接用库单元搭，返回 cellnet 的网表。

    m = ripple(32)                    一串库里的全加器
    m = ripple(32, "gates")           一串五个小门拼的全加器
    m = tree(prefix.named("bk", 32))  前缀网络，反相门一级高一级低地交替

    python3 adders.py steps           从课本上的画法开始，一次加一个主意，看面积和延迟怎样变
    python3 adders.py bk 8            随便搭一个：前缀网络的名字，最低几位用一串全加器；报面积、延迟，查功能，和 RTL 比
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import prefix  # noqa: E402
from cellnet import Net  # noqa: E402


def full(t, a, b, cn, name: str) -> tuple:
    """五个小门的全加器，22.52 µm²，进位进出都是低有效。返回（往左的进位, 和）。

    p = a ^ b。n = !(p · !c) 用了两次：和的异或要它，往左的进位 (a + b) · n 也要它。
    进位每过一位只经过 nand2 和 o21ai。"""
    p = t.a21oi_1(a, b, t.nor2_1(a, b, name=f"{name}_r"), name=f"{name}_p")
    n = t.nand2_1(p, cn, name=f"{name}_n")
    return t.o21ai_1(a, b, n, name=f"{name}_c"), t.o21ai_1(p, cn, n, name=f"{name}_s")


def chain(t, n: int, cell: str) -> tuple:
    """最低 n 位一位一位地加，写好 t.s。返回（进位, 极性）。"""
    a, b = t.a, t.b
    if cell == "fa":
        c, t.s[0] = t.ha_1(a[0], b[0], name="bit0")
        for i in range(1, n):
            c, t.s[i] = t.fa_1(a[i], b[i], c, name=f"bit{i}")
        return c, 1
    c, t.s[0] = t.nand2_1(a[0], b[0], name="bit0_c"), t.a21oi_1(a[0], b[0], t.nor2_1(a[0], b[0], name="bit0_r"), name="bit0_s")
    for i in range(1, n):
        c, t.s[i] = full(t, a[i], b[i], c, f"bit{i}")
    return c, 0


def ripple(n: int = 32, cell: str = "fa") -> dict:
    """cell：fa 用库里的全加器，gates 用五个小门。"""
    t = Net(f"add{n}", a=("input", n), b=("input", n), s=("output", n + 1))
    c, pol = chain(t, n, cell)
    t.s[n] = c if pol else t.inv_1(c, name="cout")
    return t.module()


def half_sum(t, a, b, g_n, p_n, how: str, name: str) -> tuple:
    """一位的半和 a ^ b，返回（线，极性）。产生、传播那两个门反正要有，借它们的输出，异或就只要再加一个 5.00 µm² 的门，不用 8.76 的 xor2。"""
    if how == "p":
        return t.a21oi_1(a, b, p_n, name=name), 1                       # !(a·b + !(a+b)) = a ^ b
    if how == "g":
        return t.o21ai_1(a, b, g_n, name=name), 0                       # !((a+b) · !(a·b)) = !(a ^ b)
    return t.xor2_1(a, b, name=name), 1


def tree_net(nodes, n: int = 32, low: int = 0, pol: dict | None = None, half: str = "g", carry=prefix.Carry, cell: str = "fa") -> Net:
    """low：最低几位一位一位地加（cell 见 ripple），其余的位用前缀网络。half：每一位的半和怎样来，一位一个字母，见 half_sum；只写一个就全都一样。"""
    t = Net(f"add{n}", a=("input", n), b=("input", n), s=("output", n + 1))
    cin = None
    if low:
        cin = chain(t, low, cell)
    a, b, w = t.a[low:], t.b[low:], n - low
    half = half * w if len(half) == 1 else half
    g_n = [t.nand2_1(a[i], b[i], name=f"gn{low + i}") for i in range(w)]
    p_n = [t.nor2_1(a[i], b[i], name=f"pn{low + i}") for i in range(w)]
    net = carry(t, g_n, p_n, nodes, cin, pol)
    if not cin:
        t.s[low] = t.xor2_1(a[0], b[0], name="s0")
    for i in range(0 if cin else 1, w):
        h, hp = half_sum(t, a[i], b[i], g_n[i], p_n[i], half[i], f"h{i}")
        c, cp = net.any(i - 1) if i else cin
        t.s[i + low] = (t.xor2_1 if hp == cp else t.xnor2_1)(h, c, name=f"s{i}")
    t.s[n] = net.get(w - 1, 1)
    return t


def textbook(nodes, n: int = 32) -> dict:
    """照课本上的式子一个一个地搭：g = a·b，p = a ^ b，合并用 g + p·g' 和 p·p'，和是 p ^ c。每个门都是同相的，不用操心极性。"""
    t = Net(f"add{n}", a=("input", n), b=("input", n), s=("output", n + 1))
    G = {(i, i): t.and2_0(t.a[i], t.b[i], name=f"g{i}") for i in range(n)}
    p = {(i, i): t.xor2_1(t.a[i], t.b[i], name=f"p{i}") for i in range(n)}
    par = prefix.parents(nodes, n)
    for x in sorted(par, key=lambda x: (x[0] - x[1], x)):
        hi, lo = par[x]
        G[x] = t.a21o_1(p[hi], G[lo], G[hi], name=f"g{x[0]}_{x[1]}")
        if x[1]:
            p[x] = t.and2_0(p[hi], p[lo], name=f"p{x[0]}_{x[1]}")
    t.s[0] = p[(0, 0)]
    for i in range(1, n):
        t.s[i] = t.xor2_1(p[(i, i)], G[(i - 1, 0)], name=f"s{i}")
    t.s[n] = G[(n - 1, 0)]
    t.drop_unused()
    return t.module()


def tree(nodes, n: int = 32, merge: bool = True, **k) -> dict:
    """merge：反相门后面跟着一只反相器时，换成一个同相的单元，省 1.25 µm²。很赶时间的时候分开更好：反相器可以单独放大。"""
    t = tree_net(nodes, n, **k)
    t.drop_unused()
    if merge:
        prefix.merge_inverters(t)
    return t.module()


def steps() -> None:
    """同一棵 Brent-Kung，一次只改一处。最后两步换成全加器的链，和搜出来的网络。"""
    import json

    import cellnet as C
    import judge as J
    import tune
    bk = prefix.named("bk", 32)
    near = min(json.loads((HERE / "data/found_adder.json").read_text(encoding="utf-8")), key=lambda k: abs(int(k) - 1200))
    rows = [("照课本搭，每个门都同相", textbook(bk)), ("反相门交替，半和用 xor2", tree(bk, half="x")), ("半和借用产生门", tree(bk)), ("换成搜出来的网络", C.read(HERE / "nets/found" / f"adder_{near}.v", "add32")), ("换成五门全加器的链", ripple(32, "gates"))]
    at = (1200, 1500, 2000, 5000)
    print(" " * 50 + "调过大小号，不超过几 ps")
    print(" " * 26 + "单元    面积    延迟" + "".join(f"{x:>8}" for x in at))
    for name, m in rows:
        if J.check(m, lambda v: {"s": v["a"] + v["b"]}, n=2000):
            sys.exit(f"FAIL  {name}：算错了")
        got = {r["target"]: r["area"] for r in tune.tune(m, list(at), moves=1_500_000)}
        wide = len(name) + sum(ord(c) > 255 for c in name)
        print(name + " " * (26 - wide) + f"{len(m['cells']):>4}{C.area(m):>8.0f}{J.timing(m):>8.0f}" + "".join(f"{got[x]:>8.0f}" if x in got else f"{'—':>8}" for x in at))


if __name__ == "__main__":
    import cellnet as C
    import judge as J
    arg = sys.argv[1:]
    if arg == ["steps"]:
        steps()
    elif len(arg) in (1, 2):
        low = int(arg[1]) if len(arg) == 2 else 0
        m = ripple(32, "gates") if arg[0] == "gates" else ripple() if arg[0] == "fa" else tree(prefix.named(arg[0], 32 - low), low=low, cell="gates")
        bad = J.check(m, lambda v: {"s": v["a"] + v["b"]})
        ok, say = J.prove(m, "asic/hand/gate/rtl/add32.sv", "add32")
        print(f"{' '.join(arg)}：{len(m['cells'])} 个单元，{C.area(m):.0f} µm²，{J.timing(m):.0f} ps\n  两万组随机输入，{'全对' if bad is None else '有错：' + bad}\n  和 RTL 比：{say}")
        sys.exit(bool(bad) or not ok)
    else:
        sys.exit(__doc__)
