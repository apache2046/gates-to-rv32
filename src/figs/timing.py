"""timing 一章的手绘图：一个周期的预算、布局布线、setup 与 hold 各查哪个沿、流水、标志陪跑、环、五种提速办法。"""
from figlib import Fig
from reg import fig


def _clk(f, x0, x1, rises, half, y_hi, y_lo, role="seq"):
    """时钟波形：rises 是上升沿的位置，half 是高电平的宽度。"""
    d = [f"M{x0:g},{y_lo:g}"]
    for x in rises:
        d.append(f"H{x:g} V{y_hi:g} H{min(x + half, x1):g}")
        if x + half < x1:
            d.append(f"V{y_lo:g}")
    if rises[-1] + half < x1:
        d.append(f"H{x1:g}")
    f.raw(f'<path d="{" ".join(d)}" class="f-wire s-{role}" style="stroke-width:2"/>')
    for x in rises:
        f.raw(f'<path d="M{x - 5:g},{y_hi + 9:g} L{x:g},{y_hi:g} L{x + 5:g},{y_hi + 9:g}" class="b-none s-{role}" stroke-width="1.7"/>')


def _seg(f, x0, x1, y, h, role, s="", dash=False, size=13):
    f.rect(x0, y, x1 - x0, h, f"f-{role}", 4, 'stroke-width="1.4"' + (' stroke-dasharray="5 4"' if dash else ""))
    if s:
        f.text((x0 + x1) / 2, y + h / 2, s, size, f"t-{role}", weight=650)


@fig("timing_budget")
def budget():
    f = Fig(840, 334)
    a = f.reg(96, 40, 84, 74, "A", role="seq", size=17)
    c = f.box(292, 36, 256, 82, "组合逻辑", "q + 1 的进位、选择器、译码……", role="comb", size=15)
    b = f.reg(660, 40, 84, 74, "B", role="seq", size=17)
    f.wire((36, 77), "h", a.x, role="data", bus=True)
    f.wire(a.r, "h", c.x, role="data", bus=True)
    f.wire(c.r, "h", b.x, role="data", bus=True)
    f.wire(b.r, "h", 804, role="data", bus=True)
    f.wire((60, 146), "h", b.cx, role="seq", width=1.6, arrow=False)
    f.wire((a.cx, 146), "v", a.y2 + 1, role="seq", width=1.6)
    f.wire((b.cx, 146), "v", b.y2 + 1, role="seq", width=1.6)
    f.dot(a.cx, 146, "seq")
    f.text(40, 146, "clk", 13.5, "t-seq", mono=True, weight=700)
    x0, x1 = 138, 702                         # 发射沿、捕获沿
    f.line(x0, 158, x0, 300, role="seq", width=1.3, dash=True)
    f.line(x1, 158, x1, 300, role="seq", width=1.3, dash=True)
    _clk(f, 70, 790, [x0, x1], 240, 178, 202)
    f.text(x0 - 10, 168, "发射沿", 12.5, "t-seq", anchor="end", weight=650)
    f.text(x1 + 10, 168, "捕获沿", 12.5, "t-seq", anchor="start", weight=650)
    y, h = 226, 38
    _seg(f, x0, 206, y, h, "seq", "t_cq")
    _seg(f, 206, 520, y, h, "comb", "t_logic：最慢的那条路")
    _seg(f, 520, 632, y, h, "mem", "余量 slack", dash=True)
    _seg(f, 632, x1, y, h, "seq", "t_su")
    f.brace(x0, x1, 276, "一个时钟周期 T", up=False, role="io", size=13)
    f.text(420, 322, "A 在发射沿送出新值，新值穿过组合逻辑，必须在下一个沿之前 t_su 到达 B", 12.5, "f-ink2")
    return f


