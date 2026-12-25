"""“加法器一家”一章（adders）的手绘图。三棵前缀树由 labs/adders/trees.py 的模型画出，和网表核对过的是同一份数据。

这一章的颜色：gold 进位和“产生”，data 加数和“传播”，io 和“消灭”，comb 做运算的块。
"""
import importlib.util
from pathlib import Path

from figlib import Fig
from reg import fig

_spec = importlib.util.spec_from_file_location("adders_trees", Path(__file__).resolve().parents[2] / "labs" / "adders" / "trees.py")
trees = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(trees)


def _digits(f, x, y, s, dx=36, size=20, role="f-ink", weight=600):
    """一行等距的数字，最右一位的中心在 x。空格不画。"""
    for k, ch in enumerate(reversed(s)):
        if ch != " ":
            f.text(x - k * dx, y, ch, size, role, mono=True, weight=weight)


@fig("adders_column")
def column():
    """同一道竖式：十进制 27 + 15，二进制 0111 + 0011。"""
    f = Fig(840, 246)
    f.text(200, 22, "十进制", 14, "f-ink2", weight=650)
    _digits(f, 236, 62, "1 ", size=15, role="t-gold", weight=700)
    _digits(f, 236, 98, "27")
    _digits(f, 236, 132, "15")
    f.text(150, 132, "+", 20, "f-ink2", mono=True, weight=600)
    f.line(132, 154, 262, 154, width=1.6)
    _digits(f, 236, 178, "42", weight=750)
    f.text(200, 214, "7 + 5 = 12，写 2 进 1", 12.5, "f-ink2")

    f.line(330, 14, 330, 236, role="line", width=1.2, dash=True)
    f.text(590, 22, "二进制", 14, "f-ink2", weight=650)
    x0 = 664
    f.rect(x0 - 20, 42, 40, 154, "f-data", 8, 'stroke-width="1.2" opacity=".55"')
    f.rect(x0 - 68, 42, 40, 154, "f-gold", 8, 'stroke-width="1.2" opacity=".6"')
    for k, ch in enumerate(("", "1", "1", "1")):
        if ch:
            f.text(x0 - 48 * k, 62, ch, 15, "t-gold", mono=True, weight=700)
    for k in range(4):
        f.text(x0 - 48 * k, 98, "0111"[3 - k], 20, "f-ink", mono=True, weight=600)
        f.text(x0 - 48 * k, 132, "0011"[3 - k], 20, "f-ink", mono=True, weight=600)
        f.text(x0 - 48 * k, 178, "1010"[3 - k], 20, "f-ink", mono=True, weight=750)
    f.text(x0 - 192, 132, "+", 20, "f-ink2", mono=True, weight=600)
    f.line(x0 - 212, 154, x0 + 24, 154, width=1.6)
    f.text(x0 - 206, 62, "进位", 12.5, "t-gold", weight=650, anchor="end")
    f.text(x0 + 34, 80, "第一列：两个数", 12.5, "t-data", weight=650, anchor="start")
    f.text(x0 + 34, 100, "1 + 1 = 10", 12.5, "f-ink2", mono=True, anchor="start")
    f.wire((x0 - 48, 198), "v", 220, "h", x0 - 70, role="gold", arrow=False, width=1.3)
    f.text(x0 - 78, 220, "从第二列起：三个数，1 + 1 + 1 = 11", 12.5, "t-gold", weight=650, anchor="end")
    f.text(x0 + 34, 178, "7 + 3 = 10", 12.5, "f-ink2", anchor="start")
    return f


