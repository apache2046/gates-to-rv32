"""structure 一章的手绘图。"""
from figlib import Fig
from reg import fig


# ───────────────────────── 1 在哪里找 ─────────────────────────
@fig("structure_search")
def search():
    f = Fig(860, 300)
    f.wire((40, 262), "h", 826, role="io", width=1.4)
    f.text(824, 282, "所有算同一个函数的电路", 12.5, "f-ink2", anchor="end")
    f.wire((40, 262), "v", 26, role="io", width=1.4)
    f.text(48, 22, "面积", 12.5, "f-ink2", anchor="start")
    f.raw('<path d="M60,66 C100,60 120,150 170,152 C200,153 205,120 235,118 C262,117 270,164 300,164 C345,164 350,40 430,40 C520,40 545,226 640,228 C700,229 730,150 800,128" class="b-none s-comb" stroke-width="2.4"/>')
    f.dot(100, 90, "data", 6)
    f.text(50, 146, "照表写\n的 RTL", 12.5, "t-data", anchor="start", weight=700)
    f.wire((100, 90), "to", 160, 142, role="data", width=2)
    f.dot(170, 152, "ctl", 6)
    f.text(170, 178, "工具停在这里", 12.5, "t-ctl", weight=700)
    f.dot(300, 164, "ctl", 6)
    f.text(300, 190, "换一份脚本，停在这里", 12.5, "t-ctl", weight=700)
    f.dot(566, 160, "data", 6)
    f.text(580, 150, "照公式写的 RTL", 12.5, "t-data", anchor="start", weight=700)
    f.wire((566, 160), "to", 624, 220, role="data", width=2)
    f.dot(640, 228, "mem", 6)
    f.text(640, 248, "工具停在这里", 12.5, "t-mem", weight=700)
    f.note(464, 186, "中间隔着一座山：\n每走一小步，电路都先变大", role="gold", size=12.5)
    f.raw('<path d="M108,84 C220,-24 470,-16 560,150" class="b-none s-hot" stroke-width="2" stroke-dasharray="6 5" marker-end="url(#ah-hot)"/>')
    f.text(290, 46, "换一个数学上的看法", 13, "t-hot", weight=700)
    return f


# ───────────────────────── 2 打磨的一块 ─────────────────────────
@fig("structure_window")
def window():
    f = Fig(860, 330)
    f.group(214, 40, 330, 236, "一次只看这一块：最多 9 根输入线", role="ctl")
    xs = [(236, 66), (236, 136), (236, 206), (352, 90), (352, 176), (464, 130)]
    names = ["nand2", "a21oi", "xor2", "o21ai", "nand2", "nor2"]
    for (x, y), n in zip(xs, names):
        f.box(x, y, 66, 36, n, role="hot" if n == "o21ai" else "comb", size=12.5, mono=True)
    for a, b in ((0, 3), (1, 3), (1, 4), (2, 4), (3, 5), (4, 5)):
        (x1, y1), (x2, y2) = xs[a], xs[b]
        off = {(0, 3): 10, (1, 3): 26, (1, 4): 10, (2, 4): 26, (3, 5): 10, (4, 5): 26}[a, b]
        mid = x2 - (22 if off == 10 else 12)
        f.wire((x1 + 66, y1 + 18), "h", mid, "v", y2 + off, "h", x2, role="comb", width=1.6)
    for y in (76, 94, 146, 164, 216, 234):
        f.wire((156, y), "h", 236, role="io", width=1.4)
    f.wire((530, 148), "h", 590, role="io", width=1.4)
    f.box(60, 60, 96, 186, role="io", dash=True)
    f.text(108, 148, "别的\n单元", 13, "f-ink2")
    f.box(592, 60, 96, 186, role="io", dash=True)
    f.text(640, 148, "别的\n单元", 13, "f-ink2")
    f.text(385, 296, "512 种输入全部记在表里：每根线一个 512 位的数", 12.5, "f-ink2")
    f.note(772, 104, "一步：\n挑一个单元，\n换成别的，\n接到已有的线上", role="hot", size=12)
    f.note(772, 214, "出口的 512 位\n没有变，\n才算数", role="mem", size=12)
    return f