@fig("timing_pnr")
def pnr():
    """综合、布局、布线三步。右边两张是同一块芯片的一角。"""
    f = Fig(840, 330)
    # 一：网表
    f.text(128, 20, "① 综合：要哪些单元，谁接谁", 13.5, "f-ink", weight=650)
    pos = {"a": (58, 88), "b": (58, 176), "c": (140, 60), "d": (140, 132), "e": (140, 204), "g": (214, 132)}
    links = [("a", "c"), ("a", "d"), ("b", "d"), ("b", "e"), ("c", "g"), ("d", "g"), ("e", "g")]
    for p, q in links:
        (x1, y1), (x2, y2) = pos[p], pos[q]
        f.line(x1 + 15, y1, x2 - 17, y2, role="data", width=1.5, arrow=True)
    for k, (x, y) in pos.items():
        f.rect(x - 15, y - 15, 30, 30, "f-comb" if k != "g" else "f-hot", 5, 'stroke-width="1.5"')
        f.text(x, y, k, 13, "f-ink", mono=True, weight=700)
    f.text(128, 262, "还没有位置，", 12.5, "f-ink2")
    f.text(128, 282, "连线多长也就不知道", 12.5, "f-ink2")

    place = {"a": (0, 1), "b": (0, 3), "c": (3, 0), "d": (2, 2), "e": (3, 4), "g": (5, 2)}
    # 每条线走哪几段通道：先往右进竖通道，再进横通道，再进目标左边的竖通道；最后一个数把同一条通道里的线错开
    lanes = {("a", "c"): (1, -3), ("a", "d"): (2, 1), ("b", "d"): (3, -1), ("b", "e"): (4, 3), ("c", "g"): (1, 2), ("d", "g"): (2, -3), ("e", "g"): (4, -2)}

    def chip(x, title, wires):
        n, m, s = 7, 5, 36
        f.text(x + n * s / 2, 20, title, 13.5, "f-ink", weight=650)
        for i in range(n):
            for j in range(m):
                f.rect(x + i * s + 3, 44 + j * s + 3, s - 12, s - 12, "f-paper", 3, 'stroke-width="1"')
        if wires:
            for p, q in sorted(links, key=lambda t: t in (("a", "d"), ("d", "g"))):
                (c1, r1), (c2, r2) = place[p], place[q]
                row, off = lanes[(p, q)]
                xa, ya = x + c1 * s + s - 9, 44 + r1 * s + 15 + off
                xb, yb = x + c2 * s + 3, 44 + r2 * s + 15 + off
                x1, x2, yc = x + (c1 + 1) * s - 3 + off, x + c2 * s - 3 + off, 44 + row * s - 3 + off
                hot = (p, q) in (("a", "d"), ("d", "g"))
                role = "hot" if hot else "data"
                f.wire((xa, ya), "h", x1, "v", yc, "h", x2, "v", yb, "h", xb, role=role, width=2.4 if hot else 1.3, arrow=False, radius=0)
                for px, py in ((x1, ya), (x1, yc), (x2, yc), (x2, yb)):
                    f.dot(px, py, role, r=2.6 if hot else 1.8)
        for k, (cx, cy) in place.items():
            f.rect(x + cx * s + 3, 44 + cy * s + 3, s - 12, s - 12, "f-hot" if k == "g" else "f-comb", 3, 'stroke-width="1.5"')
            f.text(x + cx * s + 15, 44 + cy * s + 15, k, 12.5, "f-ink", mono=True, weight=700)

    chip(284, "② 布局：每个单元放进一个格子", False)
    chip(566, "③ 布线：在格子之间挑线段接通", True)
    f.text(410, 262, "芯片上早就摆满了一样的格子，", 12.5, "f-ink2")
    f.text(410, 282, "布局决定谁住在哪一格", 12.5, "f-ink2")
    f.text(692, 262, "线也是现成的一段一段。圆点是开关，", 12.5, "f-ink2")
    f.text(692, 282, "每换一段就穿过一个，要花时间", 12.5, "f-ink2")
    f.text(420, 314, "三步做完，每一段的延迟就都定了。工具把每条路加一遍，挑出最长的（红线）", 13, "f-ink", weight=600)
    return f


@fig("timing_checks")
def checks():
    """setup 查下一个沿，hold 查同一个沿；终点的时钟晚到 skew。"""
    f = Fig(840, 350)
    x0, T, sk = 170, 400, 56
    xa, xb = x0, x0 + T                       # A 的两个沿
    ba, bb = xa + sk, xb + sk                 # B 的两个沿
    f.text(56, 62, "A 的时钟", 13, "f-ink", weight=650)
    _clk(f, 100, 812, [xa, xb], 170, 48, 76)
    f.text(56, 292, "B 的时钟", 13, "f-ink", weight=650)
    _clk(f, 100, 812, [ba, bb], 170, 278, 306)
    for x, y0, y1 in ((xa, 40, 330), (ba, 270, 330), (xb, 40, 90), (bb, 270, 330)):
        f.line(x, y0, x, y1, role="seq", width=1.1, dash=True)
    f.text(xa, 30, "发射沿", 12.5, "t-seq", weight=650)
    # setup：从 A 的这个沿，到 B 的下一个沿
    f.wire((xa + 4, 92), "to", bb - 8, 268, role="comb", width=2.2)
    f.note(560, 146, "setup：最慢的新值，要赶在\nB 的下一个沿之前到", role="comb", size=12.5)
    # hold：从 A 的这个沿，到 B 的同一个沿
    f.wire((xa - 4, 92), "v", 240, "to", ba - 6, 268, role="hot", width=2.2)
    f.note(84, 178, "hold：最快的\n新值，不许赶在\nB 的这个沿收好\n之前到", role="hot", size=12.5)
    f.raw(f'<path d="M{xa:g},326 H{ba:g}" class="b-none s-gold" stroke-width="2.4"/>')
    f.text(ba + 8, 334, "skew：同一个沿，到 B 晚了这么多", 12.5, "t-gold", anchor="start", weight=650)
    f.brace(xa, xb, 96, "", up=False, role="io")
    f.text(xb + 12, 100, "周期 T", 12.5, "t-io", anchor="start", weight=650)
    return f


