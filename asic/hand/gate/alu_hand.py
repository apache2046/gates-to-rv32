"""手工 ALU：和 cpu/common/alu.sv 同样的端口、同样的功能，数据通路一位一位用库单元搭，译码交给工具。

三个主意：
  一  与、或、异或不另外做。加法器的第一级已经有 a·b、a+b 和半和，多加三根控制线，让进位全 0 或者全 1，同一个和就是逻辑运算的结果。
      “让进位全是 1”是 1970 年的 74181 就用过的办法。
  二  移位器全用 o22ai_1 当反相的二选一：6.26 µm²，mux2_1 要 11.26。选择信号的两种极性，32 位共用一对。左移借右移的电路，首尾各颠倒一次。
  三  o22ai 的两根选择线都拉高，输出就是 0。所以不移位的时候，移位器最后一级自己让路，结果只要一个 a21oi 就合上了。

控制线（由 rtl/alu_ctl.sv 产生）：
    sub   b 取反                       x     允许产生（or 时关掉，g 全 0）
    z1    p 全 1（xor、and：配上 cin = 1，进位全 1）      z2    and：半和换成 a·b
    cin   第 0 位的进位                en    结果取自加法器
    r、l  最后一级移位选不颠倒 / 颠倒；两个都是 1 时移位器输出 0
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import prefix  # noqa: E402
import rival  # noqa: E402
from cellnet import Net  # noqa: E402

CTL = ["cpu/common/alu_pkg.sv", "asic/hand/gate/rtl/alu_ctl.sv"]


def control(fast: bool = False) -> dict:
    """译码：工具做的几份里最小的一份；fast：最快的一份。"""
    if fast:
        return min((rival.synth("alu_ctl", CTL, "alu_ctl", "", r, 300) for r in ("speed", "A3", "D0", "D4", "OS")), key=rival.J.timing)
    return min((rival.synth("alu_ctl", CTL, "alu_ctl", "", r, d) for r in ("area", "A0", "A1", "A2", "A3", "A4", "DS") for d in (1000, 100_000)), key=rival.C.area)


def include(t: Net, m: dict, name: str, **ins) -> dict:
    """把另一份网表 m 抄进来。ins：{m 的输入端口: 线（一串）}；返回 {输出端口: 线（一串）}。"""
    w = {"0": "0", "1": "1", "x": "0"}
    for k, p in m["ports"].items():
        if p["direction"] == "input":
            w.update(zip(p["bits"], ins[k]))
    at = lambda b: w[b] if b in w else w.setdefault(b, t.wire())
    for i, c in m["cells"].items():
        t.cells[f"{name}{len(t.cells)}"] = {"type": c["type"], "connections": {q: [at(b[0])] for q, b in c["connections"].items() if b}}
    return {k: [at(b) for b in p["bits"]] for k, p in m["ports"].items() if p["direction"] == "output"}


def mux(t: Net, d0, d1, s, sn, name: str):
    """反相的二选一：s = 0 时给出 !d0，s = 1 时给出 !d1。两根选择线都是 1 时输出 0。"""
    return t.o22ai_1(d0, s, d1, sn, name=name)


def shifter(t: Net, a, sel, fill, left, right, order=(4, 3, 2, 1, 0)) -> list:
    """右移 0 – 31 位，左移靠首尾颠倒。sel[k] = (s, sn)。返回低有效的结果。"""
    n = 32
    v = [mux(t, a[i], a[n - 1 - i], left, right, f"in{i}") for i in range(n)]            # 颠倒一次；从这里起低有效、高有效一级一级交替
    fill_n, pol = t.inv_1(fill), 0
    for k in order:
        d, (s, sn) = 1 << k, sel[k]
        f = t.nand2_1(fill if pol == 0 else fill_n, s, name=f"fill{k}")                  # 补进来的位对这一级是公共的：(补的值 | sn) 只算一次
        v = [mux(t, v[i], v[i + d], s, sn, f"sh{k}_{i}") if i + d < n else t.o21ai_1(v[i], s, f, name=f"sh{k}_{i}") for i in range(n)]
        pol ^= 1
    assert pol == 1
    return [mux(t, v[i], v[n - 1 - i], left, right, f"out{i}") for i in range(n)]


def alu_net(nodes, pol: dict | None = None, ctl: dict | None = None, order=(4, 3, 2, 1, 0), carry=prefix.Carry, shift: bool = True, **_) -> Net:
    """shift=False：不要移位器，它的结果改从端口 sh_n 进来。只在找进位网络的时候用。"""
    n = 32
    t = Net("alu", a=("input", n), b=("input", n), op=("input", 4), y=("output", n), **({} if shift else {"sh_n": ("input", n)}))
    c = include(t, ctl or control(), "ctl", op=t.op, sh=t.b[:5])
    one = lambda k: c[k][0]
    # ── 加、减、与、或、异或 ──
    b = [t.xor2_1(t.b[i], one("sub"), name=f"bx{i}") for i in range(n)]
    g_n = [t.nand3_1(t.a[i], b[i], one("x"), name=f"gn{i}") for i in range(n)]
    p_n = [t.nor3_1(t.a[i], b[i], one("z1"), name=f"pn{i}") for i in range(n)]
    hn = [t.o31ai_1(t.a[i], b[i], one("z2"), g_n[i], name=f"h{i}") for i in range(n)]
    net = carry(t, g_n, p_n, nodes, (one("cin_n"), 0), pol)
    sum_n = []
    for i in range(n):
        ci, q = net.any(i - 1) if i else (one("cin_n"), 0)
        sum_n.append((t.xor2_1 if q else t.xnor2_1)(hn[i], ci, name=f"s{i}"))
    # ── 比较：a − b 没有进位就是小于；有符号时再看两个符号位 ──
    co, q = net.any(n - 1)
    lt = (t.xor2_1 if q else t.xnor2_1)(co, t.nand2_1(hn[n - 1], one("sgn"), name="ltsgn"), name="lt")
    # ── 移位 ──
    sh_n = shifter(t, t.a, [(c["s"][k], c["sn"][k]) for k in range(5)], t.and2_0(t.op[3], t.a[n - 1], name="fill"), one("l"), one("r"), order) if shift else t.sh_n
    # ── 结果 ──
    for i in range(1, n):
        t.y[i] = t.a21oi_1(sum_n[i], one("en"), sh_n[i], name=f"y{i}")
    t.y[0] = t.o21ai_1(t.and2_0(sum_n[0], one("en"), name="y0a"), sh_n[0], t.nand2_1(lt, one("slt"), name="y0b"), name="y0")
    return t


def alu(nodes, merge: bool = True, **k) -> dict:
    """merge 见 adders.tree。"""
    t = alu_net(nodes, **k)
    t.drop_unused()
    if merge:
        prefix.merge_inverters(t)
    return t.module()


def spec(v: dict) -> dict:
    """标准答案，给 judge.check 用。没有定义的操作码按规定当成加法。"""
    a, b, op = v["a"], v["b"], v["op"]
    s, sg = b & 31, lambda x: x - (1 << 32) if x >> 31 else x
    return {"y": {0: a + b, 8: a - b, 1: a << s, 2: int(sg(a) < sg(b)), 3: int(a < b), 4: a ^ b, 5: a >> s, 13: sg(a) >> s, 6: a | b, 7: a & b}.get(op, a + b) & 0xFFFFFFFF}
