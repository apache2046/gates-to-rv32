"""第 0 章的手绘图：抽象的阶梯、CMOS 门、六种门、SR 锁存器、D 锁存器、主从触发器、触发器一家、时序参数。"""
from figlib import Fig
from reg import fig


def mos(f, x, y, kind):
    """One MOS transistor as a switch between (x, y) and (x, y + 40); the gate lead ends at (x - 34, y + 20)."""
    role = "seq" if kind == "p" else "comb"
    f.raw(f'<path d="M{x},{y} V{y + 10} H{x - 9} V{y + 30} H{x} V{y + 40}" class="b-none s-{role}" stroke-width="1.8" stroke-linejoin="round"/>')
    f.raw(f'<path d="M{x - 14},{y + 9} V{y + 31}" class="b-none s-{role}" stroke-width="1.8"/>')
    gx = x - 14
    if kind == "p":                                   # the bubble: this one conducts when its gate is 0
        f.raw(f'<circle cx="{gx - 4}" cy="{y + 20}" r="3.4" class="b-paper s-{role}" stroke-width="1.5"/>')
        gx -= 7.5
    f.raw(f'<path d="M{gx},{y + 20} H{x - 34}" class="b-none s-{role}" stroke-width="1.8"/>')
    f.text(x + 8, y + 20, "P" if kind == "p" else "N", 11, f"t-{role}", anchor="start", weight=700)
    return {"top": (x, y), "bot": (x, y + 40), "g": (x - 34, y + 20)}


def rail(f, x1, x2, y, name, role):
    f.line(x1, y, x2, y, role=role, width=2.4)
    f.text(x1 - 8, y, name, 11, f"t-{role}", anchor="end", weight=700)


def truth(f, x, y, head, rows, cw=24, rh=17, size=11.5):
    """A small truth table with its top-left corner at (x, y)."""
    n = len(head)
    f.rect(x, y, cw * n, rh * (len(rows) + 1), "f-paper", 5, 'stroke-width="1"')
    f.line(x, y + rh, x + cw * n, y + rh, role="line", width=1)
    f.line(x + cw * (n - 1), y, x + cw * (n - 1), y + rh * (len(rows) + 1), role="line", width=1)
    for k, h in enumerate(head):
        f.text(x + cw * (k + .5), y + rh / 2, h, size, "f-ink2", weight=700)
    for r, row in enumerate(rows):
        for k, v in enumerate(row):
            last = k == n - 1
            f.text(x + cw * (k + .5), y + rh * (r + 1.5), v, size, "f-ink" if last else "f-ink2", mono=True, weight=700 if last else 500)


@fig("c00_ladder")
def ladder():
    f = Fig(800, 170)
    steps = [("电压", "高 / 低", "io"), ("晶体管", "受控的开关", "io"), ("门", "与、或、非", "comb"), ("锁存器 · 触发器", "记住一位", "seq"),
             ("RTL", "寄存器 + 组合逻辑", "ctl"), ("处理器", "第 10 章起", "mem")]
    xs = [20, 132, 252, 362, 512, 668]
    ws = [96, 104, 94, 134, 140, 112]
    bs = [f.box(x, 56, w, 54, name, sub, role=role, size=13) for (name, sub, role), x, w in zip(steps, xs, ws)]
    for a, b in zip(bs, bs[1:]):
        f.wire(a.r, "h", b.x, role="ink")
    f.brace(bs[0].x, bs[3].x2, 46, "这一章：一层一层往上搭", up=True, role="io")
    f.brace(bs[4].x, bs[5].x2, 46, "后面的章节：从这里开始写", up=True, role="ctl")
    f.text(400, 142, "每往上一层，就把下面一层的细节藏起来。写 RTL 时不用想晶体管，但知道下面是什么，很多规矩就不必死记。", 11.5, "f-ink2")
    return f