@fig("adders_ripple")
def ripple():
    """4 个全加器串起来，填上 0111 + 0011 的真实数值。"""
    f = Fig(840, 214)
    a, b, s, c = "0111", "0011", "1010", [0, 1, 1, 1, 0]                     # c[i] 进入第 i 位
    xs = [632 - 156 * i for i in range(4)]                                   # 第 i 位在哪
    for i, x in enumerate(xs):
        f.box(x, 78, 92, 56, "全加器", f"第 {i} 位", role="comb")
        for dx, v, n in ((26, a, "a"), (66, b, "b")):
            f.text(x + dx, 20, f"{n}{i}", 12, "f-dim", mono=True)
            f.text(x + dx, 40, v[3 - i], 16, "f-ink", mono=True, weight=700)
            f.wire((x + dx, 51), "v", 77, role="data")
        f.wire((x + 46, 134), "v", 168, role="data")
        f.text(x + 46, 180, s[3 - i], 16, "f-ink", mono=True, weight=750)
        f.text(x + 46, 200, f"s{i}", 12, "f-dim", mono=True)
    for i in range(5):
        x1 = xs[i - 1] if i else 776                                         # 从第 i-1 位的左边出发
        x2 = (xs[i] + 92) if i < 4 else 92
        f.wire((x1, 106), "h", x2 + 1, role="gold", width=2.4 if c[i] else 1.4)
        mid = (x1 + x2) / 2 + (4 if 0 < i < 4 else 0)
        f.text(mid, 90, str(c[i]), 15, "t-gold", mono=True, weight=750)
    f.text(790, 90, "cin", 12.5, "t-gold", mono=True, weight=650, anchor="start")
    f.text(82, 106, "cout", 12.5, "t-gold", mono=True, weight=650, anchor="end")
    f.text(786, 124, "从右往左", 12, "f-ink2", anchor="middle")
    return f


GPK_A, GPK_B = "00101101", "01011001"


def moods(a, b):
    """从高位到低位，每一列的性格。"""
    return ["G" if x == y == "1" else "K" if x == y else "P" for x, y in zip(a, b)]


def carries(a, b, cin=0):
    """c[i]：进入第 i 位的进位，共 len + 1 个。"""
    c = [cin]
    for x, y in zip(reversed(a), reversed(b)):
        c.append((int(x) + int(y) + c[-1]) >> 1)
    return c


@fig("adders_gpk")
def gpk():
    """8 列各自的性格，和进位怎么从“产生”的那一列一路走到被“消灭”的那一列。"""
    f = Fig(840, 322)
    a, b = GPK_A, GPK_B
    m, c = moods(a, b), carries(a, b)
    role = {"G": "gold", "P": "data", "K": "io"}
    name = {"G": "产生", "P": "传播", "K": "消灭"}
    dx, x0 = 74, 716                                                         # 第 0 位那一列的中心
    X = [x0 - dx * i for i in range(8)]
    f.text(104, 24, "第几位", 12, "f-dim", anchor="end")
    f.text(104, 56, "a", 14, "f-ink", mono=True, weight=700, anchor="end")
    f.text(104, 84, "b", 14, "f-ink", mono=True, weight=700, anchor="end")
    f.text(104, 124, "这一列", 12.5, "f-ink2", weight=650, anchor="end")
    f.text(104, 232, "进来的进位", 12.5, "t-gold", weight=650, anchor="end")
    f.text(104, 278, "和", 12.5, "f-ink2", weight=650, anchor="end")
    for i, x in enumerate(X):
        k = m[7 - i]
        f.text(x, 24, str(i), 12, "f-dim", mono=True)
        f.text(x, 56, a[7 - i], 17, "f-ink", mono=True, weight=650)
        f.text(x, 84, b[7 - i], 17, "f-ink", mono=True, weight=650)
        f.box(x - 28, 106, 56, 38, name[k], role=role[k], size=13)
        f.text(x, 232, str(c[i]), 17, "t-gold" if c[i] else "f-dim", mono=True, weight=750)
        s = (int(a[7 - i]) + int(b[7 - i]) + c[i]) & 1
        f.text(x, 278, str(s), 17, "f-ink", mono=True, weight=750)
    f.line(120, 254, 760, 254, role="line", width=1.2)
    # 进位走过的路：从产生的那一列出发，穿过传播的列，进到每一列
    y = 172
    for i in range(8):
        if m[7 - i] != "G":
            continue
        j = i + 1
        while j < 8 and m[7 - j] == "P":
            j += 1
        end = min(j, 7)
        f.wire((X[i], 145), "v", y, "h", X[end], "v", 218, role="gold", width=2.4)
        for t in range(i + 1, end):
            f.dot(X[t], y, "gold", r=3.4)
            f.wire((X[t], y), "v", 218, role="gold", width=2.4)
    f.text((X[4] + X[6]) / 2, 194 - 34, "一路传过三列", 12, "t-gold", weight=650)
    f.text(440, 304, "第 3 位产生一个进位，穿过第 4、5、6 位，进到第 7 位；第 7 位把它消灭，不再往左送", 12.5, "f-ink2")
    return f


