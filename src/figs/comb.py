"""“选择与译码”一章（comb）的手绘图。"""
from figlib import Fig
from reg import fig


def _code(f, x, y, lines, lh=20, size=12.5, dim=()):
    for i, s in enumerate(lines):
        f.text(x, y + i * lh, s, size, "f-dim" if i in dim else "f-ink", anchor="start", mono=True, weight=500, extra='xml:space="preserve"')


@fig("comb_block")
def block():
    """过程块的含义：任何一个输入变化 → 从头到尾算一遍 → 只有最后的值送出去。"""
    f = Fig(840, 250)
    f.box(262, 44, 316, 150, "", role="comb", rx=12)
    f.text(278, 62, "always_comb begin", 13, "f-ink", anchor="start", mono=True, weight=650)
    f.text(278, 178, "end", 13, "f-ink", anchor="start", mono=True, weight=650)
    _code(f, 326, 90, ["t = a & b;", "y = t;", "if (sel) y = ~t;"], lh=30, size=13.5)
    for k in range(3):
        f.badge(302, 90 + k * 30, str(k + 1), role="comb", r=10)
    f.wire((552, 82), "v", 162, role="comb", width=2)
    f.text(540, 122, "依\n次\n读", 11.5, "t-comb", weight=650, lh=1.25)
    for k, name in enumerate(["a", "b", "sel"]):
        y = 84 + k * 36
        f.text(120, y, name, 14, "f-ink", mono=True, weight=700, anchor="end")
        f.wire((130, y), "h", 260, role="data", width=2)
    f.wire((578, 119), "h", 700, role="data", width=2)
    f.text(712, 119, "y", 14, "f-ink", mono=True, weight=700, anchor="start")
    f.text(194, 62, "任何一个变了", 12, "t-data", weight=650)
    f.text(194, 180, "就把整块重算一遍", 12, "t-data", weight=650)
    f.text(640, 98, "算完之后的值", 12, "t-data", weight=650)
    f.text(640, 140, "中途的值外面看不见", 12, "f-ink2")
    f.text(420, 226, "从头算到尾不占用仿真时间；综合出来是一块一直在工作的门，没有“第几行”", 12.5, "f-ink2")
    return f


@fig("comb_override")
def override():
    """并列的几个 if：后写的优先；if / else if：先写的优先。"""
    f = Fig(840, 334)
    f.text(212, 22, "几个并列的 if：写在最后的优先", 14.5, "f-ink", weight=700)
    f.rect(36, 42, 352, 74, "f-paper", 10)
    _code(f, 52, 59, ["y = d;", "if (c1) y = a;", "if (c2) y = b;"])
    m1 = f.mux(132, 164, h=70, labels=["0", "1"])
    m2 = f.mux(266, 175.7, h=70, labels=["0", "1"])
    for name, (px, py) in (("d", m1["i"][0]), ("a", m1["i"][1])):
        f.text(66, py, name, 14, "f-ink", mono=True, weight=700)
        f.wire((78, py), "h", px, role="data", arrow=False)
    f.wire(m1["o"], "h", m2["i"][0][0], role="data", arrow=False)
    f.text(196, m2["i"][1][1] + 20, "b", 14, "f-ink", mono=True, weight=700)
    f.wire((208, m2["i"][1][1] + 20), "h", 236, "v", m2["i"][1][1], "h", m2["i"][1][0], role="data", arrow=False)
    f.wire(m2["o"], "h", 356, role="data")
    f.text(368, m2["o"][1], "y", 14, "f-ink", mono=True, weight=700)
    f.wire((145, 270), "v", m1["s"][1], role="ctl", arrow=False)
    f.text(145, 282, "c1", 13, "t-ctl", mono=True, weight=700)
    f.wire((279, 282), "v", m2["s"][1], role="ctl", arrow=False)
    f.text(279, 294, "c2", 13, "t-ctl", mono=True, weight=700)
    f.text(212, 318, "c1、c2 都成立时，y = b", 13, "t-gold", weight=650)
    f.line(420, 14, 420, 322, role="line", width=1.2, dash=True)
    f.text(634, 22, "if / else if：写在最前的优先", 14.5, "f-ink", weight=700)
    f.rect(458, 42, 352, 74, "f-paper", 10)
    _code(f, 474, 59, ["if      (c1) y = a;", "else if (c2) y = b;", "else         y = d;"])
    m1 = f.mux(554, 164, h=70, labels=["0", "1"])
    m2 = f.mux(688, 175.7, h=70, labels=["0", "1"])
    for name, (px, py) in (("d", m1["i"][0]), ("b", m1["i"][1])):
        f.text(488, py, name, 14, "f-ink", mono=True, weight=700)
        f.wire((500, py), "h", px, role="data", arrow=False)
    f.wire(m1["o"], "h", m2["i"][0][0], role="data", arrow=False)
    f.text(618, m2["i"][1][1] + 20, "a", 14, "f-ink", mono=True, weight=700)
    f.wire((630, m2["i"][1][1] + 20), "h", 658, "v", m2["i"][1][1], "h", m2["i"][1][0], role="data", arrow=False)
    f.wire(m2["o"], "h", 778, role="data")
    f.text(790, m2["o"][1], "y", 14, "f-ink", mono=True, weight=700)
    f.wire((567, 270), "v", m1["s"][1], role="ctl", arrow=False)
    f.text(567, 282, "c2", 13, "t-ctl", mono=True, weight=700)
    f.wire((701, 282), "v", m2["s"][1], role="ctl", arrow=False)
    f.text(701, 294, "c1", 13, "t-ctl", mono=True, weight=700)
    f.text(634, 318, "c1、c2 都成立时，y = a", 13, "t-gold", weight=650)
    return f


