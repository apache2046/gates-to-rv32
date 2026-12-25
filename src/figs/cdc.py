"""第 cdc 章（跨时钟域与复位）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("cdc_slide")
def slide():
    """两个周期差一点点的时钟：沿与沿的距离一直在变，隔一阵必然撞上一次。"""
    f = Fig(860, 196)
    x0, ca, cb, off = 96, 50, 46, 24
    f.wave(x0, 30, "p" * 15, cell=ca, h=26, role="seq", name="clk_a")
    f.wave(x0 + off, 104, "p" * 15, cell=cb, h=26, role="data", name="")
    f.text(x0 - 10, 117, "clk_b", 13, "f-ink", mono=True, weight=700, anchor="end")
    for i in range(1, 14):
        xa = x0 + i * ca
        xb = min((x0 + off + j * cb for j in range(15)), key=lambda v: abs(v - xa))
        near = abs(xb - xa) < 3
        f.line(xa, 62, xa, 98, role="hot" if near else "io", width=2.4 if near else 1.2, dash=not near)
        if near:
            f.rect(xa - 12, 24, 24, 112, "f-hot", 6, 'opacity=".35"')
            f.text(xa, 150, "撞上了", 12.5, "t-hot", weight=700)
    f.text(x0 + 375, 180, "clk_a 的每个上升沿，离最近的 clk_b 上升沿有多远？每个周期挪一点，隔一阵就会正好撞上", 13, "f-ink2")
    return f


@fig("cdc_window")
def window():
    """撞进窗口的次数 = 窗口宽 × 每秒几个窗口 × 每秒变几次。"""
    f = Fig(860, 232)
    x0, cell = 90, 124
    f.wave(x0, 34, "pppppp", cell=cell, h=28, role="seq", name="clk")
    for i in range(1, 6):
        x = x0 + i * cell
        f.rect(x - 7, 28, 12, 118, "f-hot", 3, 'opacity=".75"')
    f.text(x0 + cell - 1, 16, "窗口 T_W", 12.5, "t-hot", weight=700)
    f.text(x0 - 10, 122, "d", 13, "f-ink", mono=True, weight=700, anchor="end")
    # d 在一些随意的时刻变
    pts = [38, 176, 205, 352, 494, 560, 700]
    lvl, d, y1, y0 = 0, f"M{x0},{132}", 108, 132
    for p in pts:
        d += f" H{x0 + p}"
        lvl ^= 1
        d += f" V{y1 if lvl else y0}"
    d += f" H{x0 + 744}"
    f.raw(f'<path d="{d}" class="f-wire s-data" style="stroke-width:2"/>')
    hit = x0 + 494
    f.wire((hit, 172), "v", 140, role="hot", width=2)
    f.text(hit, 184, "这一次变化落进了窗口", 12.5, "t-hot", weight=700)
    f.text(430, 214, "每秒撞上几次 = 窗口有多宽（T_W）× 每秒有几个窗口（f_c）× 每秒变几次（f_d）", 13.5, "f-ink", weight=650)
    return f


@fig("cdc_settle")
def settle():
    """两级同步器里，第一级有将近一个周期可以慢慢稳定。"""
    f = Fig(860, 262)
    x0, cell = 96, 300
    e1, e2 = x0 + 60, x0 + 60 + cell * 2
    f.raw(f'<path d="M{x0},58 H{e1} V32 H{e1 + cell} V58 H{e2} V32 H{e2 + 70}" class="f-wire s-seq" style="stroke-width:2"/>')
    f.text(x0 - 10, 45, "clk", 13, "f-ink", mono=True, weight=700, anchor="end")
    f.raw(f'<path d="M{x0},104 H{e1 - 4} V80 H{e2 + 70}" class="f-wire s-data" style="stroke-width:2"/>')
    f.text(x0 - 10, 92, "d", 13, "f-ink", mono=True, weight=700, anchor="end")
    # m：先是说不清，然后落到一边
    xm = e1 + 40
    f.raw(f'<path d="M{x0},150 H{xm} " class="f-wire s-data" style="stroke-width:2"/>')
    f.rect(xm, 126, 210, 24, "f-hot", 3)
    f.text(xm + 105, 138, "停在半空，说不清是 0 是 1", 12, "t-hot", weight=650)
    f.raw(f'<path d="M{xm + 210},126 H{e2 + 70}" class="f-wire s-data" style="stroke-width:2"/>')
    f.text(x0 - 10, 138, "m", 13, "f-ink", mono=True, weight=700, anchor="end")
    f.raw(f'<path d="M{x0},196 H{e2 + 40} V172 H{e2 + 70}" class="f-wire s-data" style="stroke-width:2"/>')
    f.text(x0 - 10, 184, "q", 13, "f-ink", mono=True, weight=700, anchor="end")
    for x in (e1, e2):
        f.line(x, 26, x, 226, role="seq", width=1.2, dash=True)
    f.brace(e1, e1 + 40, 212, "", up=False, role="io")
    f.text(e1 + 20, 238, "时钟到输出", 12, "f-ink2")
    f.brace(e1 + 44, e2 - 26, 212, "S：留给它慢慢稳定的时间", up=False, role="mem", size=13)
    f.brace(e2 - 24, e2, 212, "", up=False, role="io")
    f.text(e2 - 8, 238, "建立时间", 12, "f-ink2")
    f.text(e1, 16, "第一级采样", 12.5, "t-seq", weight=650)
    f.text(e2, 16, "第二级来看 m", 12.5, "t-seq", weight=650)
    return f


@fig("cdc_rules")
def rules():
    """三条规矩，每条一个错的一个对的。"""
    f = Fig(880, 330)
    cols = [(8, "源头是触发器"), (301, "第一级只接第二级"), (594, "只同步一次")]
    for x, t in cols:
        f.group(x, 24, 278, 296, t, role="io", size=13)
        f.line(x + 14, 172, x + 264, 172, role="io", width=1, dash=True)
        f.text(x + 16, 52, "✗", 17, "t-hot", weight=800, anchor="start")
        f.text(x + 16, 198, "✓", 17, "t-mem", weight=800, anchor="start")

    def ff(x, y, role="data"):
        return f.reg(x, y, 32, 36, "", role=role)
    # ① 错：与门直接进同步器
    x = cols[0][0]
    g = f.gate("and", x + 70, 80, s=0.9, role="hot")
    f.wire((x + 30, g["a"][1]), "h", g["a"][0], role="data", arrow=False)
    f.wire((x + 30, g["b"][1]), "h", g["b"][0], role="data", arrow=False)
    a = ff(x + 156, 77)
    b = ff(x + 214, 77)
    f.wire(g["o"], "h", a.x, role="hot", width=2.2)
    f.wire(a.r, "h", b.x, role="data")
    f.text(x + 139, 142, "门的输出有毛刺，正好被采到", 12.3, "f-ink2")
    # ① 对：先存一级
    g = f.gate("and", x + 44, 226, s=0.9)
    f.wire((x + 16, g["a"][1]), "h", g["a"][0], role="seq", arrow=False)
    f.wire((x + 16, g["b"][1]), "h", g["b"][0], role="seq", arrow=False)
    s = ff(x + 110, 223, "seq")
    a = ff(x + 172, 223)
    b = ff(x + 226, 223)
    f.wire(g["o"], "h", s.x, role="seq")
    f.wire(s.r, "h", a.x, role="seq", width=2.2)
    f.wire(a.r, "h", b.x, role="data")
    f.text(x + 139, 292, "在自己的时钟域里先存一级", 12.3, "f-ink2")
    # ② 错：第一级的输出被两处用
    x = cols[1][0]
    a = ff(x + 60, 77)
    b = ff(x + 124, 77)
    c = f.box(x + 192, 112, 62, 34, "逻辑", role="hot", size=12.5)
    f.wire((x + 26, a.cy), "h", a.x, role="data")
    f.wire(a.r, "h", b.x, role="hot", width=2.2)
    f.dot(x + 108, a.cy, "hot")
    f.wire((x + 108, a.cy), "v", c.cy, "h", c.x, role="hot", width=2.2)
    f.text(x + 118, 154, "还没稳定就有人用了", 12.3, "f-ink2")
    # ② 对
    a = ff(x + 60, 223)
    b = ff(x + 124, 223)
    c = f.box(x + 192, 224, 62, 34, "逻辑", role="comb", size=12.5)
    f.wire((x + 26, a.cy), "h", a.x, role="data")
    f.wire(a.r, "h", b.x, role="data", width=2.2)
    f.wire(b.r, "h", c.x, role="data")
    f.text(x + 139, 292, "两级挨着放，中间什么也没有", 12.3, "f-ink2")
    # ③ 错：同一个信号同步两次
    x = cols[2][0]
    for y, r in ((58, "hot"), (108, "hot")):
        a = ff(x + 84, y)
        b = ff(x + 138, y)
        f.wire((x + 52, y + 18), "h", a.x, role="data")
        f.wire(a.r, "h", b.x, role="data")
        f.wire(b.r, "h", x + 206, role=r, width=2.2)
    f.wire((x + 24, 101), "h", x + 52, role="data", arrow=False)
    f.wire((x + 52, 76), "v", 126, role="data", arrow=False)
    f.text(x + 236, 101, "可能差\n一个周期", 12, "t-hot", weight=650)
    # ③ 对
    a = ff(x + 66, 223)
    b = ff(x + 120, 223)
    f.wire((x + 26, a.cy), "h", a.x, role="data")
    f.wire(a.r, "h", b.x, role="data")
    f.wire(b.r, "h", x + 186, role="data", arrow=False)
    f.wire((x + 186, b.cy), "v", 224, "h", x + 246, role="data")
    f.wire((x + 186, b.cy), "v", 258, "h", x + 246, role="data")
    f.dot(x + 186, b.cy, "data")
    f.text(x + 139, 292, "同步完了再分给各处", 12.3, "f-ink2")
    return f


@fig("cdc_toggle")
def toggle():
    """脉冲同步器：脉冲 → 电平翻转 → 两级同步 → 和上一个周期比较。"""
    f = Fig(860, 190)
    f.group(12, 24, 284, 150, "clk_a 域", role="seq")
    f.group(356, 24, 492, 150, "clk_b 域", role="data")
    f.text(66, 88, "pulse_a", 13, "f-ink", mono=True, weight=650)
    t = f.reg(166, 68, 96, 58, "tog_a", "来一次翻一次", role="seq", size=13.5, mono=True)
    f.wire((102, 97), "h", t.x, role="seq")
    a = f.reg(374, 74, 52, 46, "m", role="data", size=13.5, mono=True)
    b = f.reg(460, 74, 58, 46, "tog_b", role="data", size=12.5, mono=True)
    c = f.reg(590, 112, 70, 46, "tog_b_q", role="data", size=12, mono=True)
    f.wire(t.r, "h", a.x, role="gold", width=2.6)
    f.text(326, 82, "电平", 12, "t-gold", weight=700)
    f.wire(a.r, "h", b.x, role="data")
    g = f.gate("xor", 706, 82, role="comb")

    f.wire((b.x2, 97), "h", 552, "v", g["a"][1], "h", g["a"][0], role="data")
    f.dot(552, 97, "data")
    f.wire((552, 97), "v", 135, "h", c.x, role="data")
    f.wire(c.r, "h", 684, "v", g["b"][1], "h", g["b"][0], role="data")
    f.wire(g["o"], "h", 776, role="comb")
    f.text(808, 99, "pulse_b", 13, "f-ink", mono=True, weight=650)
    f.text(640, 60, "和上一个周期不一样，就是来过一次", 12.3, "f-ink2")
    return f


@fig("cdc_hsfig")
def hsfig():
    """握手过桥：只有 req、ack 过同步器，数据摆着不动。"""
    f = Fig(860, 300)
    f.group(12, 24, 330, 260, "clk_a 域", role="seq")
    f.group(518, 24, 330, 260, "clk_b 域", role="data")
    h = f.reg(150, 56, 110, 54, "hold", "对面确认之前不变", role="seq", size=14, mono=True)
    d = f.reg(610, 56, 110, 54, "b_data", "看到请求才采", role="data", size=14, mono=True)
    f.text(58, 83, "a_data", 12.5, "f-ink", mono=True, weight=650)
    f.wire((92, 83), "h", h.x, role="seq", bus=True)
    f.wire(h.r, "h", d.x, role="mem", bus=True, width=3)
    f.text(430, 66, "数据：不过同步器", 13, "t-mem", weight=700)
    f.wire(d.r, "h", 776, role="data", bus=True)
    f.text(808, 83, "b_data", 12.5, "f-ink", mono=True, weight=650)
    r = f.reg(150, 150, 110, 46, "req_a", role="seq", size=14, mono=True)
    k = f.reg(610, 222, 110, 46, "ack_b", role="data", size=14, mono=True)
    s1 = f.box(538, 152, 52, 42, "同步", role="gold", size=12.5)
    s2 = f.box(270, 224, 52, 42, "同步", role="gold", size=12.5)
    f.wire(r.r, "h", s1.x, role="gold", width=2.4)
    f.text(430, 158, "req：翻一次 = 数据摆好了", 13, "t-gold", weight=700)
    f.wire(s1.r, "h", 665, "v", d.y2, role="data")
    f.text(722, 140, "采数据", 12, "t-data", weight=650)
    f.wire(k.l, "h", s2.x2, role="gold", width=2.4)
    f.text(430, 230, "ack：翻一次 = 我拿走了", 13, "t-gold", weight=700)
    f.wire(s2.l, "h", 205, "v", r.y2, role="seq")
    f.text(104, 226, "req = ack\n才接下一个", 12, "t-seq", weight=650)
    return f


@fig("cdc_fifo")
def fifo():
    """异步 FIFO 的结构：一块存储，两个指针，指针换成格雷码过桥。"""
    f = Fig(860, 360)
    f.group(12, 24, 372, 322, "wclk 域", role="seq")
    f.group(476, 24, 372, 322, "rclk 域", role="data")
    m = f.box(330, 52, 200, 62, "mem", "写好以后就不动，直到读走", role="mem", size=15, mono=True)
    f.text(58, 72, "in_data", 12.5, "f-ink", mono=True, weight=650)
    f.wire((92, 72), "h", m.x, role="seq", bus=True)
    f.text(806, 72, "out_data", 12.5, "f-ink", mono=True, weight=650)
    f.wire((m.x2, 72), "h", 768, role="data", bus=True)
    w = f.reg(110, 150, 104, 50, "wbin", "二进制", role="seq", size=13.5, mono=True)
    wg = f.reg(256, 150, 104, 50, "wgray", "格雷码", role="seq", size=13.5, mono=True)
    r = f.reg(646, 150, 104, 50, "rbin", "二进制", role="data", size=13.5, mono=True)
    rg = f.reg(500, 150, 104, 50, "rgray", "格雷码", role="data", size=13.5, mono=True)
    f.wire(w.r, "h", wg.x, role="seq")
    f.wire(r.l, "h", rg.x2, role="data")
    f.wire((w.cx, w.y), "v", 96, "h", m.x, role="seq", dash=True)
    f.text(236, 111, "写地址", 12, "t-seq", weight=650)
    f.wire((r.cx, r.y), "v", 96, "h", m.x2, role="data", dash=True)
    f.text(624, 111, "读地址", 12, "t-data", weight=650)
    s1 = f.box(646, 240, 104, 40, "同步 × 4", "", role="gold", size=13)
    s2 = f.box(110, 240, 104, 40, "同步 × 4", "", role="gold", size=13)
    f.wire((wg.cx, wg.y2), "v", 250, "h", s1.x, role="gold", width=2.6)
    f.wire((rg.cx, rg.y2), "v", 270, "h", s2.x2, role="gold", width=2.6)
    f.text(430, 238, "写指针过去", 12.5, "t-gold", weight=700)
    f.text(430, 286, "读指针过来", 12.5, "t-gold", weight=700)
    e = f.box(622, 304, 152, 30, "相同 → 空", role="comb", size=13)
    u = f.box(86, 304, 152, 30, "多绕一圈 → 满", role="comb", size=13)
    f.wire(s1.b, "v", e.y, role="data")
    f.wire(s2.b, "v", u.y, role="seq")

    return f


@fig("cdc_resets")
def resets():
    """一个复位引脚，每个时钟域一个复位同步器；开始的时刻不等时钟，松开的时刻跟着各自的时钟。"""
    f = Fig(860, 252)
    p = f.box(20, 92, 120, 56, "arst_n", "引脚", role="io", size=14, mono=True)
    for i, (y, clk, role) in enumerate(((30, "clk_sys", "seq"), (98, "clk_pix", "data"), (166, "clk_tck", "ctl"))):
        s = f.reg(262, y, 150, 46, "复位同步器", role=role, size=13.5)
        g = f.box(560, y, 190, 46, f"{clk} 域的全部触发器", role=role, size=12.5)
        f.wire(p.r, "h", 200, "v", s.cy, "h", s.x, role="io") if y != 98 else f.wire(p.r, "h", s.x, role="io")
        f.wire(s.r, "h", g.x, role=role, width=2.4)
        f.text(486, y + 11, ["rst_sys_n", "rst_pix_n", "rst_tck_n"][i], 12, f"t-{role}", mono=True, weight=650)
    f.text(430, 238, "开始：不等时钟，一起生效　　松开：每个域跟着自己的时钟", 13, "f-ink", weight=650)
    return f


@fig("cdc_mux")
def mux():
    """无毛刺时钟切换的结构：两条支路互相锁着。"""
    f = Fig(860, 296)
    f.text(44, 148, "sel", 13.5, "f-ink", mono=True, weight=700)
    rows = ((36, "clk_a", "seq", "a"), (178, "clk_b", "data", "b"))
    ends = []
    for y, clk, role, n in rows:
        g = f.gate("and", 176, y + 10, s=1.15, role=role)
        a = f.reg(300, y + 5, 92, 50, f"{n}_q", "上升沿", role=role, size=13.5, mono=True)
        b = f.reg(446, y + 5, 92, 50, f"{n}_on", "下降沿", role=role, size=13.5, mono=True)
        k = f.gate("and", 640, y + 10, s=1.15, role="gold")
        f.wire(g["o"], "h", a.x, role=role)
        f.wire(a.r, "h", b.x, role=role)
        f.wire((b.x2, k["a"][1]), "h", k["a"][0], role=role)
        f.text(590, y + 72, clk, 13, f"t-{role}", mono=True, weight=700)
        f.wire((612, y + 72), "h", 626, "v", k["b"][1], "h", k["b"][0], role=role)
        ends.append((g, b, k))
    (ga, ba, ka), (gb, bb, kb) = ends
    f.wire((62, 148), "h", 100, "v", ga["a"][1], "h", ga["a"][0] - 7, role="ctl")
    f.wire((100, 148), "v", gb["b"][1], "h", gb["b"][0], role="ctl")
    f.dot(100, 148, "ctl")
    f.raw(f'<circle cx="{ga["a"][0] - 4}" cy="{ga["a"][1]}" r="3.6" class="f-seq" stroke-width="1.4"/>')
    # 互锁：a_on 反相后去锁 b，b_on 反相后去锁 a
    f.wire((ba.cx, ba.y2), "v", 122, "h", 146, "v", gb["a"][1], "h", gb["a"][0] - 7, role="hot", width=2)
    f.wire((bb.cx, bb.y), "v", 160, "h", 128, "v", ga["b"][1], "h", ga["b"][0] - 7, role="hot", width=2)
    f.raw(f'<circle cx="{gb["a"][0] - 4}" cy="{gb["a"][1]}" r="3.6" class="f-data" stroke-width="1.4"/>')
    f.raw(f'<circle cx="{ga["b"][0] - 4}" cy="{ga["b"][1]}" r="3.6" class="f-seq" stroke-width="1.4"/>')
    f.text(330, 141, "对方关好了，才轮到自己", 12.8, "t-hot", weight=700)
    o = f.gate("or", 748, 126, s=1.1, role="gold")
    f.wire(ka["o"], "h", 722, "v", o["a"][1], "h", o["a"][0], role="gold")
    f.wire(kb["o"], "h", 722, "v", o["b"][1], "h", o["b"][0], role="gold")
    f.wire(o["o"], "h", 818, role="gold", width=2.4)
    f.text(818, 128, "clk_out", 12.5, "f-ink", mono=True, weight=700)
    f.text(430, 282, "开关只在自己的时钟为低的时候动（下降沿触发器），所以剪不出半截脉冲", 13, "f-ink", weight=650)
    return f


@fig("cdc_pickfig")
def pickfig():
    """该用哪一种：先问过去的是什么。"""
    f = Fig(880, 372)
    q = f.box(320, 14, 240, 44, "过去的是什么？", role="gold", size=15)
    cols = [(10, "复位", None), (152, "时钟本身", None), (294, "一位", None), (578, "好几位", None)]
    heads = {}
    for x, t, _ in cols:
        w = 128 if t in ("复位", "时钟本身") else 270 if t == "一位" else 292
        heads[t] = f.box(x, 98, w, 36, t, role="io", size=14)
        f.wire((q.cx, q.y2), "v", 78, "h", heads[t].cx, "v", 98, role="gold")

    def leaf(x, y, w, cond, name, role="mem"):
        f.text(x + w / 2, y + 12, cond, 12.2, "f-ink2", lh=1.3)
        return f.box(x, y + 40, w, 44, name, role=role, size=13)
    leaf(10, 146, 128, "每个时钟域\n都要用", "复位同步器")
    leaf(152, 146, 128, "运行中\n换一个时钟", "无毛刺切换")
    leaf(294, 146, 128, "电平，保持得\n比对面 1.5 周期长", "两级同步器")
    leaf(436, 146, 128, "一个周期宽的\n脉冲", "脉冲同步器")
    leaf(578, 146, 140, "用的时候\n绝对不变", "不同步，写明规矩")
    leaf(730, 146, 140, "每次加 1 的\n计数值", "格雷码逐位同步")
    leaf(578, 256, 140, "偶尔送一个字，\n或者要等回话", "握手")
    leaf(730, 256, 140, "连着来的\n一串数据", "异步 FIFO")
    f.note(218, 312, "多位的值，除了格雷码计数值，\n一律不许一位一位地过同步器", role="hot", size=12.8, w=390)
    return f