@fig("adders_terms")
def terms():
    """c3 展开之后的四项：进位各从哪里来。"""
    f = Fig(840, 246)
    xs = {"2": 332, "1": 432, "0": 532, "cin": 632}
    f.text(224, 24, "进入第 3 位的进位", 12.5, "t-gold", weight=650)
    for k, x in xs.items():
        f.text(x, 24, f"第 {k} 位" if k != "cin" else "c0", 12.5, "f-ink2", weight=650, mono=(k == "cin"))
    rows = [(["G"], "g2", "第 2 位自己产生"), (["P", "G"], "p2 & g1", "第 1 位产生，穿过第 2 位"),
            (["P", "P", "G"], "p2 & p1 & g0", "第 0 位产生，穿过两位"), (["P", "P", "P", "C"], "p2 & p1 & p0 & c0", "从外面进来，穿过三位")]
    order = ["2", "1", "0", "cin"]
    for r, (ks, expr, say) in enumerate(rows):
        y = 60 + r * 46
        last = xs[order[len(ks) - 1]]
        f.wire((last - 30, y), "h", 268, role="gold", width=2.2)
        for j, k in enumerate(ks):
            x = xs[order[j]]
            f.box(x - 32, y - 16, 64, 32, {"G": "产生", "P": "传播", "C": "进来"}[k], role={"G": "gold", "P": "data", "C": "gold"}[k], size=12.5)
        f.text(150, y, expr, 13, "f-ink", mono=True, weight=650)
        f.text(684, y, say, 12, "f-ink2", anchor="start")
        if r:
            f.text(38, y, "或", 13, "f-ink2", weight=650)
    f.text(38, 60, "c3 =", 13, "t-gold", mono=True, weight=700)
    return f


@fig("adders_cla")
def cla():
    """16 位两层超前进位：下面四个 lcu4 各管 4 位，上面一个管四组。"""
    f = Fig(860, 344)
    top = f.box(278, 36, 304, 62, "lcu4", "管四组之间：c4、c8、c12", role="comb", mono=True)
    xs = [646, 446, 246, 46]                                                 # 第 0、1、2、3 组
    for k, x in enumerate(xs):
        b = f.box(x, 196, 168, 62, "lcu4", f"第 {4 * k + 3}–{4 * k} 位", role="comb", mono=True)
        tx = top.x + 304 * (1 - (k + 0.5) / 4)                               # 上层单元的第 k 对引脚
        yy = 124 + (0 if k in (0, 3) else 22)
        f.wire((b.cx - 34, 196), "v", yy, "h", tx - 14, "v", 99, role="data", width=1.8)
        f.text(b.cx - 44, 180, f"G{k} P{k}", 12, "t-data", mono=True, weight=700, anchor="end")
        if k:
            f.wire((tx + 14, 98), "v", yy + 12, "h", b.cx + 34, "v", 195, role="gold", width=1.8)
            f.text(b.cx + 44, 180, f"c{4 * k}", 12, "t-gold", mono=True, weight=700, anchor="start")
        f.wire((b.cx - 34, 306), "v", 259, role="data", width=1.8)
        f.text(b.cx - 44, 290, "g p", 12, "t-data", mono=True, weight=700, anchor="end")
        f.wire((b.cx + 34, 258), "v", 306, role="gold", width=1.8)
        f.text(b.cx + 44, 282, "每一位的\n进位" if k == 3 else "", 11.5, "t-gold", weight=650, anchor="start")
    f.text(774, 180, "c0", 12, "t-gold", mono=True, weight=700, anchor="start")
    f.wire((842, 67), "h", 583, role="gold", width=1.8)
    f.wire((764, 67), "v", 195, role="gold", width=1.8, arrow=True)
    f.dot(764, 67, "gold")
    f.text(842, 50, "cin", 12.5, "t-gold", mono=True, weight=700, anchor="end")
    f.wire((278, 67), "h", 190, role="gold", width=1.8)
    f.text(180, 67, "cout", 12.5, "t-gold", mono=True, weight=700, anchor="end")
    f.text(430, 328, "先从下往上收集 G、P（青），再从上往下发回进位（黄）", 12.5, "f-ink2")
    return f