@fig("comb_ifcase")
def ifcase():
    f = Fig(840, 330)
    f.text(212, 22, "if / else if：排着队的选择器", 14.5, "f-ink", weight=700)
    f.rect(36, 42, 352, 94, "f-paper", 10)
    _code(f, 52, 59, ["if      (sel == 2'd0) y = d0;", "else if (sel == 2'd1) y = d1;", "else if (sel == 2'd2) y = d2;", "else                  y = d3;"])
    xs, ys = [104, 202, 300], [160, 170.33, 180.67]
    ms = [f.mux(x, y, h=62, w=24, labels=["", ""]) for x, y in zip(xs, ys)]
    names = [("d3", "d2"), (None, "d1"), (None, "d0")]
    for k, m in enumerate(ms):
        a, b = names[k]
        if a:
            f.text(48, m["i"][0][1], a, 13.5, "f-ink", mono=True, weight=700)
            f.wire((62, m["i"][0][1]), "h", m["i"][0][0], role="data", arrow=False)
            f.text(48, m["i"][1][1], b, 13.5, "f-ink", mono=True, weight=700)
            f.wire((62, m["i"][1][1]), "h", m["i"][1][0], role="data", arrow=False)
        else:
            px, py = m["i"][1]
            f.text(px - 26, py + 36, b, 13.5, "f-ink", mono=True, weight=700)
            f.wire((px - 26, py + 25), "v", py, "h", px, role="data", arrow=False)
        f.wire((m["s"][0], 268), "v", m["s"][1], role="ctl", arrow=False)
        f.text(m["s"][0], 280, f"=={2 - k}?", 11.5, "t-ctl", mono=True, weight=700)
    for a, b in ((ms[0], ms[1]), (ms[1], ms[2])):
        f.wire(a["o"], "h", b["i"][0][0], role="data", arrow=False)
    f.wire(ms[2]["o"], "h", 366, role="data")
    f.text(378, ms[2]["o"][1], "y", 14, "f-ink", mono=True, weight=700)
    f.text(212, 312, "d3 要穿过三个选择器，d0 只穿过一个", 12.5, "t-gold", weight=650)
    f.line(420, 14, 420, 318, role="line", width=1.2, dash=True)
    f.text(634, 22, "case：并排的几路", 14.5, "f-ink", weight=700)
    f.rect(458, 42, 352, 94, "f-paper", 10)
    _code(f, 474, 55, ["case (sel)", "    2'd0:    y = d0;", "    2'd1:    y = d1;", "    2'd2:    y = d2;", "    default: y = d3;"], lh=17)
    m = f.mux(610, 152, h=112, w=32, n=4)
    for k, (px, py) in enumerate(m["i"]):
        f.text(540, py, f"d{k}", 13.5, "f-ink", mono=True, weight=700, anchor="end")
        f.wire((550, py), "h", px, role="data", arrow=False)
    f.wire(m["o"], "h", 716, role="data")
    f.text(728, m["o"][1], "y", 14, "f-ink", mono=True, weight=700)
    f.wire((626, 278), "v", m["s"][1], role="ctl", arrow=False)
    f.text(626, 289, "sel", 13, "t-ctl", mono=True, weight=700)
    f.text(634, 312, "四路到输出一样远", 12.5, "t-gold", weight=650)
    return f


