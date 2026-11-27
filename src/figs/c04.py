"""第 4 章的手绘图：全加器、行波进位、加减法器、桶形移位器、ALU、并行前缀。"""
from figlib import Fig
from reg import fig


@fig("c04_fa")
def fa():
    f = Fig(800, 214)
    box = f.box(150, 44, 150, 96, "全加器", "数一数有几个 1", role="comb", size=15)
    for k, name in enumerate(["a", "b", "cin"]):
        y = 62 + k * 30
        f.text(96, y, name, 14, "f-ink", mono=True, weight=700, anchor="end")
        f.wire((104, y), "h", box.x, role="data")
    f.wire((300, 72), "h", 352, role="seq")
    f.wire((300, 112), "h", 352, role="data")
    f.text(360, 72, "cout", 14, "f-ink", mono=True, weight=700, anchor="start")
    f.text(360, 112, "sum", 14, "f-ink", mono=True, weight=700, anchor="start")
    f.text(404, 72, "权 2", 11.5, "t-seq", anchor="start", weight=650)
    f.text(398, 112, "权 1", 11.5, "t-data", anchor="start", weight=650)
    f.text(225, 166, "三个 1 位数相加，和在 0 到 3 之间", 12.5, "f-ink2")
    f.text(225, 186, "正好用两位 {cout, sum} 表示", 12.5, "f-ink2")
    rows = [("0 + 0 + 0", "0", "0", "0"), ("1 + 0 + 0", "1", "0", "1"), ("1 + 1 + 0", "2", "1", "0"), ("1 + 1 + 1", "3", "1", "1")]
    x0 = 480
    f.text(x0 + 46, 30, "a + b + cin", 11.5, "f-dim", mono=True)
    f.text(x0 + 150, 30, "有几个 1", 11.5, "f-dim")
    f.text(x0 + 226, 30, "cout", 11.5, "f-dim", mono=True)
    f.text(x0 + 276, 30, "sum", 11.5, "f-dim", mono=True)
    for i, (expr, n, c, s) in enumerate(rows):
        y = 50 + i * 38
        f.rect(x0 - 8, y, 310, 30, "f-paper", 7)
        f.text(x0 + 46, y + 15, expr, 13, "f-ink", mono=True, weight=600)
        f.text(x0 + 150, y + 15, n, 14, "f-ink", mono=True, weight=700)
        f.cells(x0 + 211, y + 3, [(c, "seq")], cw=30, h=24, size=13.5)
        f.cells(x0 + 261, y + 3, [(s, "data")], cw=30, h=24, size=13.5)
    return f


@fig("c04_ripple")
def ripple():
    f = Fig(800, 252)
    a, b = "0111", "0001"
    carries = ["0", "1", "1", "1", "0"]          # c0..c4
    sums = "1000"
    xs = [600, 450, 300, 150]                    # bit 0 在最右
    for i, x in enumerate(xs):
        box = f.box(x, 92, 110, 62, f"全加器 {i}", role="comb", size=13.5)
        f.text(x + 30, 46, f"a{i}", 11.5, "f-dim", mono=True)
        f.text(x + 80, 46, f"b{i}", 11.5, "f-dim", mono=True)
        f.cells(x + 16, 54, [(a[3 - i], "io")], cw=28, h=24, size=13.5)
        f.cells(x + 66, 54, [(b[3 - i], "io")], cw=28, h=24, size=13.5)
        f.wire((x + 30, 78), "v", 92, width=1.3)
        f.wire((x + 80, 78), "v", 92, width=1.3)
        f.wire((x + 55, 154), "v", 184, role="data", width=1.5)
        f.cells(x + 41, 186, [(sums[3 - i], "data")], cw=28, h=24, size=13.5)
        f.text(x + 55, 224, f"s{i}", 11.5, "f-dim", mono=True)
        # 进位从右往左
        f.wire((x, 123), "h", x - 40, role="hot" if carries[i + 1] == "1" else "io", width=2.4 if carries[i + 1] == "1" else 1.5)
        f.text(x - 20, 108, f"c{i + 1}={carries[i + 1]}", 11.5, "t-hot" if carries[i + 1] == "1" else "f-dim", mono=True, weight=700)
    f.wire((752, 123), "h", 710, role="io", width=1.5)
    f.text(760, 123, "cin=0", 11.5, "f-dim", mono=True, anchor="start", weight=700)
    f.text(96, 123, "cout", 11.5, "f-dim", mono=True, anchor="end", weight=700)
    f.text(400, 18, "0111 + 0001 = 1000：最低位产生的进位，要一级一级传到最高位", 13.5, "f-ink", weight=650)
    f.text(400, 244, "红色是这次加法里进位走过的路。位数越多，这条路越长。", 12, "f-ink2")
    return f


