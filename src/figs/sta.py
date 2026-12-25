"""第 sta 章（静态时序分析）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("sta_graph")
def graph():
    """到达时间按图往前推：几路汇合的地方只留最晚的那个。"""
    f = Fig(860, 262)
    # 起点
    ra = f.reg(20, 40, 58, 44, "A", role="seq", size=14)
    rb = f.reg(20, 166, 58, 44, "B", role="seq", size=14)
    g1 = f.box(196, 34, 92, 56, "门 1", "要 2", role="comb", size=13)
    g2 = f.box(196, 160, 92, 56, "门 2", "要 1", role="comb", size=13)
    g3 = f.box(410, 98, 92, 56, "门 3", "要 3", role="comb", size=13)
    g4 = f.box(620, 98, 92, 56, "门 4", "要 1", role="comb", size=13)
    re = f.reg(782, 104, 58, 44, "C", role="seq", size=14)
    f.wire(ra.r, "h", g1.x, role="comb")
    f.wire(rb.r, "h", g2.x, role="comb")
    f.wire((rb.x2 + 40, rb.cy), "v", 76, "h", g1.x, role="comb")
    f.dot(rb.x2 + 40, rb.cy, "comb")
    f.wire(g1.r, "h", 350, "v", 114, "h", g3.x, role="hot", width=2.4)
    f.wire(g2.r, "h", 350, "v", 138, "h", g3.x, role="comb")
    f.wire(g3.r, "h", g4.x, role="hot", width=2.4)
    f.wire((g2.x2 + 62, g2.cy), "h", 560, "v", 138, "h", g4.x, role="comb")
    f.dot(g2.x2 + 62, g2.cy, "comb")
    f.wire(g4.r, "h", re.x, role="hot", width=2.4)
    for x, y, t, c in ((98, 50, "1", "f-ink"), (98, 176, "2", "f-ink"), (320, 50, "4", "t-hot"), (320, 176, "3", "f-ink"), (534, 114, "7", "t-hot"), (747, 114, "8", "t-hot")):
        f.text(x, y, t, 15, c, mono=True, weight=750)
    f.note(238, 122, "1 和 2，只留 2：2 + 2 = 4", "hot", 12)
    f.note(498, 62, "4 和 3，只留 4：4 + 3 = 7", "hot", 12)
    f.note(652, 206, "7 和 3，只留 7：7 + 1 = 8", "hot", 12)
    f.text(430, 248, "数字是到达时间。从 A、B 到 C 一共有 4 条路，可是每个门只算一次", 13, "f-ink2")
    return f


@fig("sta_types")
def types():
    """四种路：看起点和终点是寄存器还是端口。"""
    f = Fig(860, 300)
    f.group(180, 26, 500, 236, "你的模块", role="data", size=13)
    out = [f.reg(20, 74, 60, 46, "", role="io"), f.reg(780, 74, 60, 46, "", role="io")]
    f.text(50, 138, "外面的寄存器", 12, "f-ink2")
    f.text(810, 138, "外面的寄存器", 12, "f-ink2")
    a = f.reg(330, 66, 46, 62, "", role="seq")
    b = f.reg(490, 66, 46, 62, "", role="seq")
    c1 = f.box(226, 79, 74, 36, "逻辑", role="comb", size=12.5)
    c2 = f.box(400, 79, 66, 36, "逻辑", role="comb", size=12.5)
    c3 = f.box(562, 79, 74, 36, "逻辑", role="comb", size=12.5)
    c4 = f.box(390, 190, 86, 36, "逻辑", role="comb", size=12.5)
    f.wire(out[0].r, "h", c1.x, role="hot", width=2.2)
    f.wire(c1.r, "h", a.x, role="hot", width=2.2)
    f.wire(a.r, "h", c2.x, role="mem", width=2.2)
    f.wire(c2.r, "h", b.x, role="mem", width=2.2)
    f.wire(b.r, "h", c3.x, role="gold", width=2.2)
    f.wire(c3.r, "h", out[1].x, role="gold", width=2.2)
    f.wire((204, 97), "v", c4.cy, "h", c4.x, role="ctl", width=2.2)
    f.wire(c4.r, "h", 660, "v", 100, role="ctl", width=2.2)
    f.dot(204, 97, "hot")
    f.text(254, 58, "② 输入 → 寄存器", 12.5, "t-hot", weight=700)
    f.text(433, 58, "① 寄存器 → 寄存器", 12.5, "t-mem", weight=700)
    f.text(610, 58, "③ 寄存器 → 输出", 12.5, "t-gold", weight=700)
    f.text(433, 246, "④ 输入 → 输出", 12.5, "t-ctl", weight=700)
    f.brace(84, 178, 160, "", up=False, role="io")
    f.text(131, 186, "外面已经花掉的", 12, "f-ink2")
    f.text(131, 202, "input delay", 12, "f-ink2", mono=True)
    f.brace(684, 776, 160, "", up=False, role="io")
    f.text(732, 186, "外面还要花的", 12, "f-ink2")
    f.text(732, 202, "output delay", 12, "f-ink2", mono=True)
    f.text(430, 286, "只有 ① 的两头都在模块里。②③④ 有一截在外面，工具看不见，要由你告诉它", 13, "f-ink2")
    return f


@fig("sta_mcp")
def mcp():
    """多周期路径：建立时间和保持时间各看哪个沿。"""
    f = Fig(860, 396)
    x0, cell = 150, 190
    rows = [(30, "什么都不说", 1, 0, "建立时间：来不及", False, True), (156, "只写 setup 2", 2, 1, "保持时间：要等到 5 ns 以后", True, False), (282, "再写 hold 1", 2, 0, "两边都对", True, True)]
    for y, name, su, ho, say, oks, okh in rows:
        d = f"M{x0 - 40},{y + 24}"
        for k in range(4):
            d += f" H{x0 + k * cell} V{y} H{x0 + k * cell + cell / 2} V{y + 24}"
        f.raw(f'<path d="{d} H{x0 + 3 * cell + cell / 2 + 14}" class="f-wire s-seq" style="stroke-width:2"/>')
        f.text(x0 - 52, y + 13, name, 13, "f-ink", anchor="end", weight=700)
        for k in range(4):
            f.text(x0 + k * cell, y + 40, f"{5 * k} ns", 11.5, "f-ink2", mono=True)
        f.dot(x0, y + 56, "seq", 5)
        f.text(x0 - 12, y + 57, "发射", 12, "t-seq", anchor="end", weight=650)
        xs, xh = x0 + su * cell, x0 + ho * cell
        cs, ch = "mem" if oks else "hot", "mem" if okh else "hot"
        f.wire((x0 + 6, y + 56), "h", xs - 1, role=cs, width=2.4)
        f.text((x0 + xs) / 2, y + 70, "建立时间：到这个沿之前", 12, f"t-{cs}", weight=650)
        if ho:
            f.wire((x0, y + 62), "v", y + 88, "h", xh - 1, role=ch, width=2.4)
            f.text((x0 + xh) / 2 + 6, y + 101, "保持时间：到这个沿之后", 12, f"t-{ch}", weight=650)
        else:
            f.wire((x0, y + 62), "v", y + 84, role=ch, width=2.4)
            f.text(x0 + 8, y + 92, "保持时间：就看发射的这个沿", 12, f"t-{ch}", anchor="start", weight=650)
        f.pill(x0 + 3 * cell + 36, y + 74, say, "mem" if oks and okh else "hot", 12)
    return f


@fig("sta_tree")
def tree():
    """时钟树：共用的一段，然后分成两条支路。"""
    f = Fig(860, 256)
    f.text(24, 128, "clk", 14, "t-seq", mono=True, weight=700)
    xs = [70, 150, 230]
    prev = (44, 128)
    for i, x in enumerate(xs):
        g = f.gate("buf", x, 110, s=0.9, role="seq")
        f.wire(prev, "h", g["a"][0], role="seq", arrow=False, width=2.4)
        prev = g["o"]
    root = (316, 128)
    f.wire(prev, "h", root[0], role="seq", arrow=False, width=2.4)
    f.dot(*root, "seq", 4)
    ends = []
    for y, role in ((46, "seq"), (174, "data")):
        p = root
        for k, x in enumerate((360, 440)):
            g = f.gate("buf", x, y - 2, s=0.9, role=role)
            if k == 0:
                f.wire(p, "v", g["a"][1], "h", g["a"][0], role=role, arrow=False, width=2.4)
            else:
                f.wire(p, "h", g["a"][0], role=role, arrow=False, width=2.4)
            p = g["o"]
        ends.append(p)
    a = f.reg(566, 20, 62, 52, "A", role="seq", size=15)
    b = f.reg(766, 148, 62, 52, "B", role="data", size=15)
    f.wire(ends[0], "h", 540, "v", a.y2 + 14, "h", a.cx, "v", a.y2, role="seq", width=2.4)
    f.wire(ends[1], "h", 740, "v", b.y2 + 14, "h", b.cx, "v", b.y2, role="data", width=2.4)
    lg = f.box(664, 78, 84, 40, "四级逻辑", role="comb", size=12.5)
    f.wire(a.r, "h", lg.cx, "v", lg.y, role="comb")
    f.wire(lg.b, "v", b.cy, "h", b.x, role="comb")
    f.brace(56, 316, 160, "共用的一段：同一时刻只能有一种快慢", up=False, role="gold", size=12.5)
    f.text(430, 30, "去 A 的支路", 12.5, "t-seq", weight=650)
    f.text(430, 226, "去 B 的支路", 12.5, "t-data", weight=650)
    return f


@fig("sta_loop")
def loop():
    """一个周期绕一圈的环：没有下一段可以借，也没有地方放寄存器。"""
    f = Fig(860, 214)
    # 左：一路向前
    f.group(12, 24, 392, 176, "一路向前的流水线", role="mem", size=13)
    xs = [40, 178, 316]
    regs = [f.reg(x, 82, 34, 52, "", role="seq") for x in xs]
    c1 = f.box(92, 88, 68, 40, "长", role="hot", size=13)
    c2 = f.box(230, 88, 68, 40, "短", role="mem", size=13)
    for p, q in ((regs[0].r, c1.x), (c1.r, regs[1].x), (regs[1].r, c2.x), (c2.r, regs[2].x)):
        f.wire(p, "h", q, role="comb")
    f.wire(regs[2].r, "h", 390, role="comb")
    f.text(208, 162, "寄存器可以往左挪，也可以让左边借右边的时间", 12.3, "f-ink2")
    f.wire((195, 70), "h", 136, role="hot", width=2)
    # 右：环
    f.group(424, 24, 424, 176, "forwarding 的环", role="hot", size=13)
    m = f.box(478, 84, 96, 48, "选操作数", role="ctl", size=13)
    a = f.box(610, 84, 76, 48, "ALU", role="comb", size=14)
    r = f.reg(734, 80, 40, 56, "", role="seq")
    f.wire(m.r, "h", a.x, role="hot", width=2.2)
    f.wire(a.r, "h", r.x, role="hot", width=2.2)
    f.wire(r.r, "h", 806, "v", 156, "h", 450, "v", m.cy, "h", m.x, role="hot", width=2.2)
    f.text(636, 182, "一圈正好一个周期：这个周期算出来的，下个周期就要用", 12.3, "f-ink2")
    return f
