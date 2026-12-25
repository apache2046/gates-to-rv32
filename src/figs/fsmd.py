"""状态机加数据通路那一章（fsmd）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("fsmd_idea")
def idea():
    f = Fig(840, 250)
    c = f.box(92, 66, 190, 110, "控制器", "状态机：现在该做哪一步", role="ctl", size=15)
    f.group(482, 44, 338, 152, "数据通路", role="data", size=13)
    r = f.reg(504, 82, 104, 74, "寄存器", "存着变量", role="seq", size=13.5)
    a = f.box(686, 82, 112, 74, "运算单元", "加、减、比较", role="comb", size=13.5)
    f.wire(r.p("r", .3), "h", a.x, role="data")
    f.wire(a.p("l", .74), "h", r.x2, role="data")
    f.wire(c.p("r", .255), "h", 482, role="ctl", width=2)
    f.text(382, 78, "控制信号：装入、减、移位……", 12, "t-ctl", weight=650)
    f.wire((482, 150), "h", c.x2, role="comb", width=2)
    f.text(382, 167, "状态信号：相等了吗、数满了吗", 12, "t-comb", weight=650)
    f.wire((10, 94), "h", c.x, role="ink")
    f.text(8, 78, "start", 12.5, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((c.x, 150), "h", 10, role="ink")
    f.text(8, 167, "busy done", 12.5, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((560, 16), "v", 82, role="ink")
    f.text(572, 20, "操作数", 12.5, "f-ink", anchor="start", weight=600)
    f.wire((560, 156), "v", 226, role="ink")
    f.text(572, 226, "结果", 12.5, "f-ink", anchor="start", weight=600)
    f.text(382, 226, "控制器不碰数据，数据通路不做决定", 12.5, "f-ink2")
    return f


@fig("fsmd_gcd")
def gcd():
    f = Fig(840, 362)
    st = f.box(296, 14, 200, 56, "状态机", "IDLE ⇄ RUN", role="ctl", size=14.5)
    f.wire((210, 30), "h", 296, role="ink")
    f.text(202, 30, "start", 12.5, "f-ink", mono=True, weight=700, anchor="end")
    f.wire((296, 56), "h", 210, role="ink")
    f.text(202, 56, "busy done", 12.5, "f-ink", mono=True, weight=700, anchor="end")
    m1, m2 = f.mux(96, 128, h=60, w=26, labels=["a", ""], sel_top=True), f.mux(96, 226, h=60, w=26, labels=["b", ""], sel_top=True)
    x, y = f.reg(162, 134, 84, 48, "x", role="seq", mono=True, size=15), f.reg(162, 232, 84, 48, "y", role="seq", mono=True, size=15)
    f.wire(m1["o"], "h", x.x, role="data")
    f.wire(m2["o"], "h", y.x, role="data")
    for m, n in ((m1, "a"), (m2, "b")):
        f.wire((46, m["i"][0][1]), "h", m["i"][0][0], role="data")
        f.text(38, m["i"][0][1], n, 13.5, "f-ink", mono=True, weight=700, anchor="end")
    cmp_ = f.box(344, 130, 134, 56, "比较", "谁大？可以停了吗？", role="comb", size=13.5)
    swp = f.box(344, 228, 134, 56, "换位", "大的放上面", role="comb", size=13.5)
    f.wire(x.r, "h", cmp_.x, role="data")
    f.dot(300, x.cy, "data")
    f.wire((300, x.cy), "v", swp.p("l", .3)[1], "h", swp.x, role="data")
    f.wire(y.r, "h", 272, role="data", arrow=False)
    f.dot(272, y.cy, "data")
    f.wire((272, y.cy), "v", swp.p("l", .74)[1], "h", swp.x, role="data")
    f.wire((272, y.cy), "v", cmp_.p("l", .8)[1], "h", cmp_.x, role="data")
    sub = f.adder(590, 256, r=19, sym="−")
    f.wire((swp.x2, sub["tl"][1]), "h", sub["tl"][0], role="data")
    f.wire((swp.x2, sub["bl"][1]), "h", sub["bl"][0], role="data")
    f.text(520, 234, "大", 12, "t-data", weight=650)
    f.text(520, 282, "小", 12, "t-data", weight=650)
    f.wire(sub["r"], "h", 648, "v", 334, "h", 66, "v", m1["i"][1][1], "h", m1["i"][1][0], role="data")
    f.dot(66, m2["i"][1][1], "data")
    f.wire((66, m2["i"][1][1]), "h", m2["i"][1][0], role="data")
    f.text(360, 322, "差，写回原来大的那一个", 12, "t-data", weight=650)
    f.wire(cmp_.t, "v", st.y2, role="comb")
    f.text(424, 100, "over", 12.5, "t-comb", mono=True, weight=700, anchor="start")
    f.wire((316, 70), "v", 108, "h", 109, "v", 131, role="ctl", dash=True)
    f.text(216, 96, "load　sub", 12.5, "t-ctl", mono=True, weight=700)
    f.text(690, 126, "软件里的一个循环体，", 12.5, "f-ink2")
    f.text(690, 146, "在这里是一个周期：", 12.5, "f-ink2")
    f.text(690, 166, "比较、换位、相减、写回", 12.5, "f-ink2")
    f.text(690, 186, "都在两个时钟沿之间做完", 12.5, "f-ink2")
    return f


@fig("fsmd_proto")
def proto():
    f = Fig(840, 372)
    cell, x0 = 42, 128
    rows = [
        ("① done 只高一个周期", "01000000000", "00000001000", [(7, "只有这一个周期")], "没有人在看，就错过了", "hot"),
        ("② done 一直高到下一次 start", "01000000100", "11000001100", [(1, "start 已经给出，done 还是上一次的")], "太早去看，拿到的是旧结果", "hot"),
        ("③ 互相等：都看到对方了才放下", "01111111000", "00000011110", [(6, "start 等 done"), (8, "done 等 start 放下")], "不会错过，也不会看错；每次多用几个周期", "mem"),
    ]
    for i, (title, st, dn, marks, verdict, role) in enumerate(rows):
        y = 14 + i * 122
        f.text(10, y + 4, title, 13.5, "f-ink", anchor="start", weight=700)
        for k in range(12):
            f.line(x0 + k * cell, y + 20, x0 + k * cell, y + 92, role="line", width=.8)
        f.wave(x0, y + 26, st, cell=cell, h=20, role="ctl", name="start")
        f.wave(x0, y + 62, dn, cell=cell, h=20, role="data", name="done")
        for n, (k, note) in enumerate(marks):
            if len(marks) == 1:
                f.text(x0 + (k + .5) * cell, y + 98, note, 11.5, f"t-{role}", weight=600)
            else:
                f.text(x0 + (k + 1 - n) * cell, y + 98, note, 11.5, f"t-{role}", weight=600, anchor=("end", "start")[n])
            f.rect(x0 + k * cell + 1, y + 22, cell - 2, 64, f"f-{role}", 3, 'stroke="none" opacity=".35"')
        f.text(x0 + 11 * cell + 18, y + 54, verdict if len(verdict) < 14 else "", 12.5, f"t-{role}", anchor="start", weight=650)
        if len(verdict) >= 14:
            f.text(x0 + 11 * cell + 18, y + 44, "不会错过，也不会看错；", 12.5, f"t-{role}", anchor="start", weight=650)
            f.text(x0 + 11 * cell + 18, y + 64, "每次多用几个周期", 12.5, f"t-{role}", anchor="start", weight=650)
    return f


@fig("fsmd_rows")
def rows():
    f = Fig(840, 316)
    f.text(180, 18, "纸上的竖式", 14, "f-ink", weight=700)
    f.text(600, 18, "三个寄存器，每个周期开始时的样子", 14, "f-ink", weight=700)
    cw, right = 26, 296                                   # 竖式：每一位一格，右对齐

    def num(y, bits, role=None, shift=0, dim=False):
        for k, c in enumerate(reversed(bits)):
            f.text(right - (k + shift) * cw, y, c, 16, "f-dim" if dim else (f"t-{role}" if role else "f-ink"), mono=True, weight=650)
    num(48, "1101")
    f.text(right + 40, 48, "13", 12.5, "f-ink2", mono=True)
    num(76, "1011", "ctl")
    f.text(right + 40, 76, "11", 12.5, "f-ink2", mono=True)
    f.text(right - 4 * cw - 6, 76, "×", 16, "f-ink", weight=650)
    f.line(right - 7 * cw - 14, 94, right + 16, 94, width=1.4)
    partial = [("1101", 0, True), ("1101", 1, True), ("0000", 2, False), ("1101", 3, True)]
    for i, (b, s, on) in enumerate(partial):
        y = 116 + i * 38
        num(y, b, "data" if on else None, s, not on)
        f.text(18, y, f"第 {i + 1} 位是 {'1' if on else '0'}", 12.5, "t-ctl" if on else "f-dim", anchor="start", weight=600)
    f.line(right - 7 * cw - 14, 252, right + 16, 252, width=1.4)
    num(276, "10001111", "seq")
    f.text(right + 40, 276, "143", 12.5, "t-seq", mono=True, weight=700)
    # 右边：三个寄存器
    head = [("周期", "io"), ("mcand", "io"), ("mplier", "io"), ("acc", "io"), ("这个周期做什么", "io")]
    tab = [head, ["1", "1101 = 13", ("1011", "ctl"), "0", "加 13"], ["2", "26", ("101", "ctl"), "13", "加 26"],
           ["3", "52", ("10", "ctl"), "39", "不加"], ["4", "104", ("1", "ctl"), "39", "加 104"], ["5", "208", ("0", "ctl"), ("143", "seq"), "不用再加了"]]
    f.grid(368, 40, tab, [44, 104, 92, 78, 142], rh=38, size=12.5)
    f.text(600, 286, "mcand 每个周期左移一位，mplier 右移一位，永远只看最低位", 12.2, "f-ink2")
    return f


@fig("fsmd_mul")
def mul():
    f = Fig(840, 336)
    st = f.box(292, 14, 216, 56, "状态机", "IDLE ⇄ RUN", role="ctl", size=14.5)
    cnt = f.reg(600, 16, 150, 52, "cnt", "正在做第几位", role="seq", mono=True, size=13.5)
    f.wire(cnt.l, "h", st.x2, role="comb")
    f.text(554, 28, "最后一位了", 11.5, "t-comb", weight=600)
    mc = f.reg(54, 134, 210, 52, "mcand", "2N 位，每个周期左移一位", role="seq", mono=True, size=13.5)
    mp = f.reg(560, 134, 210, 52, "mplier", "N 位，每个周期右移一位", role="seq", mono=True, size=13.5)
    ad = f.adder(330, 216, r=17)
    ac = f.reg(232, 262, 196, 54, "acc", "2N 位，加到现在的和", role="seq", mono=True, size=13.5)
    f.wire(mc.b, "v", 216, "h", 313, role="data")
    f.wire(ad["b"], "v", ac.y, role="data")
    f.wire(ac.p("r", .28), "h", 474, "v", 216, "h", 347, role="data")
    f.wire(mp.p("b", .12), "v", ac.p("r", .78)[1], "h", ac.x2, role="ctl")
    f.text(596, 288, "mplier[0]：是 1，这一行才加进去", 12, "t-ctl", anchor="start", weight=650)
    f.wire(ac.l, "h", 150, role="data", width=2.2)
    f.text(140, 289, "p", 14, "f-ink", mono=True, weight=700, anchor="end")
    f.wire((330, 70), "v", 102, "h", mc.cx, "v", 134, role="ctl", dash=True)
    f.wire((470, 70), "v", 102, "h", mp.cx, "v", 134, role="ctl", dash=True)
    f.text(400, 90, "装入、移位", 12, "t-ctl", weight=650)
    f.text(24, 146, "a", 13.5, "f-ink", mono=True, weight=700)
    f.wire((30, 160), "h", 54, role="data")
    f.text(806, 146, "b", 13.5, "f-ink", mono=True, weight=700)
    f.wire((800, 160), "h", 770, role="data")
    f.text(400, 180, "只有一个加法器", 12.5, "t-comb", weight=650)
    return f


@fig("fsmd_div")
def div():
    f = Fig(840, 292)
    cw, x0 = 34, 96
    f.text(x0 + 4 * cw, 18, "rem：余数", 13.5, "f-ink", weight=700)
    f.text(x0 + 8.6 * cw + 4 * cw, 18, "quo：左边是还没用过的被除数，右边是已经求出的商", 13.5, "f-ink", weight=700)
    qx = x0 + 8.6 * cw

    def pair(y, name, rem, quo, left):
        f.text(x0 - 12, y + 15, name, 12.5, "f-ink2", anchor="end")
        f.cells(x0, y, [(c, "seq") for c in rem], cw=cw, h=30, size=14)
        f.cells(qx, y, [(c, "io" if k < left else "mem") for k, c in enumerate(quo)], cw=cw, h=30, size=14)
    pair(40, "第 5 步之前", "00000101", "10000001", 4)
    # 被除数的下一位跨过去
    f.wire((qx + cw / 2, 72), "v", 96, "h", x0 + 7.5 * cw, "v", 118, role="data", width=2)
    f.text(x0 + 8.3 * cw + 4, 110, "下一位跟着左移，接到余数后面", 12, "t-data", anchor="start", weight=600)
    b = f.box(x0 + 3.2 * cw, 122, 6.4 * cw, 48, "", role="comb")
    f.text(b.cx, 137, "5 × 2 + 1 = 11", 13.5, "f-ink", mono=False, weight=650)
    f.text(b.cx, 156, "11 − 7 = 4，不是负数：够减", 12.5, "f-ink")
    f.text(b.x - 12, b.cy, "试着减去除数 7", 12.5, "f-ink2", anchor="end")
    f.wire((b.x + 40, b.y2), "v", 208, role="seq", width=2)
    f.text(b.x + 28, 190, "余数换成 4", 12, "t-seq", anchor="end", weight=600)
    f.wire(b.r, "h", qx + 7.5 * cw, "v", 208, role="mem", width=2)
    f.text(qx + 4.2 * cw, 132, "够减，这一位商 1", 12, "t-mem", weight=600)
    pair(212, "第 5 步之后", "00000100", "00000011", 3)
    f.text(420, 270, "两个寄存器首尾相接，像一条传送带：被除数一位一位送走，空出来的位置正好放商", 12.5, "f-ink2")
    return f


@fig("fsmd_sample")
def sample():
    f = Fig(840, 330)
    x0, w = 100, 40
    f.text(420, 16, "一位的时间切成 16 份，在第 7、8、9 条刻度上各看一次", 13.5, "f-ink", weight=700)
    f.rect(x0, 44, 1.6 * w, 44, "f-hot", 2, 'stroke="none" opacity=".45"')
    f.rect(x0 + 14.4 * w, 44, 1.6 * w, 44, "f-hot", 2, 'stroke="none" opacity=".45"')
    f.raw(f'<path d="M{x0 - 60},84 H{x0 - 10} L{x0 + 12},48 H{x0 + 16 * w - 12} L{x0 + 16 * w + 10},84 H{x0 + 16 * w + 60}" class="f-wire s-data" style="stroke-width:2.4"/>')
    for k in range(17):
        x = x0 + k * w
        hot = k in (7, 8, 9)
        f.line(x, 96, x, 110 if not hot else 114, role="mem" if hot else "ink", width=2.4 if hot else 1.1)
        f.text(x, 124, str(k), 11.5, "t-mem" if hot else "f-dim", mono=True, weight=700 if hot else None)
        if hot:
            f.wire((x, 38), "v", 92, role="mem", width=1.8)
    f.text(x0 + 8 * w, 144, "三次里的多数算数：夹着一个很窄的干扰，也不会看错", 12.5, "t-mem", weight=650)
    f.text(x0 + .8 * w, 144, "跳变附近，电平没站稳", 12, "t-hot", weight=600)
    f.text(x0 + 15.2 * w, 144, "跳变附近", 12, "t-hot", weight=600)
    # 下半：一整帧
    fx, fw = 84, 66
    names = ["起始"] + [f"b{i}" for i in range(8)] + ["停止"]
    vals = [0, 0, 1, 0, 0, 1, 0, 1, 0, 1]
    y1, y0 = 196, 230
    d, last = [f"M{fx - 50},{y1} H{fx}"], y1
    for i, v in enumerate(vals):
        ny = y1 if v else y0
        if ny != last:
            d.append(f"V{ny}")
        d.append(f"H{fx + (i + 1) * fw}")
        last = ny
    d.append(f"H{fx + 10 * fw + 40}")
    f.raw(f'<path d="{" ".join(d)}" class="f-wire s-data" style="stroke-width:2.2"/>')
    for i, n in enumerate(names):
        cx = fx + (i + .5) * fw
        for o in (-4.2, 0, 4.2):
            f.line(cx + o, 182, cx + o, 190, role="mem", width=2)
        f.text(cx, 250, n, 12, "f-ink", mono=n.isascii(), weight=600)
        f.line(fx + i * fw, 192, fx + i * fw, 238, role="line", width=.9)
    f.wire((fx, 282), "v", 236, role="hot", width=1.8)
    f.text(fx - 40, 296, "下降沿：唯一一次对表，从这里开始数", 12.5, "t-hot", anchor="start", weight=650)
    f.wire((fx + .5 * fw, 270), "h", fx + 1.5 * fw, role="mem", both=True, width=1.5)
    f.text(fx + 1.6 * fw + 4, 270, "以后每隔一整位看一次", 12.5, "t-mem", anchor="start", weight=600)
    f.wire((fx + 9.5 * fw, 288), "v", 262, role="mem", width=1.8)
    f.text(fx + 9.5 * fw, 302, "停止位应当是 1，不是就报 frame_err", 12.5, "t-mem", weight=600)
    return f


@fig("fsmd_rxfsm")
def rxfsm():
    f = Fig(840, 300)
    y, R = 124, 36
    xs = [("QUIET", 74), ("IDLE", 238), ("START", 402), ("DATA", 566), ("STOP", 730)]
    S = {n: f.state(x, y, n, r=R, role="seq" if n == "QUIET" else "io") for n, x in xs}

    def link(a, b, up, dn, role="ink"):
        x1, x2 = S[a]["x"] + R + 1, S[b]["x"] - R - 3
        f.wire((x1, y), "h", x2, role=role)
        f.text((x1 + x2) / 2, y - 14, up, 12, "f-ink", weight=600)
        if dn:
            f.text((x1 + x2) / 2, y + 14, dn, 11.5, "f-ink2")
    link("QUIET", "IDLE", "线是 1", "")
    link("IDLE", "START", "看到 0", "从 1 数起")
    link("START", "DATA", "走完一位", "")
    link("DATA", "STOP", "收满 8 位", "")
    f.wire((74, 52), "v", y - R - 3, role="seq")
    f.text(86, 58, "rst", 12.5, "t-seq", mono=True, weight=700, anchor="start")
    f.raw(f'<path d="M548,{y - 33} C516,{y - 98} 616,{y - 98} 585,{y - 34}" class="f-wire" marker-end="url(#ah-ink)"/>')
    f.text(566, y - 94, "每一位的中点移进来一位", 12, "f-ink", weight=600)
    f.raw(f'<path d="M386,{y - 33} Q320,{y - 92} 257,{y - 34}" class="f-wire s-hot" marker-end="url(#ah-hot)"/>')
    f.text(320, y - 78, "中点又是 1：只是毛刺", 12, "t-hot", weight=600)
    f.raw(f'<path d="M712,{y + 32} Q484,{y + 116} 256,{y + 34}" class="f-wire s-mem" marker-end="url(#ah-mem)"/>')
    f.text(484, y + 62, "停止位是 1：交出这个字节", 12.5, "t-mem", weight=650)
    f.raw(f'<path d="M730,{y + 38} C700,{y + 176} 110,{y + 176} 78,{y + 39}" class="f-wire s-hot" marker-end="url(#ah-hot)"/>')
    f.text(404, y + 160, "停止位是 0：报 frame_err，丢弃，先等线安静下来", 12.5, "t-hot", weight=650)
    return f


@fig("fsmd_sys")
def sys_():
    f = Fig(840, 262)
    f.group(116, 28, 610, 178, "mulsys", role="io", size=13)
    rx = f.box(140, 118, 124, 62, "uart_rx", "线 → 字节", role="comb", mono=True, size=13.5)
    mu = f.box(360, 118, 124, 62, "mulseq", "a × b", role="comb", mono=True, size=13.5)
    tx = f.box(580, 118, 124, 62, "uart_tx", "字节 → 线", role="comb", mono=True, size=13.5)
    st = f.box(290, 46, 264, 44, "GET_A GET_B MUL PUT_HI PUT_LO", role="ctl", mono=True, size=11.5)
    f.wire((20, 149), "h", rx.x, role="data", width=2.2)
    f.wire(rx.r, "h", mu.x, role="data", width=2.2)
    f.wire(mu.r, "h", tx.x, role="data", width=2.2)
    f.wire(tx.r, "h", 822, role="data", width=2.2)
    f.wire((202, 118), "v", 68, "h", st.x, role="ctl", both=True)
    f.wire((422, 118), "v", st.y2, role="ctl", both=True)
    f.wire((642, 118), "v", 68, "h", st.x2, role="ctl", both=True)
    f.text(20, 132, "rx", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.text(822, 132, "tx", 13, "f-ink", mono=True, weight=700, anchor="end")
    for k, (x, what) in enumerate(((84, "线上的帧"), (312, "rx_data"), (532, "p"), (768, "线上的帧"))):
        f.badge(x, 149, "ABCD"[k], role="hot", r=12)
        f.text(x, 226, what, 12.5, "f-ink", mono=what.isascii(), weight=600)
        f.line(x, 163, x, 214, role="hot", width=1.1, dash=True)
    f.text(420, 250, "四个可以停下来看的地方。先问 B 对不对，一下子就少掉一半电路", 12.5, "f-ink2")
    return f


@fig("fsmd_flow")
def flow():
    f = Fig(840, 196)
    items = [("① 复现", "固定种子，最短的用例"), ("② 看规律", "哪些错，哪些不错"), ("③ 缩小范围", "时间上、层次上各二分"),
             ("④ 假设", "想一个能推翻它的实验"), ("⑤ 修", "一次只改一处"), ("⑥ 留下测试", "以后再犯，当场抓住")]
    w, gap, boxes = 128, 13.6, []
    roles = ["io", "io", "comb", "ctl", "seq", "mem"]
    for i, (t, s) in enumerate(items):
        x = 2 + i * (w + gap)
        b = f.box(x, 56, w, 74, "", role=roles[i])
        f.text(b.cx, 80, t, 14, "f-ink", weight=700)
        a, _, c = s.partition("，") if "，" in s else (s, "", "")
        if c:
            f.text(b.cx, 101, a + "，", 11.5, "f-ink2")
            f.text(b.cx, 117, c, 11.5, "f-ink2")
        else:
            f.text(b.cx, 101, s[:6], 11.5, "f-ink2")
            f.text(b.cx, 117, s[6:], 11.5, "f-ink2")
        boxes.append(b)
    for a, b in zip(boxes, boxes[1:]):
        f.wire(a.r, "h", b.x, role="ink")
    f.wire(boxes[3].b, "v", 164, "h", boxes[2].cx, "v", 130, role="hot")
    f.text((boxes[2].cx + boxes[3].cx) / 2, 180, "假设被推翻：好事，范围又小了", 12.5, "t-hot", weight=650)
    f.wire(boxes[4].t, "v", 28, "h", boxes[0].cx, "v", 56, role="hot", dash=True)
    f.text(330, 16, "改完还是错：回到开头，不要在原地一改再改", 12.5, "t-hot", weight=650)
    return f


@fig("fsmd_trace")
def trace():
    f = Fig(840, 262)
    a = f.box(14, 92, 186, 74, "", role="hot")
    f.text(a.cx, 116, "信号 S", 14.5, "f-ink", weight=700)
    f.text(a.cx, 140, "在这个时刻不对", 12.5, "f-ink")
    b = f.box(246, 70, 232, 118, "", role="io")
    f.text(b.cx, 92, "找到给它赋值的那一行", 13, "f-ink", weight=700)
    f.text(b.cx, 116, "抄下右边每个信号的值，", 12.2, "f-ink")
    f.text(b.cx, 135, "照着这一行手算一遍", 12.2, "f-ink")
    f.text(b.cx, 160, "触发器要看时钟沿之前的值", 12, "t-seq", weight=600)
    f.wire(a.r, "h", b.x, role="ink")
    outs = [(12, "右边都对，结果却不是手算的那个", "错就在这一行", "mem"),
            (98, "右边有一个不对", "换成追它，从头再来", "ctl"),
            (184, "右边都对，结果也和手算的一样", "是你以为的“应当”错了，或者测试台错了", "gold")]
    for y, cond, act, role in outs:
        o = f.box(540, y, 290, 66, "", role=role)
        f.text(o.cx, y + 22, cond, 12.5, "f-ink")
        f.text(o.cx, y + 45, act, 13, "f-ink", weight=700)
        f.wire((b.x2, b.cy), "h", 508, "v", y + 33, "h", 540, role=role)
    f.wire((540, 146), "h", 522, "v", 246, "h", a.cx, "v", a.y2, role="ctl", dash=True)
    return f


@fig("fsmd_bisect")
def bisect():
    f = Fig(840, 262)
    f.text(200, 18, "时间上二分", 14.5, "f-ink", weight=700)
    f.text(630, 18, "层次上二分", 14.5, "f-ink", weight=700)
    f.line(420, 8, 420, 250, role="line", width=1.2, dash=True)
    x0, w = 24, 360
    spans = [(0, 1, .5, True), (.5, 1, .75, False), (.5, .75, .625, True), (.625, .75, None, None)]
    for i, (a, b, m, ok) in enumerate(spans):
        y = 44 + i * 46
        f.rect(x0, y, w, 20, "f-paper", 4)
        f.rect(x0 + a * w, y, (b - a) * w, 20, "f-gold" if m is not None else "f-hot", 4)
        if m is not None:
            f.line(x0 + m * w, y - 5, x0 + m * w, y + 25, role="mem" if ok else "hot", width=2.4)
            f.text(x0 + m * w, y + 33, "这时还对" if ok else "这时已经错了", 11.5, "t-mem" if ok else "t-hot", weight=650)
    f.text(x0 + .69 * w, 44 + 3 * 46 + 33, "第一次错在这里面", 11.5, "t-hot", weight=700)
    f.text(x0 + w / 2, 244, "一千个周期，看十次就能找到第一个错", 12.5, "f-ink2")
    names = ["线", "接收", "控制", "乘法", "发送", "线"]
    marks = [None, True, None, False, None, None]
    bx = 446
    for i, n in enumerate(names):
        b = f.box(bx + i * 65, 84, 52, 40, n, role="io" if i in (0, 5) else "comb", size=12.5)
        if i:
            f.wire((b.x - 13, 104), "h", b.x, role="data")
    for i, ok in ((1, True), (3, False)):
        x = bx + i * 65 + 58
        f.line(x, 74, x, 142, role="mem" if ok else "hot", width=2.2)
        f.text(x, 156, "这里还对" if ok else "这里错了", 12, "t-mem" if ok else "t-hot", weight=650)
    f.text(636, 60, "先看哪里？看中间，不是从头看起", 12.5, "f-ink2")
    f.brace(bx + 65 + 60, bx + 3 * 65 + 56, 176, "错在这一段里", up=False, role="hot", size=12.5)
    f.text(636, 244, "模块之间的接口是最好的检查点：信号少，含义清楚", 12.5, "f-ink2")
    return f