@fig("adders_csel")
def csel():
    """选择进位：高位的组把两种答案都算好，进位到了只管选。"""
    f = Fig(860, 318)
    f.text(752, 20, "第 0 组", 13, "f-ink2", weight=650)
    r = f.box(690, 116, 124, 50, "行波", "4 位", role="comb")
    f.wire((842, 141), "h", 815, role="gold")
    f.text(846, 122, "cin", 12.5, "t-gold", mono=True, weight=700, anchor="end")
    f.wire((752, 166), "v", 278, role="data")
    f.text(752, 292, "sum[3:0]", 12.5, "f-ink", mono=True, weight=650)
    f.wire((690, 141), "h", 642, role="gold", arrow=False, width=2)
    for g, x in ((1, 430), (2, 150)):
        f.text(x + 62, 20, f"第 {g} 组", 13, "f-ink2", weight=650)
        u0 = f.box(x, 40, 124, 46, "行波", "假设进位是 0", role="comb", size=13)
        u1 = f.box(x, 100, 124, 46, "行波", "假设进位是 1", role="gold", size=13)
        # 选择器横放在下面：两份结果进来，真的进位来选
        m = f.box(x - 14, 196, 152, 34, "选一份", role="ctl", size=13)
        f.wire(u0.p("l", .5), "h", x - 30, "v", 180, "h", x + 24, "v", 195, role="data")
        f.wire((x + 92, 146), "v", 195, role="data")
        if g == 1:
            f.wire((642, 141), "v", 213, "h", m.x2 + 1, role="gold", width=2)
        f.wire((x + 62, 230), "v", 278, role="data")
        f.text(x + 62, 292, f"sum[{4 * g + 3}:{4 * g}]", 12.5, "f-ink", mono=True, weight=650)
        f.wire((m.x, 213), "h", 289 if g == 1 else x - 52, role="gold", width=2)
        if g == 1:
            f.text(352, 196, "选出来的进位，\n再去选下一组", 11.5, "t-gold", weight=650, anchor="middle")
        else:
            f.text(x - 60, 213, "…", 16, "t-gold", weight=700, anchor="end")
    f.text(650, 180, "真的进位", 11.5, "t-gold", weight=650, anchor="start")
    del r
    return f


@fig("adders_skip")
def skip():
    """跳过进位的一组，以及那条永远走不通的路。"""
    f = Fig(860, 268)
    b = f.box(318, 118, 236, 56, "4 位行波", "进位在里面一位一位地走", role="comb")
    f.wire((760, 146), "h", b.x2 + 1, role="gold", width=2)
    f.text(772, 146, "进来的进位", 12.5, "t-gold", weight=650, anchor="start")
    f.dot(640, 146, "gold")
    # 进位从右往左走，所以选择器左右翻过来画，输入在右
    f.raw('<path d="M210,74 L180,87 L180,153 L210,166 Z" class="f-ctl" stroke-width="1.5" stroke-linejoin="round"/>')
    f.text(201, 104, "1", 10.5, "t-ctl", weight=700, mono=True)
    f.text(201, 136, "0", 10.5, "t-ctl", weight=700, mono=True)
    m = {"i": [(210, 104), (210, 136)]}
    f.wire((640, 146), "v", 60, "h", 236, "v", m["i"][0][1], "h", 211, role="mem", width=2)
    f.text(430, 42, "旁路：整组都在传播，直接跳过去", 12.5, "t-mem", weight=650)
    f.wire((b.x, 146), "h", 262, "v", m["i"][1][1], "h", 211, role="gold", width=2)
    f.wire((180, 120), "h", 96, role="gold", width=2)
    f.text(88, 120, "出去的进位", 12.5, "t-gold", weight=650, anchor="end")
    f.wire((195, 226), "v", 161, role="ctl", width=1.8)
    f.text(195, 240, "四位都在传播吗", 12.5, "t-ctl", weight=650)
    f.text(560, 208, "想让进位从头到尾穿过这四位，四位必须都在传播；", 12.5, "t-hot", weight=600)
    f.text(560, 230, "可那时选择器选的正是旁路。这条路谁也走不通。", 12.5, "t-hot", weight=600)
    return f