@fig("timing_pipe")
def pipe():
    f = Fig(840, 392)
    # 上：一整段
    f.text(24, 22, "不切", 14, "f-ink", anchor="start", weight=700)
    a = f.reg(24, 40, 22, 58, role="seq")
    c = f.box(74, 42, 250, 54, "整个乘法", role="comb", size=14)
    b = f.reg(352, 40, 22, 58, role="seq")
    f.wire(a.r, "h", c.x, role="data")
    f.wire(c.r, "h", b.x, role="data")
    # 下：切成两段
    f.text(24, 208, "中间插一级寄存器", 14, "f-ink", anchor="start", weight=700)
    a = f.reg(24, 226, 22, 58, role="seq")
    c1 = f.box(74, 228, 118, 54, "第一段", "两个小乘法", role="comb", size=13.5)
    m = f.reg(218, 226, 22, 58, role="hot")
    c2 = f.box(266, 228, 58, 54, "第二段", "加", role="ctl", size=13)
    b = f.reg(352, 226, 22, 58, role="seq")
    for p, q in ((a, c1), (c1, m), (m, c2), (c2, b)):
        f.wire(p.r, "h", q.x, role="data")
    # 右：同一根时间轴上，谁在处理哪一组
    x0 = 432
    names = ["第 1 组", "第 2 组", "第 3 组", "第 4 组", "第 5 组"]
    roles = ["data", "mem", "gold", "io", "data"]
    w = 98
    for k in range(4):
        _seg(f, x0 + k * w, x0 + (k + 1) * w - 3, 52, 34, roles[k], names[k], size=12.5)
        f.line(x0 + (k + 1) * w - 1, 44, x0 + (k + 1) * w - 1, 100, role="seq", width=1, dash=True)
    f.text(x0, 116, "周期长。一组做完才轮到下一组", 12.5, "f-ink2", anchor="start")
    f.text(422, 69, "乘法", 12, "f-ink2", anchor="end")
    w = 66
    for k in range(5):
        _seg(f, x0 + k * w, x0 + (k + 1) * w - 3, 218, 30, roles[k], names[k], size=12)
        _seg(f, x0 + (k + 1) * w, x0 + (k + 2) * w - 3, 254, 30, roles[k], names[k], size=12)
    for k in range(1, 7):
        f.line(x0 + k * w - 1, 210, x0 + k * w - 1, 296, role="seq", width=1, dash=True)
    f.text(422, 233, "第一段", 12, "f-ink2", anchor="end")
    f.text(422, 269, "第二段", 12, "f-ink2", anchor="end")
    f.text(x0, 312, "周期短了。第 1 组在加的时候，第 2 组已经在乘", 12.5, "f-ink2", anchor="start")
    f.line(24, 160, 816, 160, role="io", width=0.8)
    f.text(420, 352, "一组从头走到尾，要过两道工序，反而慢了一点；但每个周期都有一组做完，而且周期更短", 13, "f-ink", weight=600)
    f.text(420, 376, "红色是新插进去的寄存器。虚线是时钟沿", 12, "f-ink2")
    return f


