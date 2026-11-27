"""第 3 章的手绘图：if 链与 case、锁存器的由来、优先编码器、译码器、组合环。"""
from figlib import Fig
from reg import fig


def _code(f, x, y, lines, lh=18, size=12.5):
    for i, s in enumerate(lines):
        f.text(x, y + i * lh, s, size, "f-ink", anchor="start", mono=True, weight=500, extra='xml:space="preserve"')


@fig("c03_if_mux")
def if_mux():
    f = Fig(800, 318)
    # ── 左：if 链 ──
    f.text(204, 22, "if / else if：有先后的选择链", 14.5, "f-ink", weight=700)
    f.rect(30, 40, 348, 70, "f-paper", 10)
    _code(f, 46, 58, ["if      (c1) y = a;", "else if (c2) y = b;", "else         y = c;"])
    m2 = f.mux(170, 190, h=64, labels=["1", "0"])
    m1 = f.mux(290, 148, h=64, labels=["1", "0"])
    for name, (px, py) in (("a", m1["i"][0]), ("b", m2["i"][0]), ("c", m2["i"][1])):
        f.text(98, py, name, 14, "f-ink", mono=True, weight=700)
        f.wire((110, py), "h", px, role="data", arrow=False)
    f.wire(m2["o"], "h", 244, "v", m1["i"][1][1], "h", m1["i"][1][0], role="data", arrow=False)
    f.wire(m1["o"], "h", 360, role="data")
    f.text(372, m1["o"][1], "y", 14, "f-ink", mono=True, weight=700)
    f.wire((183, 284), "v", m2["s"][1], role="ctl", arrow=False)
    f.text(183, 294, "c2", 13, "t-ctl", mono=True, weight=700)
    f.wire((303, 240), "v", m1["s"][1], role="ctl", arrow=False)
    f.text(303, 250, "c1", 13, "t-ctl", mono=True, weight=700)
    f.note(318, 290, "c1 离输出最近：它一成立，\n后面的条件就不起作用了", role="gold", size=11.5)
    # ── 右：case ──
    f.text(596, 22, "case：地位相同的多路选择", 14.5, "f-ink", weight=700)
    f.rect(422, 40, 348, 122, "f-paper", 10)
    _code(f, 438, 56, ["case (sel)", "    2'd0:    y = d0;", "    2'd1:    y = d1;", "    2'd2:    y = d2;", "    default: y = d3;", "endcase"])
    m = f.mux(590, 178, h=104, w=30, n=4)
    for k, (px, py) in enumerate(m["i"]):
        f.text(520, py, f"d{k}", 14, "f-ink", mono=True, weight=700, anchor="end")
        f.wire((528, py), "h", px, role="data", arrow=False)
    f.wire(m["o"], "h", 690, role="data")
    f.text(702, m["o"][1], "y", 14, "f-ink", mono=True, weight=700)
    f.wire((605, 304), "v", m["s"][1], role="ctl", arrow=False)
    f.text(605, 310, "", 1)
    f.text(646, 300, "sel[1:0]", 13, "t-ctl", mono=True, weight=700)
    f.note(716, 266, "四路到输出\n一样远", role="gold", size=11.5)
    f.line(400, 14, 400, 306, role="line", width=1.2, dash=True)
    return f


@fig("c03_latch")
def latch():
    f = Fig(800, 312)
    case = f.box(20, 110, 118, 48, "case (op)", role="ctl", mono=True, size=13.5)
    rows = [("2'b00:  y = a + b;", "comb"), ("2'b01:  y = a - b;", "comb"), ("2'b10:  y = a & b;", "comb"), ("2'b11:  （没有写）", "hot")]
    for i, (s, role) in enumerate(rows):
        y = 32 + i * 52
        b = f.box(196, y, 206, 38, s, role=role, mono=True, size=12.5, weight=600, dash=(role == "hot"))
        f.wire(case.r, "h", 166, "v", b.cy, "h", b.x, role=role)
    f.text(79, 96, "四条路径", 12, "f-ink2")
    steps = [("这条路径上，y 没有被赋值", "hot"), ("语言规定：没赋值，就保持原来的值", "gold"), ("保持 = 要记住 → 综合器放进一个锁存器", "seq")]
    prev = None
    for i, (s, role) in enumerate(steps):
        b = f.box(464, 28 + i * 68, 318, 42, s, role=role, size=13, weight=650)
        if prev:
            f.wire(prev.b, "v", b.y, role=role)
        prev = b
    f.wire((402, 207), "h", 434, "v", 49, "h", 464, role="hot")
    f.box(196, 256, 586, 40, "修法：加 default 分支，或者在 case 之前先给 y 一个默认值。每条路径都赋值，才是组合逻辑。", role="mem", size=12.5, weight=600)
    return f