# ───────────────────────── 3 换基以后的环 ─────────────────────────
@fig("structure_basis")
def basis():
    f = Fig(860, 316)
    f.text(210, 16, "原来的状态", 14, "f-ink", weight=700)
    f.box(40, 60, 90, 44, "M·d", "提前算好", role="comb")
    r = f.reg(160, 54, 62, 56, "w")
    x = f.adder(258, 82, 14, "⊕")
    c = f.reg(300, 54, 62, 56, "c")
    m = f.box(214, 156, 150, 52, "M·c", "452 个 1，一行最多 17 个", role="hot")
    f.wire((8, 82), "h", 40, role="data")
    f.text(16, 68, "d", 13, "t-data", mono=True, weight=700)
    f.wire((130, 82), "h", 160, role="data")
    f.wire(r.r, "h", 244, role="data")
    f.wire((272, 82), "h", 300, role="comb")
    f.wire(c.r, "h", 396, "v", 182, "h", 364, role="hot", width=2.4)
    f.wire(m.l, "h", 190, "v", 128, "h", 258, "v", 96, role="hot", width=2.4)
    f.text(210, 236, "环里是一大块异或，切不开：\n每个周期都要转完一圈", 12.5, "t-hot", weight=650)
    f.line(430, 14, 430, 300, role="line", width=1.2)
    f.text(650, 16, "换过基的状态 z：c = T·z", 14, "f-ink", weight=700)
    f.box(456, 60, 96, 44, "T⁻¹M·d", "切几级都行", role="comb")
    r = f.reg(582, 54, 62, 56, "w")
    x = f.adder(680, 82, 14, "⊕")
    z = f.reg(722, 54, 62, 56, "z")
    m = f.box(650, 156, 136, 52, "移一位", "14 处并上最高位", role="mem")
    f.wire((438, 82), "h", 456, role="data")
    f.wire((552, 82), "h", 582, role="data")
    f.wire(r.r, "h", 666, role="data")
    f.wire((694, 82), "h", 722, role="comb")
    f.wire(z.r, "h", 818, "v", 182, "h", 786, role="mem", width=2.4)
    f.wire(m.l, "h", 622, "v", 128, "h", 680, "v", 96, role="mem", width=2.4)
    f.text(650, 236, "一圈最多两个异或：并最高位，并 w；\n复杂的那一半在环外面", 12.5, "t-mem", weight=650)
    f.note(430, 288, "M 换成 T⁻¹·M·T，电路算的还是同一件事，只是状态换了一种写法", role="gold", size=12.5)
    return f


# ───────────────────────── 4 余数的树 ─────────────────────────
@fig("structure_mod3")
def mod3():
    f = Fig(860, 330)
    f.text(236, 14, "x 的 16 个四进制数字（画了 8 个）", 13, "f-ink2")
    y = 30
    for i, v in enumerate("21303120"):
        f.box(24 + i * 54, y, 42, 30, v, role="io", mono=True, size=14)
    lay = [(4, 24 + 21, 108, 96), (2, 24 + 75, 216, 166), (1, 24 + 183, 432, 236)]
    vals = [["0", "0", "1", "2"], ["0", "0"], ["0"]]
    prev = [24 + i * 54 + 21 for i in range(8)]
    py = y + 30
    for (n, x0, dx, yy), vv in zip(lay, vals):
        cur = []
        for k in range(n):
            a, b = prev[2 * k], prev[2 * k + 1]
            cx = (a + b) / 2
            f.adder(cx, yy + 14, 15, "+")
            f.wire((a, py), "v", py + 12, "h", cx - 8, "v", yy + 1, role="comb", width=1.5, arrow=False)
            f.wire((b, py), "v", py + 12, "h", cx + 8, "v", yy + 1, role="comb", width=1.5, arrow=False)
            f.text(cx + 30, yy + 20, vv[k], 13.5, "t-mem", weight=700, mono=True)
            cur.append(cx)
        prev, py = cur, yy + 29
    f.text(prev[0], 292, "余数", 13, "f-ink", weight=700)
    f.wire((prev[0], py), "v", 280, role="comb", width=1.6)
    f.line(470, 14, 470, 316, role="line", width=1.2)
    f.text(664, 14, "两根线能写四种样子，余数只有三种", 13.5, "f-ink", weight=700)
    f.grid(500, 34, [["两根线", "顺手的编码", "找到的一种"], ["00", "0", "2"], ["01", "1", "0"], ["10", "2", "1"], ["11", "0", "0"]], [90, 115, 115], rh=30)
    f.note(664, 222, "哪种样子表示哪个余数，外面看不见，随便换\n一个余数有两种写法时，写哪一种由电路挑", role="mem", size=12.5)
    f.note(664, 284, "整个电路的最后一步，才换回大家认得的样子", role="gold", size=12.5)
    return f