@fig("timing_valid")
def valid():
    """切口像竖线，从左到右的每一根线都要被每一条竖线切到一次。"""
    f = Fig(840, 300)
    for col, (title, role) in enumerate((("每根线都穿过两级寄存器", "mem"), ("valid 少穿了一级", "hot"))):
        x = 22 + col * 412
        f.group(x, 28, 384, 214, title, role=role, size=13.5)
        cuts = [x + 142, x + 268]
        for i, cx in enumerate(cuts):
            f.line(cx, 46, cx, 232, role="seq", width=1.2, dash=True)
        rows = (("a、b", 74, "data"), ("c", 134, "data"), ("valid", 194, "ctl"))
        for name, y, r in rows:
            miss = col == 1 and name == "valid"
            f.text(x + 40, y, name, 13, "f-ink", mono=True, weight=700)
            p = (x + 66, y)
            for i, cx in enumerate(cuts):
                if miss and i == 1:
                    continue
                g = f.reg(cx - 11, y - 17, 22, 34, role="hot" if name == "valid" and col == 1 else "seq")
                f.wire(p, "h", g.x, role=r, width=1.8)
                p = g.r
            f.wire(p, "h", x + 330, role="hot" if miss else r, width=1.8)
        if col == 0:
            b1 = f.box(x + 166, 60, 80, 28, "× 两半", role="comb", size=12, rx=6)
            f.text(x + 356, 104, "一起到", 12.5, "t-mem", weight=700)
        else:
            f.box(x + 166, 60, 80, 28, "× 两半", role="comb", size=12, rx=6)
            f.text(x + 354, 104, "晚一个", 12.5, "f-ink2", weight=600)
            f.text(x + 354, 214, "早到了", 12.5, "t-hot", weight=700)
    f.text(420, 272, "切一刀，就是画一条竖线：从输入到输出的每一根线，都要在这条线上存一次，一根也不能漏", 13, "f-ink", weight=600)
    return f


@fig("timing_loop")
def loop():
    f = Fig(840, 344)
    # 左：累加器
    f.group(22, 30, 370, 178, "累加器：sum 绕回来参与下一次加法", role="seq", size=13)
    ad = f.adder(170, 110, r=19)
    r = f.reg(262, 82, 60, 56, "sum", role="seq", size=13.5, mono=True)
    f.text(46, 101, "x", 14, "f-ink", mono=True, weight=700)
    f.wire((58, 101), "h", 152, role="data")
    f.wire(ad["r"], "h", r.x, role="comb")
    f.wire(r.r, "h", 364, role="data")
    f.dot(344, 110, "data")
    f.wire((344, 110), "v", 178, "h", 126, "v", 120, "h", 153, role="data")
    f.text(236, 192, "这一圈必须在一个周期里走完", 12.5, "f-ink2")
    # 右：环里多插一级
    f.group(434, 30, 384, 178, "环里多插一级寄存器", role="hot", size=13)
    ad = f.adder(548, 110, r=19)
    m = f.reg(606, 82, 54, 56, "mid", role="hot", size=13, mono=True)
    r = f.reg(704, 82, 54, 56, "sum", role="seq", size=13, mono=True)
    f.text(456, 101, "x", 14, "f-ink", mono=True, weight=700)
    f.wire((468, 101), "h", 530, role="data")
    f.wire(ad["r"], "h", m.x, role="comb")
    f.wire(m.r, "h", r.x, role="data")
    f.wire(r.r, "h", 804, role="data")
    f.dot(782, 110, "data")
    f.wire((782, 110), "v", 178, "h", 504, "v", 120, "h", 531, role="data")
    f.text(644, 192, "现在走一圈要两个周期", 12.5, "t-hot", weight=650)
    # 下：两个互不相干的和
    f.text(420, 234, "送进 1 到 10，每个周期一个。第 1 个数走完一圈回来时，遇到的已经是第 3 个数：", 13, "f-ink", weight=600)
    for k in range(10):
        odd = k % 2 == 0
        f.cells(170 + k * 34, 252 if odd else 288, [(str(k + 1), "data" if odd else "gold")], cw=30, h=26, size=13)
    f.text(156, 265, "圈里的一个和", 12.5, "t-data", anchor="end", weight=650)
    f.text(156, 301, "圈里的另一个和", 12.5, "t-gold", anchor="end", weight=650)
    f.text(524, 265, "1 + 3 + 5 + 7 + 9 = 25", 13, "f-ink", anchor="start", mono=True, weight=600)
    f.text(524, 301, "2 + 4 + 6 + 8 + 10 = 30", 13, "f-ink", anchor="start", mono=True, weight=600)
    f.text(420, 332, "电路没有坏，它只是变成了两个轮流用同一个加法器的累加器", 12.5, "f-ink2")
    return f