@fig("c03_prio")
def prio():
    f = Fig(800, 150)
    bits = "00101100"
    cw, x0 = 46, 150
    cells = f.cells(x0, 56, [(b, "seq" if k == 2 else "data" if b == "1" else "io") for k, b in enumerate(bits)], cw=cw, h=40, size=16)
    for k, c in enumerate(cells):
        f.text(c.cx, 44, str(7 - k), 11, "f-dim", mono=True)
    f.text(x0 - 14, 76, "req", 15, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((x0 + 8 * cw, 22), "h", x0, role="io", width=1.5)
    f.text(x0 + 4 * cw, 10, "for 循环从 bit 0 扫到 bit 7，后面的赋值覆盖前面的", 12, "f-ink2")
    f.brace(cells[4].x + 3, cells[5].x2 - 3, 102, "也在请求，但被更高位盖住", up=False, role="data", size=11.5)
    f.wire((cells[2].cx, 96), "v", 142, "h", 560, "v", 76, "h", 604, role="seq")
    f.box(604, 48, 150, 56, "idx = 5", "valid = 1", role="seq", mono=True, size=14)
    return f


@fig("c03_decoder")
def decoder():
    f = Fig(800, 164)
    sel = f.cells(34, 62, list("101"), cw=34, h=36, role="ctl", size=15)
    f.text(85, 46, "sel = 5", 13, "t-ctl", mono=True, weight=700)
    dec = f.box(196, 44, 150, 72, "3-8 译码器", "dec3to8", role="comb")
    f.wire((136, 80), "h", dec.x, role="ctl", bus=True)
    f.wire((271, 150), "v", dec.y2, role="ctl")
    f.text(310, 142, "en = 1", 12.5, "t-ctl", mono=True, weight=700)
    out = f.cells(430, 62, [(b, "seq" if b == "1" else "io") for b in "00100000"], cw=40, h=36, size=15)
    for k, c in enumerate(out):
        f.text(c.cx, 46, f"y[{7 - k}]", 10.5, "f-dim", mono=True)
    f.wire(dec.r, "h", 426, role="comb", bus=True)
    f.text(590, 124, "独热码：8 根线里恰好一根为 1", 13, "f-ink", weight=650)
    f.text(590, 146, "存储器的片选、寄存器堆的写使能都是这样产生的", 12, "f-ink2")
    return f


@fig("c03_loop")
def loop():
    f = Fig(800, 150)
    g = f.gate("and", 250, 44)
    f.text(196, g["a"][1], "en", 14, "f-ink", mono=True, weight=700)
    f.wire((212, g["a"][1]), "h", g["a"][0], role="data", arrow=False)
    f.wire(g["o"], "h", 400, role="data")
    f.text(412, g["o"][1], "y", 14, "f-ink", mono=True, weight=700)
    # 反馈：y → 取反 → 回到与门的第二个输入
    f.dot(350, g["o"][1], "hot")
    f.wire((350, g["o"][1]), "v", 116, "h", 316, role="hot", arrow=False)
    f.raw('<path d="M316,104 L290,116 L316,128 Z" class="f-hot" stroke-width="1.5" stroke-linejoin="round"/>')
    f.raw('<circle cx="285.5" cy="116" r="3.6" class="f-hot" stroke-width="1.5"/>')
    f.wire((282, 116), "h", 228, "v", g["b"][1], "h", g["b"][0], role="hot")
    f.text(300, 142, "~y", 12.5, "t-hot", mono=True, weight=700)
    f.text(470, 40, "assign y = en & ~y;", 13.5, "f-ink", anchor="start", mono=True, weight=600)
    f.text(470, 70, "en = 1 时，y 必须等于自己的反面。", 13, "f-ink2", anchor="start")
    f.text(470, 92, "仿真器会在同一时刻来回翻转，直到放弃；", 13, "f-ink2", anchor="start")
    f.text(470, 114, "真实电路会以门延迟为周期自己振荡。", 13, "f-ink2", anchor="start")
    return f
