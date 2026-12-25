"""《比较、移位与 ALU》（alu）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("alu_cmp")
def cmp_lines():
    """两条数轴：同号相减装得下，异号相减可能绕回去。"""
    f = Fig(840, 312)
    X = lambda v: 420 + v * 1.42                                # noqa: E731

    def axis(y, head):
        f.text(24, y - 58, head, 14, "f-ink", anchor="start", weight=700)
        f.rect(X(-128), y - 15, X(127) - X(-128), 30, "f-mem", 6)
        f.wire((X(-262), y), "h", X(262), role="ink", width=1.4)
        for v in (-256, -128, 0, 127, 255):
            f.line(X(v), y - 5, X(v), y + 5, role="ink", width=1.4)
            f.text(X(v), y + 28, str(v), 11.5, "f-dim", mono=True)

    axis(92, "同号：100 − 30 = 70")
    f.text(X(-64), 60, "8 位有符号数装得下的范围", 11.5, "t-mem", weight=600)
    f.dot(X(70), 92, "data", 6)
    f.text(X(70), 65, "70", 13, "t-data", mono=True, weight=700)
    f.text(X(262), 58, "差的符号位可信", 12.5, "t-data", anchor="end", weight=650)

    y = 232
    axis(y, "异号：100 − (−100) = 200")
    f.dot(X(200), y, "hot", 6)
    f.text(X(200), y - 18, "200", 13, "t-hot", mono=True, weight=700)
    f.dot(X(-56), y, "hot", 6)
    f.text(X(-56), y - 27, "−56", 13, "t-hot", mono=True, weight=700)
    f.raw(f'<path d="M{X(196):g},{y + 9} C{X(150):g},{y + 74} {X(0):g},{y + 74} {X(-53):g},{y + 11}" class="f-wire s-hot" style="stroke-width:1.8" marker-end="url(#ah-hot)"/>')
    f.text(X(72), y + 50, "减去 256", 12, "t-hot", weight=650)
    f.text(X(262), y - 58, "差的符号位正好是反的", 12.5, "t-hot", anchor="end", weight=650)
    return f


@fig("alu_const")
def const_shift():
    """移位量写死是接线；移位量是信号就要选择器。"""
    f = Fig(840, 292)
    f.text(206, 20, "d >> 2：移位量写死，只是接线", 14.5, "f-ink", weight=700)
    cw, x0, y0, y1 = 38, 54, 62, 206
    top = f.cells(x0, y0, [(f"d{7 - k}", "data") for k in range(8)], cw=cw, h=30, size=12.5)
    bot = f.cells(x0, y1, [("0", "gold"), ("0", "gold")] + [(f"y{5 - k}", "data") for k in range(6)], cw=cw, h=30, size=12.5)
    for k in range(6):
        f.line(top[k].cx, y0 + 32, bot[k + 2].cx, y1 - 3, role="data", width=1.6, arrow=True)
    f.text(206, 254, "0 个门：每根线换一个位置，高位接 0", 12.5, "f-ink2")
    f.text(206, 274, "d1、d0 没有接到任何地方", 12.5, "f-ink2")
    f.line(420, 34, 420, 276, role="line", width=1.2)
    f.text(630, 20, "d >> n：移位量是信号，每一位都要选", 14.5, "f-ink", weight=700)
    m = f.mux(630, 44, h=190, w=36, n=8)
    for k in range(8):
        px, py = m["i"][k]
        f.wire((560, py), "h", px, role="data", width=1.5)
        f.text(550, py, f"d{k}", 12, "f-ink", mono=True, weight=600, anchor="end")
    f.wire(m["o"], "h", 720, role="data")
    f.text(734, m["o"][1], "y0", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((648, 256), "v", m["s"][1] + 2, role="ctl")
    f.text(662, 252, "n", 13, "t-ctl", mono=True, weight=700, anchor="start")
    f.text(630, 278, "这只是 y0。32 位就要 32 个三十二选一，共 992 个二选一", 12.5, "f-ink2")
    return f


@fig("alu_barrel")
def barrel():
    """10110110 >> 5：三层，移 1、移 2、移 4。"""
    f = Fig(840, 366)
    cw, x0 = 46, 262
    rows = ["10110110", "01011011", "01011011", "00000101"]
    fresh = [0, 1, 0, 4]                                         # 这一层从左边新补进来几位
    notes = [("输入 d", "", "io"), ("shamt[0] = 1", "这一层挪 1 位", "seq"), ("shamt[1] = 0", "这一层直通", "io"), ("shamt[2] = 1", "这一层挪 4 位", "seq")]
    shifts, ys = [1, 0, 4], [36, 126, 216, 306]
    cells = []
    for r, bits in enumerate(rows):
        cells.append(f.cells(x0, ys[r], [(b, "gold" if k < fresh[r] else "data" if b == "1" else "io") for k, b in enumerate(bits)], cw=cw, h=32, size=15))
        label, sub, role = notes[r]
        f.text(x0 - 20, ys[r] + (8 if sub else 16), label, 13, f"t-{role}" if r else "f-ink", anchor="end", mono=bool(r), weight=700)
        if sub:
            f.text(x0 - 20, ys[r] + 26, sub, 11.8, "f-ink2", anchor="end")
    for k in range(8):
        f.text(cells[0][k].cx, 24, str(7 - k), 11, "f-dim", mono=True)
    for r, sh in enumerate(shifts):
        for k in range(8 - sh):
            f.line(cells[r][k].cx, ys[r] + 34, cells[r + 1][k + sh].cx, ys[r + 1] - 3, role="seq" if sh else "io", width=1.5 if sh else 1.1, arrow=True)
    f.note(738, 126, "每层 8 个二选一：\n直通，还是斜着走", role="ctl", size=12)
    f.note(738, 216, "黄格子是\n从高位补进来的 0", role="gold", size=12)
    f.note(738, 322, "一共挪了\n1 + 4 = 5 位", role="data", size=12)
    f.text(x0 + 4 * cw, 356, "移位量 5 的二进制是 101：哪一位是 1，哪一层就挪", 12.5, "f-ink2")
    return f


@fig("alu_fill")
def fill():
    """同一个字节移 3 位的四种移法：差别只在空出来的位置补什么。"""
    f = Fig(840, 330)
    cw, x0 = 40, 236
    src = f.cells(x0, 34, [(b, "data" if b == "1" else "io") for b in "10110110"], cw=cw, h=30, size=14.5)
    for k in range(8):
        f.text(src[k].cx, 24, str(7 - k), 10.5, "f-dim", mono=True)
    f.text(x0 - 22, 49, "原来的数", 13, "f-ink", anchor="end", weight=700)
    f.text(x0 + 8 * cw + 22, 49, "当有符号数读是 −74", 12.2, "f-ink2", anchor="start")
    rows = [("左移  d << 3", "10110000", (5, 8), "右边空出来的补 0"),
            ("逻辑右移  d >> 3", "00010110", (0, 3), "左边补 0：当无符号数读，182 ÷ 8 = 22"),
            ("算术右移  d >>> 3", "11110110", (0, 3), "左边补符号位：−74 ÷ 8 向下取整 = −10"),
            ("循环右移 3 位", "11010110", (0, 3), "左边补的，就是右边掉出去的 110")]
    for i, (name, bits, (a, b), why) in enumerate(rows):
        y = 96 + i * 56
        f.text(x0 - 22, y + 15, name, 13, "f-ink", anchor="end", weight=700)
        f.cells(x0, y, [(c, "gold" if a <= k < b else "data" if c == "1" else "io") for k, c in enumerate(bits)], cw=cw, h=30, size=14.5)
        f.text(x0 + 8 * cw + 22, y + 15, why, 12.2, "f-ink2", anchor="start")
    f.text(420, 316, "黄格子是补进来的。四种移法里，没有掉出去的那几位走的路完全一样远，只是方向或补法不同", 12.2, "f-ink2")
    return f


@fig("alu_reverse")
def reverse():
    """左移 3 位 = 颠倒 → 右移 3 位 → 再颠倒。"""
    f = Fig(840, 338)
    cw, x0 = 42, 262
    rows = ["10110110", "01101101", "00001101", "10110000"]
    fresh = [(), (), (0, 1, 2), (5, 6, 7)]
    notes = ["d", "颠倒次序", "右移 3 位", "再颠倒回来 = d << 3"]
    ys = [26, 112, 198, 284]
    cells = []
    for r, bits in enumerate(rows):
        cells.append(f.cells(x0, ys[r], [(b, "gold" if k in fresh[r] else "data" if b == "1" else "io") for k, b in enumerate(bits)], cw=cw, h=30, size=14.5))
        f.text(x0 - 20, ys[r] + 15, notes[r], 13, "f-ink", anchor="end", weight=700, mono=r == 0)
    for r in (0, 2):
        for k in range(8):
            f.line(cells[r][k].cx, ys[r] + 32, cells[r + 1][7 - k].cx, ys[r + 1] - 3, role="io", width=1.1, arrow=True)
    for k in range(5):
        f.line(cells[1][k].cx, ys[1] + 32, cells[2][k + 3].cx, ys[2] - 3, role="seq", width=1.5, arrow=True)
    f.note(726, 84, "只是接线，不用门", role="io", size=12)
    f.note(726, 170, "借用右移的那一套选择器", role="seq", size=12)
    f.note(726, 256, "只是接线，不用门", role="io", size=12)
    return f


@fig("alu_struct")
def struct():
    """ALU 的四块和结果选择。"""
    f = Fig(840, 372)
    f.text(36, 82, "a", 16, "f-ink", mono=True, weight=700)
    f.text(36, 196, "b", 16, "f-ink", mono=True, weight=700)
    inv = f.box(170, 66, 112, 40, "sub ? ~b : b", role="ctl", mono=True, size=12)
    add = f.box(330, 28, 172, 88, "加法器", "a + b_eff + sub", role="comb", size=15)
    cmp_ = f.box(330, 136, 172, 48, "读标志：lt、ltu", role="comb", size=13.5)
    sh = f.box(330, 206, 172, 56, "移位器", "<<　>>　>>>", role="seq", size=14)
    lg = f.box(330, 284, 172, 56, "按位逻辑", "&　|　^", role="mem", size=14)
    ya, yb = 46, inv.cy
    f.wire((50, 82), "h", 96, role="data", bus=True, arrow=False)
    f.wire((96, ya), "v", lg.y + 16, role="data", bus=True, arrow=False, radius=0)
    for py in (ya, sh.y + 16, lg.y + 16):
        f.wire((96, py), "h", add.x, role="data", bus=True)
    f.dot(96, 82, "data", 4)
    f.dot(96, sh.y + 16, "data", 4)
    f.wire((50, 196), "h", 134, role="data", bus=True, arrow=False)
    f.wire((134, yb), "v", lg.y + 40, role="data", bus=True, arrow=False, radius=0)
    f.wire((134, yb), "h", inv.x, role="data", bus=True)
    f.wire(inv.r, "h", add.x, role="data", bus=True)
    f.dot(134, 196, "data", 4)
    for b_ in (sh, lg):
        f.wire((134, b_.y + 40), "h", b_.x, role="data", bus=True)
    f.dot(134, sh.y + 40, "data", 4)
    f.text(sh.x - 12, sh.y + 51, "低 5 位", 10.8, "t-data", anchor="end")
    f.wire(add.b, "v", cmp_.y, role="comb")
    f.text(add.cx + 10, 126, "进位、符号位", 11, "t-comb", anchor="start", weight=600)
    m = f.mux(624, 44, h=284, w=40, n=4, labels=["", "", "", ""])
    for b_, pin in ((add, 0), (cmp_, 1), (sh, 2), (lg, 3)):
        py = m["i"][pin][1]
        f.wire(b_.r, "h", 548 + (18 if pin in (1, 2) else 0), "v", py, "h", 624, role="data", bus=True)
    f.wire(m["o"], "h", 758, role="data", bus=True)
    f.text(776, m["o"][1], "y", 16, "f-ink", mono=True, weight=700)
    f.text(645, 186, "结\n果\n选\n择", 12.5, "t-ctl", weight=700)
    f.text(36, 356, "op", 16, "t-ctl", mono=True, weight=700)
    f.wire((58, 356), "h", 644, "v", m["s"][1] + 2, role="ctl")
    f.dot(226, 356, "ctl")
    f.wire((226, 356), "v", inv.y2, role="ctl")
    f.text(238, 122, "sub", 11.5, "t-ctl", mono=True, weight=700, anchor="start")
    return f


@fig("alu_select")
def select():
    """四选一：编号一层一层地选 / 独热每路一个与门。"""
    f = Fig(840, 306)
    f.text(200, 20, "用编号选：每一层看编号的一位", 14.5, "f-ink", weight=700)
    ys = [62, 106, 172, 216]
    for k, y in enumerate(ys):
        f.text(34, y, f"d{k}", 13, "f-ink", mono=True, weight=700)
    m0, m1 = f.mux(110, 48, h=72, w=26), f.mux(110, 158, h=72, w=26)
    for m, (a, b) in ((m0, (0, 1)), (m1, (2, 3))):
        for k, src in enumerate((a, b)):
            f.wire((50, ys[src]), "h", 78, "v", m["i"][k][1], "h", 110, role="data")
    m2 = f.mux(240, 98, h=82, w=26)
    f.wire(m0["o"], "h", 188, "v", m2["i"][0][1], "h", 240, role="data")
    f.wire(m1["o"], "h", 188, "v", m2["i"][1][1], "h", 240, role="data")
    f.wire(m2["o"], "h", 340, role="data")
    f.text(354, m2["o"][1], "y", 14, "f-ink", mono=True, weight=700)
    f.wire((123, 262), "v", m1["s"][1] + 2, role="ctl")
    f.wire((123, 158), "v", m0["s"][1] + 2, role="ctl")
    f.text(123, 274, "sel[0]", 12.5, "t-ctl", mono=True, weight=700)
    f.wire((253, 262), "v", m2["s"][1] + 2, role="ctl")
    f.text(253, 274, "sel[1]", 12.5, "t-ctl", mono=True, weight=700)
    f.line(420, 34, 420, 290, role="line", width=1.2)
    f.text(630, 20, "用独热线选：每一路自己有一个开关", 14.5, "f-ink", weight=700)
    gy = [46, 104, 162, 220]
    ors = f.box(690, 98, 54, 104, "或", role="comb", size=15)
    for k, y in enumerate(gy):
        g = f.gate("and", 570, y)
        f.text(494, g["a"][1], f"d{k}", 13, "f-ink", mono=True, weight=700, anchor="end")
        f.wire((502, g["a"][1]), "h", g["a"][0], role="data")
        f.text(494, g["b"][1], f"hot[{k}]", 12, "t-ctl", mono=True, weight=700, anchor="end")
        f.wire((502, g["b"][1]), "h", g["b"][0], role="ctl")
        f.wire(g["o"], "h", 640 + (16 if k in (1, 2) else 0), "v", 114 + k * 24, "h", 690, role="data")
    f.wire(ors.r, "h", 790, role="data")
    f.text(804, ors.cy, "y", 14, "f-ink", mono=True, weight=700)
    f.text(630, 278, "没选中的那几路全是 0，或在一起不影响结果", 12.5, "f-ink2")
    return f


@fig("alu_model")
def model():
    """参考模型抄设计 / 换一种算法。"""
    f = Fig(840, 262)
    for x, head, role, m1, m2, res, why in (
            (18, "模型抄自设计", "hot", "同一种写法", "同一个误解", "PASS", "错得一模一样，比不出来"),
            (430, "模型换一种算法", "mem", "照定义一步步算", "没有共用的写法", "FAIL", "两边不一致，错误现形")):
        f.group(x, 34, 392, 176, head, role=role, size=13)
        d = f.box(x + 28, 62, 142, 50, "设计", "运算符 >>>", role="comb", size=13.5)
        r = f.box(x + 28, 142, 142, 50, "参考模型", m1, role=role, size=13.5)
        c = f.box(x + 236, 100, 58, 52, "比较", role="ctl", size=13)
        f.wire(d.r, "h", x + 204, "v", c.y + 14, "h", c.x, role="data")
        f.wire(r.r, "h", x + 204, "v", c.y2 - 14, "h", c.x, role="data")
        f.wire(c.r, "h", x + 324, role=role)
        f.text(x + 352, 126, res, 14, f"t-{role}", mono=True, weight=700)
        f.text(x + 99, 127, m2, 11.2, f"t-{role}", weight=600)
        f.text(x + 196, 232, why, 13, f"t-{role}", weight=650)
    f.text(420, 254, "两张图里的设计是同一份写错了的 ALU", 12, "f-ink2")
    return f


@fig("alu_flags")
def flags():
    """有标志寄存器的机器 / RISC-V。"""
    f = Fig(840, 330)
    f.text(24, 20, "有标志寄存器：比较和跳转是两条指令", 14.5, "f-ink", anchor="start", weight=700)
    a = f.box(24, 44, 176, 46, "cmp a, b", role="comb", mono=True, size=14)
    x = f.box(332, 44, 176, 46, "add c, d", role="io", mono=True, size=14, dash=True)
    b = f.box(640, 44, 176, 46, "jl 目标", role="comb", size=14)
    f.wire(a.r, "h", x.x, role="ink")
    f.wire(x.r, "h", b.x, role="ink")
    fl = f.box(332, 128, 176, 40, "标志寄存器", role="hot", size=13.5)
    f.wire((a.cx, a.y2), "v", fl.cy, "h", fl.x, role="hot")
    f.text(222, fl.cy - 11, "写下标志", 11.5, "t-hot", weight=600)
    f.wire(fl.r, "h", b.cx, "v", b.y2, role="hot")
    f.text(618, fl.cy - 11, "读标志", 11.5, "t-hot", weight=600)
    f.wire((x.cx, x.y2), "v", fl.y, role="hot", dash=True)
    f.text(x.cx + 10, 109, "中间这条也会改写它", 11.5, "t-hot", anchor="start", weight=600)
    f.line(24, 192, 816, 192, role="line", width=1.2)
    f.text(24, 216, "RISC-V：比较和跳转是同一条指令，结果不留在任何地方", 14.5, "f-ink", anchor="start", weight=700)
    c = f.box(24, 242, 176, 46, "blt a, b, 目标", role="comb", size=14)
    d = f.box(332, 242, 176, 46, "add c, d, e", role="io", mono=True, size=14)
    e = f.box(640, 242, 176, 46, "slt t0, a, b", role="comb", mono=True, size=14)
    f.wire(c.r, "h", d.x, role="ink")
    f.wire(d.r, "h", e.x, role="ink")
    f.text(c.cx, 306, "比完就跳，用完就扔", 11.8, "f-ink2")
    f.text(d.cx, 306, "只写 c，别的什么都不动", 11.8, "f-ink2")
    f.text(e.cx, 306, "想留下比较结果，就写进普通寄存器", 11.8, "f-ink2")
    return f