@fig("timing_ways")
def ways():
    """五种办法，各画一张改之前、改之后的小图。"""
    f = Fig(840, 344)
    w, gap = 150, 12
    titles = [("换结构", "comb"), ("平衡", "seq"), ("插流水", "data"), ("并行", "mem"), ("放宽功能", "gold")]
    notes = ["串着算改成树，\n走的级数变少", "寄存器挪个位置，\n两段一样长", "多加一级寄存器，\n每段都变短", "同样的电路放两份，\n各干一半的活", "允许晚一个周期，\n长链从中间断开"]
    for y, s in ((104, "之前"), (222, "之后")):
        f.text(6, y, s, 12.5, "f-ink2", anchor="start", weight=650)

    def regs(xs, y, h=52, roles=None):
        for i, x in enumerate(xs):
            f.rect(x - 5, y - h / 2, 10, h, f"f-{roles[i] if roles else 'seq'}", 2, 'stroke-width="1.4"')

    def bar(x0, x1, y, h=30, role="comb"):
        f.rect(x0, y - h / 2, x1 - x0, h, f"f-{role}", 5, 'stroke-width="1.4"')

    for k, ((t, role), n) in enumerate(zip(titles, notes)):
        x = 38 + k * (w + gap)
        f.text(x + w / 2, 22, t, 14.5, f"t-{role}", weight=700)
        f.rect(x, 42, w, 124, "f-paper", 9, 'stroke-width="1"')
        f.rect(x, 172, w, 104, "f-paper", 9, 'stroke-width="1"')
        f.text(x + w / 2, 310, n, 12, "f-ink2")
        y1, y2 = 104, 224
        if k == 0:
            for i in range(5):                                      # 一串
                f.raw(f'<circle cx="{x + 21 + i * 27}" cy="{y1}" r="9" class="f-comb" stroke-width="1.4"/>')
                if i:
                    f.line(x + 21 + (i - 1) * 27 + 9, y1, x + 21 + i * 27 - 9, y1, role="data", width=1.4, arrow=False)
                f.line(x + 21 + i * 27, y1 - 28, x + 21 + i * 27, y1 - 9, role="data", width=1.3)
            lv = [[(34, y2 - 30), (34, y2 - 10), (34, y2 + 10), (34, y2 + 30)], [(78, y2 - 20), (78, y2 + 20)], [(122, y2)]]
            for a, b in ((0, 1), (1, 2)):
                for i, (px, py) in enumerate(lv[a]):
                    qx, qy = lv[b][i // 2]
                    f.line(x + px + 8, py, x + qx - 9, qy, role="data", width=1.3)
            for col in lv:
                for px, py in col:
                    f.raw(f'<circle cx="{x + px}" cy="{py}" r="8" class="f-comb" stroke-width="1.4"/>')
        elif k == 1:
            bar(x + 22, x + 100, y1)
            bar(x + 114, x + 128, y1)
            regs([x + 14, x + 107, x + 136], y1, roles=["seq", "hot", "seq"])
            bar(x + 22, x + 68, y2)
            bar(x + 82, x + 128, y2)
            regs([x + 14, x + 75, x + 136], y2, roles=["seq", "hot", "seq"])
        elif k == 2:
            bar(x + 22, x + 128, y1)
            regs([x + 14, x + 136], y1)
            bar(x + 22, x + 68, y2)
            bar(x + 82, x + 128, y2)
            regs([x + 14, x + 75, x + 136], y2, roles=["seq", "hot", "seq"])
        elif k == 3:
            bar(x + 22, x + 128, y1)
            regs([x + 14, x + 136], y1)
            for dy in (-22, 22):
                bar(x + 22, x + 128, y2 + dy, 24)
                regs([x + 14, x + 136], y2 + dy, 36)
        else:
            f.text(x + w / 2, y1 - 40, "64 位一口气加完", 11.5, "f-ink2")
            bar(x + 14, x + 136, y1, 26)
            f.wire((x + 130, y1), "h", x + 20, role="hot", width=1.8)
            f.text(x + w / 2, y1 + 34, "进位走 64 位", 11.5, "f-ink2")
            bar(x + 88, x + 136, y2 - 12, 26)
            bar(x + 14, x + 60, y2 - 12, 26)
            f.wire((x + 131, y2 - 12), "h", x + 93, role="hot", width=1.8)
            f.wire((x + 56, y2 - 12), "h", x + 19, role="hot", width=1.8)
            regs([x + 74], y2 - 12, 34, ["hot"])
            f.text(x + w / 2, y2 + 32, "先存一级，再往上传", 11.5, "f-ink2")
    return f