@fig("c04_addsub")
def addsub():
    f = Fig(800, 236)
    add = f.box(430, 56, 170, 112, "N 位加法器", "a + b_eff + cin", role="comb", size=15)
    f.text(96, 84, "a", 15, "f-ink", mono=True, weight=700)
    f.wire((110, 84), "h", add.x, role="data", bus=True)
    f.text(96, 140, "b", 15, "f-ink", mono=True, weight=700)
    inv = f.box(200, 116, 150, 48, "sub ? ~b : b", role="ctl", mono=True, size=13)
    f.wire((110, 140), "h", inv.x, role="data", bus=True)
    f.wire(inv.r, "h", add.x, role="data", bus=True)
    f.text(390, 128, "b_eff", 11.5, "t-data", mono=True, weight=700)
    f.text(96, 208, "sub", 15, "t-ctl", mono=True, weight=700)
    f.wire((116, 208), "h", 275, "v", inv.y2, role="ctl")
    f.dot(275, 208, "ctl")
    f.wire((275, 208), "h", 515, "v", add.y2, role="ctl")
    f.text(560, 190, "cin = sub", 11.5, "t-ctl", mono=True, weight=700)
    f.wire((600, 92), "h", 668, role="data", bus=True)
    f.text(676, 92, "y", 15, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((600, 136), "h", 668, role="seq")
    f.text(676, 136, "carry", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.note(400, 22, "a − b  =  a + (−b)  =  a + ~b + 1        按位取反由一排异或门完成，“+1”借用加法器的 cin", role="gold", size=12.5)
    return f


@fig("c04_barrel")
def barrel():
    f = Fig(800, 330)
    cw, x0 = 44, 250
    rows = ["10110110", "01011011", "01011011", "00000101"]       # d，>>1，(不移 2)，>>4
    notes = [("输入 d", "", "io"), ("shamt[0] = 1", "右移 1 位", "seq"), ("shamt[1] = 0", "不动", "io"), ("shamt[2] = 1", "右移 4 位", "seq")]
    shifts = [1, 0, 4]
    ys = [34, 116, 198, 280]
    cells = []
    for r, bits in enumerate(rows):
        cells.append(f.cells(x0, ys[r], [(b, "data" if b == "1" else "io") for b in bits], cw=cw, h=32, size=15))
        label, sub, role = notes[r]
        f.text(x0 - 18, ys[r] + (9 if sub else 16), label, 13, f"t-{role}" if r else "f-ink", anchor="end", mono=bool(r), weight=700)
        if sub:
            f.text(x0 - 18, ys[r] + 26, sub, 11.5, "f-ink2", anchor="end")
    for k in range(8):
        f.text(cells[0][k].cx, 22, str(7 - k), 10.5, "f-dim", mono=True)
    for r, sh in enumerate(shifts):
        for k in range(8):
            dst = k + sh
            if dst > 7:
                continue
            f.line(cells[r][k].cx, ys[r] + 34, cells[r + 1][dst].cx, ys[r + 1] - 3, role="seq" if sh else "io", width=1.4 if sh else 1.1, arrow=True)
        if sh:
            f.text(x0 + (sh - 1) * cw / 2 + 2, ys[r] + 58, "补 0", 10.5, "f-dim")
    f.note(706, 132, "每一层是 8 个二选一\n选“直通”还是“斜着走”", role="gold", size=12)
    f.note(706, 296, "1 + 4 = 5\n10110110 >> 5", role="gold", size=12)
    f.text(x0 + 4 * cw, 324, "三层就能凑出 0 到 7 的任意移位量；32 位需要五层", 12.5, "f-ink2")
    return f


@fig("c04_alu")
def alu():
    f = Fig(800, 344)
    f.text(40, 76, "a", 16, "f-ink", mono=True, weight=700)
    f.text(40, 182, "b", 16, "f-ink", mono=True, weight=700)
    inv = f.box(170, 62, 104, 40, "sub ? ~b : b", role="ctl", mono=True, size=11.5)
    add = f.box(318, 26, 150, 84, "33 位加法器", "a + b_eff + sub", role="comb", size=14)
    cmp_ = f.box(318, 128, 150, 44, "比较", "lt · ltu", role="comb", size=13.5)
    sh = f.box(318, 190, 150, 52, "移位器", "<<  >>  >>>", role="seq", size=13.5)
    lg = f.box(318, 260, 150, 52, "按位逻辑", "&  |  ^", role="mem", size=13.5)
    # a：一根竖着的主干，分到加法器、移位器、逻辑单元
    f.wire((54, 76), "h", 96, role="data", bus=True, arrow=False)
    f.wire((96, 42), "v", lg.y + lg.h * 0.3, role="data", bus=True, arrow=False, radius=0)
    for py in (42, sh.y + sh.h * 0.3, lg.y + lg.h * 0.3):
        f.wire((96, py), "h", add.x, role="data", bus=True)
    f.dot(96, 76, "data")
    f.dot(96, sh.y + sh.h * 0.3, "data")
    # b：另一根主干，先经过“是否取反”再进加法器
    f.wire((54, 182), "h", 132, role="data", bus=True, arrow=False)
    f.wire((132, inv.cy), "v", lg.y + lg.h * 0.72, role="data", bus=True, arrow=False, radius=0)
    f.wire((132, inv.cy), "h", inv.x, role="data", bus=True)
    f.wire(inv.r, "h", add.x, role="data", bus=True)
    f.dot(132, 182, "data")
    for b_, frac in ((sh, 0.72), (lg, 0.72)):
        py = b_.y + b_.h * frac
        f.wire((132, py), "h", b_.x, role="data", bus=True)
    f.dot(132, sh.y + sh.h * 0.72, "data")
    # 加法器 → 比较
    f.wire((393, 110), "v", cmp_.y, role="comb")
    f.text(438, 119, "进位、符号位", 10.5, "t-comb", weight=600)
    # 结果选择
    m = f.mux(580, 40, h=264, w=36, n=4, labels=["", "", "", ""])
    for b_, pin in ((add, 0), (cmp_, 1), (sh, 2), (lg, 3)):
        py = m["i"][pin][1]
        f.wire(b_.r, "h", 520 + pin * 10, "v", py, "h", 580, role="data", bus=True)
    f.wire(m["o"], "h", 700, role="data", bus=True)
    f.text(716, m["o"][1], "y", 16, "f-ink", mono=True, weight=700)
    f.text(598, 172, "结\n果\n选\n择", 12, "t-ctl", weight=700)
    f.text(40, 326, "op", 16, "t-ctl", mono=True, weight=700)
    f.wire((62, 326), "h", 598, "v", m["s"][1], role="ctl")
    f.dot(222, 326, "ctl")
    f.wire((222, 326), "v", inv.y2, role="ctl")
    f.text(244, 116, "sub", 11, "t-ctl", mono=True, weight=700)
    f.note(710, 300, "加、减、SLT、SLTU\n共用同一个加法器", role="gold", size=11.5)
    return f


@fig("c04_prefix")
def prefix():
    f = Fig(800, 300)
    n, levels = 8, 3
    x0, dx, y0, dy = 196, 62, 52, 62
    X = lambda i: x0 + (n - 1 - i) * dx           # noqa: E731  bit 0 在最右
    Y = lambda k: y0 + k * dy                     # noqa: E731
    for i in range(n):
        f.text(X(i), 22, f"bit {i}", 11, "f-dim", mono=True)
    for k in range(levels + 1):
        label = "g、p（每一位）" if k == 0 else f"第 {k} 层：段长 {1 << k}"
        f.text(x0 - 46, Y(k), label, 12, "f-ink2" if k else "f-ink", anchor="end", weight=600)
    for k in range(levels):
        for i in range(n):
            f.line(X(i), Y(k) + 9, X(i), Y(k + 1) - 9, role="io", width=1.2)
            if i >= (1 << k):
                f.line(X(i - (1 << k)), Y(k) + 9, X(i) + 6, Y(k + 1) - 9, role="seq", width=1.5, arrow=True)
    for k in range(levels + 1):
        for i in range(n):
            merged = k > 0 and i >= (1 << (k - 1))
            f.raw(f'<circle cx="{X(i)}" cy="{Y(k)}" r="9" class="f-{"seq" if merged else "io"}" stroke-width="1.4"/>')
    for i in range(n):
        f.text(X(i), Y(levels) + 28, f"c{i + 1}", 11.5, "t-seq", mono=True, weight=700)
    f.note(718, 110, "橙色节点把两段\n合并成一段：\n段长每层翻一倍", role="gold", size=11.5)
    f.text(400, 290, "8 位只要 3 层合并，就同时得到全部进位；行波进位要一位一位地传 8 次", 12.5, "f-ink2")
    return f