# ───────────────────────── 5 只管有人看的 ─────────────────────────
@fig("structure_view")
def view():
    f = Fig(860, 290)
    f.wire((14, 140), "h", 60, role="data", bus=True)
    f.text(30, 122, "指令", 12.5, "t-data", weight=700)
    f.wire((60, 140), "v", 76, "h", 110, role="data", bus=True)
    f.wire((60, 140), "v", 206, "h", 110, role="data", bus=True)
    a = f.box(110, 48, 150, 56, "原来的译码器", "什么都不许变", role="comb")
    b = f.box(110, 178, 150, 56, "省过的译码器", "没人看的位随便填", role="mem")
    v1 = f.box(340, 48, 170, 56, "view", "没有人看的位抹成 0", role="ctl", mono=True)
    v2 = f.box(340, 178, 170, 56, "view", "同一份", role="ctl", mono=True)
    f.wire(a.r, "h", 340, role="comb", bus=True)
    f.wire(b.r, "h", 340, role="mem", bus=True)
    f.text(300, 60, "51 位", 12, "f-ink2")
    f.text(300, 190, "51 位", 12, "f-ink2")
    q = f.box(610, 112, 110, 58, "51 位都相等？", role="gold", size=13)
    f.wire(v1.r, "h", 560, "v", 128, "h", 610, role="ctl", bus=True)
    f.wire(v2.r, "h", 560, "v", 154, "h", 610, role="ctl", bus=True)
    f.wire(q.r, "h", 780, role="gold")
    f.text(815, 141, "对所有\n2³² 条\n指令", 12.5, "f-ink", weight=650)
    f.note(425, 268, "view 写错一处，裁判就会放过错的译码器：它要照着处理器的源码写，再用整颗处理器跑一遍测试来核对", role="hot", size=12.5)
    return f


# ───────────────────────── 6 触发器里的二选一 ─────────────────────────
@fig("structure_scan")
def scan():
    f = Fig(860, 230)
    f.text(210, 16, "工具的做法：两个单元", 13.5, "f-ink", weight=700)
    m = f.mux(110, 62, 84, 30, labels=["b", "a"])
    d = f.reg(220, 72, 110, 64, "dfxtp_1", "触发器", mono=True)
    for (x, y), n in zip(m["i"], "ba"):
        f.wire((60, y), "h", x, role="data")
        f.text(50, y, n, 13, "t-data", mono=True, weight=700)
    f.wire(m["o"], "h", 220, role="comb")
    f.wire(d.r, "h", 376, role="seq")
    f.text(386, 104, "q", 13, "t-seq", mono=True, weight=700)
    f.wire((125, 186), "v", 142, role="ctl")
    f.text(125, 198, "s", 13, "t-ctl", mono=True, weight=700)
    f.text(270, 182, "多路器另算一个单元", 12.5, "f-ink2")
    f.line(430, 14, 430, 216, role="line", width=1.2)
    f.text(646, 16, "带扫描的触发器：二选一已经在里面", 13.5, "f-ink", weight=700)
    b = f.reg(560, 50, 170, 108, "", role="mem")
    f.text(645, 64, "sdfxtp_1", 13, "f-ink", mono=True, weight=700)
    m = f.mux(584, 76, 62, 26, labels=["b", "a"])
    f.box(668, 86, 46, 42, "存", role="seq", size=13)
    f.wire(m["o"], "h", 668, role="comb")
    for (x, y), n, p in zip(m["i"], "ba", ("D", "SCD")):
        f.wire((500, y), "h", x, role="data")
        f.text(490, y, n, 13, "t-data", mono=True, weight=700)
        f.text(532, y - 9, p, 11, "f-ink2", mono=True)
    f.wire((714, 107), "h", 778, role="seq")
    f.text(788, 107, "q", 13, "t-seq", mono=True, weight=700)
    f.wire((597, 186), "v", 134, role="ctl")
    f.text(597, 198, "s", 13, "t-ctl", mono=True, weight=700)
    f.text(618, 178, "SCE", 11, "f-ink2", mono=True, anchor="start")
    return f