@fig("adders_merge")
def merge():
    """把相邻两段合并成一段。"""
    f = Fig(860, 268)
    y = 34
    hi = f.box(120, y, 250, 48, "高段", "第 7–4 位：g_hi、p_hi", role="data")
    lo = f.box(378, y, 250, 48, "低段", "第 3–0 位：g_lo、p_lo", role="data")
    f.wire((700, y + 24), "h", 630, role="gold", width=1.8)
    f.text(706, y + 24, "进来的进位", 12, "t-gold", weight=650, anchor="start")
    f.wire((120, y + 24), "h", 62, role="gold", width=1.8)
    n = f.adder(374, 134, r=17, sym="∘", role="comb")
    f.wire((hi.cx, y + 48), "to", 360, 122, role="data", arrow=True, radius=0)
    f.wire((lo.cx, y + 48), "to", 389, 122, role="data", arrow=True, radius=0)
    f.wire(n["b"], "v", 178, role="comb")
    f.box(120, 180, 508, 44, "一整段", "第 7–0 位：g、p", role="comb")
    f.text(648, 192, "g = g_hi | (p_hi & g_lo)", 13, "f-ink", mono=True, weight=650, anchor="start")
    f.text(648, 214, "p = p_hi & p_lo", 13, "f-ink", mono=True, weight=650, anchor="start")
    f.text(374, 250, "高段自己产生；或者低段产生，高段把它整个传过去", 12.5, "f-ink2")
    return f


def _tree(kind, n=16, row=46, dx=48, r=8.5, title=""):
    """画一棵前缀树：最上面是每一位的 (g, p)，圆圈是合并，黄色表示这一段已经到第 0 位。"""
    levels = trees.tree(kind, n)
    trees.check(levels, n)
    left, top = 86, 58
    first = max(row, 42)
    H = top + first + row * (len(levels) - 1) + 74 * min(1, row / 40) + 24 * (row < 30)
    f = Fig(left + dx * (n - 1) + 46, H)
    X = lambda i: left + dx * (n - 1 - i)                                    # noqa: E731
    Y = lambda k: top if k == 0 else top + first + row * (k - 1)             # noqa: E731  第 k 层（0 是输入）
    low = list(range(n))
    pos = [0] * n                                                            # 每一位最近一个节点在第几层
    nodes = []
    if title:
        f.text(left - 40, 20, title, 13, "f-ink2", anchor="start", weight=650)
    for i in range(n):
        f.box(X(i) - 14, top - 13, 28, 26, str(i), role="data", rx=5, size=12, mono=True)
    seg = []                                                                 # 竖线 (i, 从第几层, 到第几层, 到底了吗)
    for k, lev in enumerate(levels, 1):
        new = low[:]
        for i, j in lev.items():
            seg.append((i, pos[i], k, low[i] == 0))
            new[i] = low[j]
        for i, j in lev.items():                                             # 斜线：从第 j 位上一层的位置拉过来
            y1 = Y(k - 1) + (13 if k == 1 else 0)
            f.line(X(j), y1, X(i) + r * .7, Y(k) - r * .7, role="gold" if low[j] == 0 else "data", width=1.4)
            nodes.append((i, k, new[i] == 0))
        for i in lev:
            pos[i] = k
        low = new
    for i in range(n):
        seg.append((i, pos[i], None, True))
    tail = max(row * .55, 20)
    for i, a, b, done in seg:
        f.line(X(i), Y(a) + (13 if a == 0 else 0), X(i), Y(len(levels)) + tail if b is None else Y(b), role="gold" if done else "data", width=1.6)
    for i, k, done in nodes:
        f.o.append(f'<circle cx="{X(i):g}" cy="{Y(k):g}" r="{r:g}" class="f-{"gold" if done else "comb"}" stroke-width="1.6"/>')
    yb = Y(len(levels)) + tail + 14
    for i in range(n):
        f.text(X(i), yb, f"c{i + 1}", 11.5, "t-gold", mono=True, weight=650)
    for k in range(1, len(levels) + 1):
        if len(levels) <= 8 or k in (1, 5, 10, 15):
            f.text(left - 34, Y(k), str(k), 12, "f-dim", mono=True)
    f.text(left - 34, top, "层", 12, "f-dim")
    return f