@fig("c00_cmos")
def cmos():
    f = Fig(800, 300)
    # ── 反相器 ──
    f.text(150, 20, "反相器（非门）", 13, "f-ink", weight=700)
    rail(f, 96, 236, 48, "电源 1", "hot")
    rail(f, 96, 236, 232, "地 0", "ink")
    p = mos(f, 170, 80, "p")
    n = mos(f, 170, 160, "n")
    f.line(170, 48, 170, 80, role="ink")
    f.line(170, 200, 170, 232, role="ink")
    f.line(170, 120, 170, 160, role="ink")
    f.dot(170, 140)
    f.wire((170, 140), "h", 232, role="ink")
    f.text(240, 140, "Y", 13, "f-ink", anchor="start", mono=True, weight=700)
    f.wire((110, 140), "h", 136, "v", 100, role="ink", arrow=False)
    f.wire((136, 140), "v", 180, role="ink", arrow=False)
    f.dot(136, 140)
    f.text(102, 140, "A", 13, "f-ink", anchor="end", mono=True, weight=700)
    truth(f, 286, 100, ["A", "Y"], [["0", "1"], ["1", "0"]])
    f.text(310, 174, "A = 0：上面通，Y 接电源", 10.5, "t-seq", weight=650)
    f.text(310, 190, "A = 1：下面通，Y 接地", 10.5, "t-comb", weight=650)
    # ── 与非门 ──
    f.line(408, 30, 408, 262, role="line", width=1)
    f.text(580, 20, "与非门（NAND）", 13, "f-ink", weight=700)
    rail(f, 486, 676, 48, "电源 1", "hot")
    rail(f, 486, 676, 250, "地 0", "ink")
    pa = mos(f, 560, 70, "p")
    pb = mos(f, 640, 70, "p")
    na = mos(f, 600, 142, "n")
    nb = mos(f, 600, 196, "n")
    for t in (pa, pb):
        f.line(t["top"][0], 48, t["top"][0], t["top"][1], role="ink")
    f.wire(pa["bot"], "v", 126, "h", 640, "v", 110, role="ink", arrow=False)       # the two P switches share the output node
    f.line(600, 126, 600, 142, role="ink")
    f.dot(600, 126)
    f.line(600, 182, 600, 196, role="ink")
    f.line(600, 236, 600, 250, role="ink")
    f.wire((640, 126), "h", 690, role="ink")
    f.dot(640, 126)
    f.text(698, 126, "Y", 13, "f-ink", anchor="start", mono=True, weight=700)
    for lab, t in (("A", pa), ("B", pb)):
        f.text(t["g"][0] - 4, t["g"][1], lab, 12, "f-ink", anchor="end", mono=True, weight=700)
    for lab, t in (("A", na), ("B", nb)):
        f.text(t["g"][0] - 4, t["g"][1], lab, 12, "f-ink", anchor="end", mono=True, weight=700)
    truth(f, 716, 150, ["A", "B", "Y"], [["0", "0", "1"], ["0", "1", "1"], ["1", "0", "1"], ["1", "1", "0"]], cw=22)
    f.text(452, 92, "并联：\n有一个通\n就拉到 1", 10.5, "t-seq", weight=650)
    f.text(452, 196, "串联：\n两个都通\n才拉到 0", 10.5, "t-comb", weight=650)
    f.text(400, 284, "P 管在栅极为 0 时导通（符号上带小圆圈），N 管在栅极为 1 时导通。上下两半在任何输入下都只有一半导通。", 11.5, "f-ink2")
    return f


@fig("c00_gates")
def gates():
    f = Fig(800, 200)
    items = [("not", "非 NOT", "~a", [["0", "1"], ["1", "0"]], ["a", "y"]),
             ("and", "与 AND", "a & b", [["0", "0", "0"], ["0", "1", "0"], ["1", "0", "0"], ["1", "1", "1"]], ["a", "b", "y"]),
             ("or", "或 OR", "a | b", [["0", "0", "0"], ["0", "1", "1"], ["1", "0", "1"], ["1", "1", "1"]], ["a", "b", "y"]),
             ("nand", "与非 NAND", "~(a & b)", [["0", "0", "1"], ["0", "1", "1"], ["1", "0", "1"], ["1", "1", "0"]], ["a", "b", "y"]),
             ("nor", "或非 NOR", "~(a | b)", [["0", "0", "1"], ["0", "1", "0"], ["1", "0", "0"], ["1", "1", "0"]], ["a", "b", "y"]),
             ("xor", "异或 XOR", "a ^ b", [["0", "0", "0"], ["0", "1", "1"], ["1", "0", "1"], ["1", "1", "0"]], ["a", "b", "y"])]
    pitch = 131
    for k, (kind, name, expr, rows, head) in enumerate(items):
        cx = 72 + pitch * k
        g = f.gate(kind, cx - 23, 36, role="comb")
        for p in g["i"]:
            f.line(p[0] - 14, p[1], p[0], p[1], role="ink")
        f.line(g["o"][0], g["o"][1], g["o"][0] + 14, g["o"][1], role="ink")
        f.text(cx, 88, name, 12.5, "f-ink", weight=700)
        f.text(cx, 106, expr, 12, "t-comb", mono=True, weight=600)
        cw = 22
        truth(f, cx - cw * len(head) / 2, 120, head, rows, cw=cw, rh=15, size=11)
    return f