@fig("comb_latch")
def latch():
    f = Fig(840, 330)
    case = f.box(18, 106, 112, 48, "case (op)", role="ctl", mono=True, size=13.5)
    rows = [("2'b00: y = a + b;", "comb"), ("2'b01: y = a - b;", "comb"), ("2'b10: y = a & b;", "comb"), ("2'b11: 没有写", "hot")]
    for i, (s, role) in enumerate(rows):
        y = 24 + i * 52
        b = f.box(190, y, 206, 38, s, role=role, mono=True, size=13, weight=600, dash=role == "hot")
        f.wire(case.r, "h", 148 if role == "hot" else 164, "v", b.cy, "h", b.x, role=role)
    f.text(74, 90, "op 有四种取值", 12, "f-ink2")
    steps = [("走这条路时，y 没有被赋值", "hot"), ("语言规定：没有被赋值，就保持原来的值", "gold"), ("要保持，就要有东西记着：放进一个锁存器", "seq")]
    prev = None
    for i, (s, role) in enumerate(steps):
        b = f.box(488, 24 + i * 68, 330, 44, s, role=role, size=13.5, weight=650)
        if prev:
            f.wire(prev.b, "v", b.y, role=role)
        prev = b
    f.wire((396, 199), "h", 440, "v", 46, "h", 488, role="hot")
    f.rect(190, 256, 628, 54, "f-mem", 10, 'stroke-width="1.5"')
    f.text(504, 273, "修法：补上 default 分支，或者在 case 之前先给 y 一个默认值", 13.5, "f-ink", weight=650)
    f.text(504, 295, "不管走哪条路，y 都被赋过值，就是纯粹的组合逻辑", 12.5, "f-ink2")
    return f


@fig("comb_recipe")
def recipe():
    f = Fig(840, 214)
    steps = [("列出输入输出", "名字、几位\n每个值代表什么", "io"), ("写条件表", "一行一种情况\n谁优先写在前面", "ctl"), ("给默认值", "每个输出都给\n选最“安静”的那个", "mem"),
             ("写分支", "分先后用 if\n平等用 case", "comb"), ("检查", "每条路都赋值了吗\n16 行全部试一遍", "data")]
    w, gap = 144, 24
    x0 = (840 - 5 * w - 4 * gap) / 2
    for i, (name, sub, role) in enumerate(steps):
        x = x0 + i * (w + gap)
        f.box(x, 58, w, 108, "", role=role, rx=12)
        f.badge(x + 20, 58, str(i + 1), role=role, r=12)
        f.text(x + w / 2, 88, name, 15.5, "f-ink", weight=700)
        f.text(x + w / 2, 130, sub, 12, "f-ink2", lh=1.6)
        if i < 4:
            f.wire((x + w + 2, 112), "h", x + w + gap - 2, width=2)
    f.text(420, 22, "从一句话到组合逻辑", 14.5, "f-ink", weight=700)
    f.text(420, 194, "前两步在纸上做，第 3、4 步才写代码。步骤走全了，锁存器就没有机会出现", 12.5, "f-ink2")
    return f