@fig("adders_serial")
def serial():
    return _tree("serial", row=19, r=6.5)


@fig("adders_sklansky")
def sklansky():
    return _tree("sklansky", row=50)


@fig("adders_koggestone")
def koggestone():
    return _tree("koggestone", row=56)


@fig("adders_brentkung")
def brentkung():
    return _tree("brentkung", row=44)


@fig("adders_sub")
def sub():
    """加减两用：b 逐位和 sub 异或，sub 又接到 cin。"""
    f = Fig(840, 250)
    add = f.box(470, 58, 150, 104, "加法器", "8 位", role="comb")
    f.text(72, 82, "a", 15, "f-ink", mono=True, weight=700)
    f.wire((88, 82), "h", 469, role="data", bus=True)
    f.text(72, 134, "b", 15, "f-ink", mono=True, weight=700)
    g = f.gate("xor", 270, 126, s=1.0)
    f.wire((88, 135.5), "h", g["a"][0], role="data", bus=True)
    f.wire(g["o"], "h", 469, role="data", bus=True)
    f.text(396, 126, "b 或 ~b", 12, "t-data", weight=650)
    f.text(293, 112, "8 个", 12, "f-ink2")
    f.text(72, 214, "sub", 15, "t-ctl", mono=True, weight=700)
    f.wire((94, 214), "h", 545, "v", 163, role="ctl", width=2)
    f.wire((226, 214), "v", g["b"][1], "h", g["b"][0], role="ctl", width=2)
    f.dot(226, 214, "ctl")
    f.text(557, 182, "cin", 12.5, "t-ctl", mono=True, weight=700, anchor="start")
    f.text(236, 190, "为 1 时逐位取反", 12, "t-ctl", weight=650, anchor="start")
    f.text(557, 204, "为 1 时正好加一", 12, "t-ctl", weight=650, anchor="start")
    f.wire((620, 92), "h", 724, role="data", bus=True)
    f.text(736, 92, "y", 15, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((620, 134), "h", 724, role="gold", width=2)
    f.text(736, 134, "carry", 14, "t-gold", mono=True, weight=700, anchor="start")
    f.text(420, 240, "sub = 0：a + b　　　　sub = 1：a + ~b + 1 = a − b", 13, "f-ink", weight=650)
    del add
    return f


@fig("adders_rulers")
def rulers():
    """同样 8 位，两把尺子：100 + 50 和 200 + 100。"""
    f = Fig(860, 330)

    def ruler(x, y, lo, hi, start, step, name):
        w = 330.0
        px = lambda v: x + w * (v - lo) / (hi - lo)                          # noqa: E731
        f.line(x, y, x + w, y, width=2)
        for v in (lo, 0, hi) if lo else (lo, hi):
            f.line(px(v), y - 5, px(v), y + 5, width=1.4)
            f.text(px(v), y + 18, f"{v}".replace("-", "−"), 11.5, "f-dim", mono=True)
        end = start + step
        ok = end <= hi
        wrap = end if ok else end - (hi - lo + 1)
        ex = min(px(end), x + w + 44)
        role = "mem" if ok else "hot"
        f.dot(px(start), y - 22, "data", r=4)
        f.text(px(start), y - 38, f"{start}".replace("-", "−"), 12.5, "f-ink", mono=True, weight=700)
        f.wire((px(start), y - 22), "h", ex, role=role, width=2.4)
        f.text(max(px(start) + 36, (px(start) + ex) / 2), y - 38, f"+ {step}", 12, f"t-{role}", weight=650)
        f.text(x, y - 72, name, 13, "f-ink", weight=700, anchor="start")
        if ok:
            f.text(x + 128, y - 72, f"得 {wrap}，对".replace("-", "−"), 12.5, "t-mem", weight=650, anchor="start")
        else:
            f.text(x + 128, y - 72, f"到了 {end}，出界，绕回成 {wrap}".replace("-", "−"), 12.5, "t-hot", weight=650, anchor="start")

    f.text(196, 18, "100 + 50　得到 1001_0110", 14, "f-ink", weight=700)
    f.text(640, 18, "200 + 100　得到 0010_1100", 14, "f-ink", weight=700)
    f.line(430, 10, 430, 318, role="line", width=1.2, dash=True)
    ruler(30, 140, 0, 255, 100, 50, "当无符号数读")
    ruler(30, 284, -128, 127, 100, 50, "当有符号数读")
    ruler(470, 140, 0, 255, 200, 100, "当无符号数读")
    ruler(470, 284, -128, 127, -56, 100, "当有符号数读")
    return f


@fig("adders_csa")
def csa():
    """3:2 压缩：每一列三个 1 位数，变成本列一个、左边一列一个。"""
    f = Fig(840, 306)
    x0, dx = 500, 58
    X = lambda i: x0 - dx * i                                                # noqa: E731
    rows = [("x", "1101", 13), ("y", "0111", 7), ("z", "1011", 11)]
    for r, (n, v, d) in enumerate(rows):
        y = 28 + r * 30
        f.text(X(3) - 58, y, n, 14, "f-ink", mono=True, weight=700)
        f.text(x0 + 62, y, str(d), 13, "f-ink2", mono=True, anchor="start")
        for i in range(4):
            f.text(X(i), y, v[3 - i], 17, "f-ink", mono=True, weight=650)
    for i in range(4):
        f.rect(X(i) - 20, 12, 40, 92, "b-none s-data", 8, 'stroke-width="1.3"')
        f.box(X(i) - 25, 122, 50, 34, "全加器", role="comb", size=12.5)
        f.wire((X(i), 104), "v", 121, role="data")
    s, c = "0001", "1111"
    for i in range(4):
        f.wire((X(i), 156), "v", 196, role="data")
        f.text(X(i), 210, s[3 - i], 17, "f-ink", mono=True, weight=650)
        f.wire((X(i) - 14, 156), "v", 172, "h", X(i) - 29, "v", 244, "h", X(i + 1) + 11, role="gold", radius=5)
        f.text(X(i + 1), 244, c[3 - i], 17, "t-gold", mono=True, weight=700)
    f.text(X(4) - 34, 210, "s", 14, "f-ink", mono=True, weight=700)
    f.text(X(4) - 34, 244, "c", 14, "t-gold", mono=True, weight=700)
    f.text(x0 + 62, 210, "1", 13, "f-ink2", mono=True, anchor="start")
    f.text(x0 + 62, 244, "30　（c 向左挪一位，就是乘 2）", 13, "f-ink2", anchor="start")
    f.line(X(4) - 20, 266, x0 + 300, 266, role="line", width=1.2)
    f.text(x0 + 62, 286, "13 + 7 + 11 = 31 = 1 + 30", 13.5, "f-ink", weight=700, anchor="start")
    f.text(X(2) - 20, 286, "四个全加器互不相连，没有进位要等", 12.5, "t-gold", weight=650)
    return f