@fig("c00_sr")
def sr():
    f = Fig(800, 236)
    g1 = f.gate("nor", 300, 52, s=1.2, role="comb")
    g2 = f.gate("nor", 300, 142, s=1.2, role="comb")
    q, qn = (396, g1["o"][1]), (396, g2["o"][1])
    # outputs
    f.wire(g1["o"], "h", 470, role="ink")
    f.wire(g2["o"], "h", 470, role="ink")
    f.text(480, q[1], "q", 14, "f-ink", anchor="start", mono=True, weight=700)
    f.text(480, qn[1], "qn", 14, "f-ink", anchor="start", mono=True, weight=700)
    # inputs
    f.wire((200, g1["a"][1]), "h", g1["a"][0], role="ink")
    f.text(192, g1["a"][1], "r", 14, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((200, g2["b"][1]), "h", g2["b"][0], role="ink")
    f.text(192, g2["b"][1], "s", 14, "f-ink", anchor="end", mono=True, weight=700)
    # the two feedback wires: each output goes back to the other gate
    f.dot(*q, "seq")
    f.wire(q, "v", 108, "h", 262, "v", g2["a"][1], "h", g2["a"][0], role="seq", width=2)
    f.dot(*qn, "seq")
    f.wire(qn, "v", 128, "h", 276, "v", g1["b"][1], "h", g1["b"][0], role="seq", width=2)
    f.text(418, 118, "两根反馈线：\n每个门的输出\n是另一个门的输入", 11, "t-seq", anchor="start", weight=650)
    # table
    x, y, rh = 590, 46, 30
    f.rect(x, y, 190, rh * 5, "f-paper", 6, 'stroke-width="1"')
    f.line(x, y + rh, x + 190, y + rh, role="line", width=1)
    for k, h in enumerate(["s", "r", "q 变成"]):
        f.text(x + [22, 58, 128][k], y + rh / 2, h, 12, "f-ink2", weight=700, mono=k < 2)
    rows = [("0", "0", "保持原来的值", "seq"), ("1", "0", "1（置位）", "ink"), ("0", "1", "0（复位）", "ink"), ("1", "1", "不要这样用", "hot")]
    for i, (s_, r_, what, role) in enumerate(rows):
        yy = y + rh * (i + 1.5)
        f.text(x + 22, yy, s_, 12.5, "f-ink", mono=True, weight=700)
        f.text(x + 58, yy, r_, 12.5, "f-ink", mono=True, weight=700)
        f.text(x + 128, yy, what, 12, "f-ink" if role == "ink" else f"t-{role}", weight=650)
    f.text(120, 212, "s = r = 0 时，电路有两个都站得住的状态（q = 1 或 q = 0）：它待在哪个状态，取决于上一次是谁来过。", 11.5, "f-ink2", anchor="start")
    return f


@fig("c00_dlatch")
def dlatch():
    f = Fig(800, 250)
    g1 = f.gate("nand", 300, 48, s=1.1, role="comb")
    g2 = f.gate("nand", 300, 150, s=1.1, role="comb")
    g3 = f.gate("nand", 470, 58, s=1.1, role="seq")
    g4 = f.gate("nand", 470, 140, s=1.1, role="seq")
    inv = f.gate("not", 196, 160, s=.9, role="comb")
    # d
    f.text(92, g1["a"][1], "d", 14, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((100, g1["a"][1]), "h", g1["a"][0], role="ink")
    f.dot(160, g1["a"][1])
    f.wire((160, g1["a"][1]), "v", inv["a"][1], "h", inv["a"][0], role="ink")
    f.wire(inv["o"], "h", 268, "v", g2["b"][1], "h", g2["b"][0], role="ink")
    # en
    f.text(92, 112, "en", 14, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((100, 112), "h", 280, "v", g1["b"][1], "h", g1["b"][0], role="ctl", width=2)
    f.dot(280, 112, "ctl")
    f.wire((280, 112), "v", g2["a"][1], "h", g2["a"][0], role="ctl", width=2)
    # set / reset (active low) into the cross-coupled pair
    f.wire(g1["o"], "h", 420, "v", g3["a"][1], "h", g3["a"][0], role="ink")
    f.text(398, g1["o"][1] - 10, "sn", 11, "f-ink2", mono=True)
    f.wire(g2["o"], "h", 420, "v", g4["b"][1], "h", g4["b"][0], role="ink")
    f.text(398, g2["o"][1] + 12, "rn", 11, "f-ink2", mono=True)
    q, qn = (560, g3["o"][1]), (560, g4["o"][1])
    f.wire(g3["o"], "h", 620, role="ink")
    f.wire(g4["o"], "h", 620, role="ink")
    f.text(630, q[1], "q", 14, "f-ink", anchor="start", mono=True, weight=700)
    f.text(630, qn[1], "qn", 14, "f-ink", anchor="start", mono=True, weight=700)
    f.dot(*q, "seq")
    f.wire(q, "v", 106, "h", 440, "v", g4["a"][1], "h", g4["a"][0], role="seq", width=2)
    f.dot(*qn, "seq")
    f.wire(qn, "v", 124, "h", 452, "v", g3["b"][1], "h", g3["b"][0], role="seq", width=2)
    f.group(448, 34, 126, 160, "记住一位", role="seq", pos="tr")
    f.group(184, 34, 180, 160, "en = 1 时才放行", role="comb")
    f.text(400, 226, "en = 1：前两个门把 d 变成“置位”或“复位”，q 跟着 d 走（透明）。en = 0：sn、rn 都是 1，后两个门保持原样。", 11.5, "f-ink2")
    return f


@fig("c00_ms")
def ms():
    f = Fig(800, 214)
    m = f.box(250, 60, 130, 70, "主锁存器", "clk = 0 时透明", role="comb", size=14)
    s = f.box(480, 60, 130, 70, "从锁存器", "clk = 1 时透明", role="seq", size=14)
    f.text(152, 82, "d", 14, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((160, 82), "h", m.x, role="ink")
    f.wire((m.x2, 82), "h", s.x, role="ink")
    f.text(430, 70, "m", 13, "f-ink2", mono=True, weight=700)
    f.wire((s.x2, 82), "h", 690, role="ink")
    f.text(698, 82, "q", 14, "f-ink", anchor="start", mono=True, weight=700)
    for b in (m, s):
        f.text(b.x + 14, 82, "d", 10.5, "f-ink2", mono=True)
        f.text(b.x2 - 14, 82, "q", 10.5, "f-ink2", mono=True)
        f.text(b.cx, b.y2 - 9, "en", 10.5, "f-ink2", mono=True)
    # clock
    f.text(152, 170, "clk", 14, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((160, 170), "h", s.cx, "v", s.y2, role="ctl", width=2)
    f.dot(250, 170, "ctl")
    inv = f.gate("not", 264, 142, s=.8, role="ctl")
    f.wire((250, 170), "v", inv["a"][1], "h", inv["a"][0], role="ctl", width=2, arrow=False)
    f.wire(inv["o"], "h", m.cx, "v", m.y2, role="ctl", width=2)
    f.text(400, 28, "任何时刻至多有一个锁存器是透明的：d 到 q 的路永远不会完全打通", 12.5, "f-ink", weight=650)
    f.text(630, 150, "clk 从 0 变 1 的瞬间：\n主锁存器关门，留住沿之前的 d；\n从锁存器开门，把它送到 q", 11, "t-seq", anchor="start", weight=650)
    return f


@fig("c00_family")
def family():
    f = Fig(800, 236)
    variants = [("带使能", "en ? d : q", "选", ["d", "en"], True), ("同步复位", "rst ? 0 : d", "与", ["d", "rst"], False),
                ("T（翻转）", "q ^ t", "异或", ["t"], True), ("JK", "j & ~q | ~k & q", "逻辑", ["j", "k"], True)]
    for k, (name, expr, sym, ins, feedback) in enumerate(variants):
        x0 = 14 + 196 * k
        f.rect(x0, 30, 184, 172, "f-paper", 10, 'stroke-width="1"')
        f.text(x0 + 92, 48, name, 13, "f-ink", weight=700)
        lg = f.box(x0 + 48, 80, 50, 46, sym, role="comb", rx=7, size=12)
        ff = f.reg(x0 + 118, 76, 48, 54, "D", size=13, mono=True)
        f.wire(lg.r, "h", ff.x, role="ink")
        f.wire(ff.r, "h", x0 + 180, role="ink", arrow=False)
        f.text(x0 + 174, ff.cy - 9, "q", 11, "f-ink", mono=True, weight=700)
        ys = [lg.cy] if len(ins) == 1 else [lg.cy - 11, lg.cy + 11]
        for nm, yy in zip(ins, ys):
            f.wire((x0 + 12, yy), "h", lg.x, role="ink")
            f.text(x0 + 14, yy - 8, nm, 11, "f-ink", mono=True, weight=700, anchor="start")
        if feedback:                            # its own output comes back as an input
            f.dot(x0 + 174, ff.cy, "seq")
            f.wire((x0 + 174, ff.cy), "v", 150, "h", lg.cx, "v", lg.y2, role="seq", width=1.6)
        f.text(x0 + 92, 168, "下一个值", 10.5, "f-ink2")
        f.text(x0 + 92, 186, expr, 11.5, "t-comb", mono=True, weight=650)
    f.text(400, 222, "每一种都是同一个 D 触发器，区别只在它前面那一小块组合逻辑。橙色的线：把自己的输出接回来。", 11.5, "f-ink2")
    return f


@fig("c00_timing")
def timing():
    f = Fig(800, 250)
    x0, x1, edge = 120, 740, 400
    # clk
    f.text(x0 - 12, 62, "clk", 13, "f-ink", anchor="end", mono=True, weight=700)
    f.raw(f'<path d="M{x0},78 H{edge} V46 H{x1}" class="b-none s-ctl" stroke-width="2.2" stroke-linejoin="round"/>')
    f.line(edge, 30, edge, 222, role="hot", width=1.4, dash=True)
    f.text(edge, 22, "时钟上升沿", 11.5, "t-hot", weight=700)
    # d: must be stable in the window [edge - tsu, edge + th]
    tsu, th, tcq = 110, 46, 84
    f.text(x0 - 12, 122, "d", 13, "f-ink", anchor="end", mono=True, weight=700)
    f.rect(edge - tsu, 104, tsu + th, 36, "f-gold", 0, 'stroke-width="0" opacity=".55"')
    xa, xb = edge - tsu - 16, edge + th + 16
    f.raw(f'<path d="M{x0},106 H{xa - 8} L{xa + 8},138 H{xb - 8} L{xb + 8},106 H{x1}" class="b-none s-ink" stroke-width="1.8" stroke-linejoin="round"/>')
    f.raw(f'<path d="M{x0},138 H{xa - 8} L{xa + 8},106 H{xb - 8} L{xb + 8},138 H{x1}" class="b-none s-ink" stroke-width="1.8" stroke-linejoin="round"/>')
    f.text((xa + xb) / 2, 122, "这一段里 d 不许变", 11.5, "f-ink", weight=700)
    f.text((x0 + xa) / 2, 122, "旧数据", 11, "f-ink2")
    f.text((xb + x1) / 2, 122, "可以开始变了", 11, "f-ink2")
    # brackets for tsu / th
    for a, b, name in ((edge - tsu, edge, "建立时间"), (edge, edge + th, "保持时间")):
        f.raw(f'<path d="M{a + 2},156 H{b - 2}" class="f-wire s-gold" marker-start="url(#ah-gold)" marker-end="url(#ah-gold)" style="stroke-width:1.5"/>')
        f.text((a + b) / 2, 170, name, 11, "t-gold", weight=700)
    # q
    f.text(x0 - 12, 202, "q", 13, "f-ink", anchor="end", mono=True, weight=700)
    xq = edge + tcq
    f.raw(f'<path d="M{x0},188 H{xq - 8} L{xq + 8},216 H{x1}" class="b-none s-seq" stroke-width="1.8" stroke-linejoin="round"/>')
    f.raw(f'<path d="M{x0},216 H{xq - 8} L{xq + 8},188 H{x1}" class="b-none s-seq" stroke-width="1.8" stroke-linejoin="round"/>')
    f.text((x0 + xq) / 2, 202, "上一拍的值", 11, "f-ink2")
    f.text((xq + x1) / 2, 202, "新的值", 11, "f-ink2")
    f.raw(f'<path d="M{edge + 2},236 H{xq - 2}" class="f-wire s-seq" marker-start="url(#ah-seq)" marker-end="url(#ah-seq)" style="stroke-width:1.5"/>')
    f.text(xq + 10, 236, "时钟到输出的延迟", 11, "t-seq", weight=700, anchor="start")
    return f