@fig("comb_decoder")
def decoder():
    f = Fig(840, 168)
    f.cells(40, 64, list("101"), cw=34, h=36, role="ctl", size=15)
    f.text(91, 48, "sel = 5", 13, "t-ctl", mono=True, weight=700)
    dec = f.box(206, 46, 152, 72, "3-8 译码器", "dec3to8", role="comb")
    f.wire((142, 82), "h", dec.x, role="ctl", bus=True)
    f.wire((282, 154), "v", dec.y2, role="ctl")
    f.text(322, 146, "en = 1", 12.5, "t-ctl", mono=True, weight=700)
    out = f.cells(446, 64, [(b, "seq" if b == "1" else "io") for b in "00100000"], cw=42, h=36, size=15)
    for k, c in enumerate(out):
        f.text(c.cx, 48, f"y[{7 - k}]", 11, "f-dim", mono=True)
    f.wire(dec.r, "h", 442, role="comb", bus=True)
    f.text(614, 126, "独热码：8 根线里恰好一根为 1", 13, "f-ink", weight=650)
    f.text(614, 148, "存储器的片选、寄存器堆的写使能，都是这样产生的", 12, "f-ink2")
    return f


@fig("comb_prio")
def prio():
    f = Fig(840, 186)
    bits = "00101100"
    cw, x0 = 48, 116
    cells = f.cells(x0, 62, [(b, "seq" if k == 2 else "data" if b == "1" else "io") for k, b in enumerate(bits)], cw=cw, h=40, size=16)
    for k, c in enumerate(cells):
        f.text(c.cx, 50, str(7 - k), 11, "f-dim", mono=True)
    f.text(x0 - 14, 82, "req", 15, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((x0 + 8 * cw, 30), "h", x0, role="io", width=1.6)
    f.text(x0 + 4 * cw, 16, "for 从第 0 位扫到第 7 位，后写的覆盖先写的", 12.5, "f-ink2")
    f.brace(cells[4].x + 4, cells[5].x2 - 4, 108, "也在请求，被更高的位盖住了", up=False, role="data", size=12)
    f.wire((cells[2].cx, 102), "v", 160, "h", 560, "v", 82, "h", 610, role="seq")
    f.box(610, 50, 176, 64, "idx = 5", "valid = 1", role="seq", mono=True, size=15)
    f.text(698, 134, "一个请求都没有时 valid = 0", 12, "f-ink2")
    return f


@fig("comb_ohmux")
def ohmux():
    f = Fig(840, 306)
    hot, data = [0, 1, 0, 0], ["8'h10", "8'h21", "8'h32", "8'h43"]
    orr = f.gate("or", 520, 114, s=1.5)
    for k in range(4):
        y = 30 + k * 62
        on = hot[k]
        g = f.gate("and", 300, y, role="comb" if on else "io")
        f.text(96, y + 9.5, f"d[{k}] = {data[k]}", 12.5, "f-ink" if on else "f-dim", mono=True, weight=650)
        f.wire((160, g["a"][1]), "h", g["a"][0], role="data" if on else "io", bus=bool(on), arrow=False)
        f.text(200, y + 30, f"hot[{k}] = {on}", 12.5, "t-ctl" if on else "f-dim", mono=True, weight=700)
        f.wire((250, y + 30), "h", 274, "v", g["b"][1], "h", g["b"][0], role="ctl" if on else "io", arrow=False)
        ty = 118 + k * 14.4
        f.wire(g["o"], "h", 440 - abs(k - 1.5) * 18, "v", ty, "h", orr["a"][0] + 4, role="data" if on else "io", bus=bool(on), arrow=False)
        f.text(382, g["o"][1] - 12, "8'h21" if on else "0", 11.5, "t-data" if on else "f-dim", mono=True, weight=700)
    f.wire(orr["o"], "h", 668, role="data", bus=True)
    f.text(680, orr["o"][1], "y = 8'h21", 13.5, "f-ink", mono=True, weight=700, anchor="start")
    f.text(630, 210, "hot 只有一位是 1，", 12.5, "f-ink2")
    f.text(630, 230, "所以“或”到一起不会打架", 12.5, "f-ink2")
    f.text(420, 288, "每一路先经过一扇门：hot 为 1 放行，为 0 变成全 0", 12.5, "f-ink2")
    return f


@fig("comb_pop")
def pop():
    f = Fig(840, 344)
    f.text(212, 22, "从头加到尾：一条链", 14.5, "f-ink", weight=700)
    for k in range(8):
        f.text(50 + k * 46, 50, f"d{k}", 12, "f-ink2", mono=True, weight=650)
    prev = (50, 60)
    for k in range(1, 8):
        x, y = 50 + k * 46, 82 + (k - 1) * 33
        a = f.adder(x, y, r=11)
        f.wire((x, 60), "v", y - 11, role="io", arrow=False, width=1.3)
        if k == 1:
            f.wire(prev, "v", y, "h", a["l"][0], role="data", arrow=False)
        else:
            f.wire(prev, "v", y, "h", a["l"][0], role="data", arrow=False)
        prev = a["b"]
    f.wire(prev, "v", 316, role="data")
    f.text(388, 312, "n", 14, "f-ink", mono=True, weight=700)
    f.text(160, 300, "8 个数要穿过 7 个加法器", 12.5, "t-gold", weight=650)
    f.line(440, 14, 440, 330, role="line", width=1.2, dash=True)
    f.text(640, 22, "两两相加：一棵树", 14.5, "f-ink", weight=700)
    xs = [472 + k * 46 for k in range(8)]
    for k, x in enumerate(xs):
        f.text(x, 50, f"d{k}", 12, "f-ink2", mono=True, weight=650)
    level, y = [(x, 60) for x in xs], 112
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            (xa, ya), (xb, yb) = level[i], level[i + 1]
            x = (xa + xb) / 2
            f.line(xa, ya, x - 7, y - 10, role="data", width=1.5)
            f.line(xb, yb, x + 7, y - 10, role="data", width=1.5)
            f.adder(x, y, r=12)
            nxt.append((x, y + 12))
        level, y = nxt, y + 72
    f.wire(level[0], "v", 316, role="data")
    f.text(level[0][0] + 16, 316, "n", 14, "f-ink", mono=True, weight=700)
    f.text(724, 300, "只要穿过 3 个", 12.5, "t-gold", weight=650)
    return f


@fig("comb_loop")
def loop():
    f = Fig(840, 156)
    g = f.gate("and", 210, 40)
    f.text(152, g["a"][1], "en", 14, "f-ink", mono=True, weight=700)
    f.wire((168, g["a"][1]), "h", g["a"][0], role="data", arrow=False)
    f.wire(g["o"], "h", 366, role="data")
    f.text(378, g["o"][1], "y", 14, "f-ink", mono=True, weight=700)
    f.dot(318, g["o"][1], "hot")
    f.wire((318, g["o"][1]), "v", 114, "h", 280, role="hot", arrow=False)
    f.raw('<path d="M280,102 L254,114 L280,126 Z" class="f-hot" stroke-width="1.5" stroke-linejoin="round"/>')
    f.raw('<circle cx="249.5" cy="114" r="3.6" class="f-hot" stroke-width="1.5"/>')
    f.wire((246, 114), "h", 186, "v", g["b"][1], "h", g["b"][0], role="hot")
    f.text(264, 142, "~y", 12.5, "t-hot", mono=True, weight=700)
    f.text(450, 34, "assign y = en & ~y;", 14, "f-ink", anchor="start", mono=True, weight=650)
    f.text(450, 66, "en = 0：y 就是 0，相安无事", 13, "f-ink2", anchor="start")
    f.text(450, 90, "en = 1：y 必须等于自己的反面，没有答案", 13, "t-hot", anchor="start", weight=650)
    f.text(450, 114, "真实的门有延迟，于是它一直翻来翻去", 13, "f-ink2", anchor="start")
    return f
