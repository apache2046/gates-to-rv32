"""clocked 一章的手绘图：触发器、怎样读一个沿、寄存器和组合逻辑的环、<= 与 =、测试台的节拍、使能、级联、PWM、移位、按键。"""
from figlib import Fig
from reg import fig


def _line(f, pts, y_hi, y_lo, role, width=2.0):
    """电平波形：pts 是 (x, 电平) 的变化点，最后一个点只用来收尾。"""
    x0, v0 = pts[0]
    y = y_hi if v0 else y_lo
    d = [f"M{x0:g},{y:g}"]
    for x, v in pts[1:]:
        ny = y_hi if v else y_lo
        d.append(f"H{x:g}")
        if ny != y:
            d.append(f"V{ny:g}")
        y = ny
    f.raw(f'<path d="{" ".join(d)}" class="f-wire s-{role}" style="stroke-width:{width:g}"/>')


def _up(f, x, y, role="seq"):
    """时钟波形上升沿上的小箭头，y 是箭头尖的位置。"""
    f.raw(f'<path d="M{x - 5:g},{y + 9:g} L{x:g},{y:g} L{x + 5:g},{y + 9:g}" class="b-none s-{role}" stroke-width="1.7"/>')


@fig("clocked_dff")
def dff():
    f = Fig(840, 262)
    r = f.reg(98, 58, 108, 108, "D 触发器", role="seq", size=14)
    f.wire((46, 92), "h", r.x, role="data")
    f.text(38, 92, "d", 15, "f-ink", mono=True, weight=700, anchor="end")
    f.text(64, 112, "想存的值", 11.5, "f-ink2")
    f.wire((206, 92), "h", 258, role="comb")
    f.text(266, 92, "q", 15, "f-ink", mono=True, weight=700, anchor="start")
    f.text(240, 112, "存着的值", 11.5, "f-ink2")
    f.wire((152, 216), "v", 166, role="seq")
    f.text(152, 230, "clk", 14, "t-seq", mono=True, weight=700)
    f.text(206, 230, "什么时候存", 11.5, "f-ink2")
    rises = [396, 484, 572, 660, 748]
    for x in rises:
        f.line(x, 34, x, 212, role="seq", width=1.1, dash=True)
        _up(f, x, 42)
    clk = [(352, 0)]
    for x in rises:
        clk += [(x, 1), (x + 44, 0)]
    clk.append((812, 0))
    _line(f, clk, 42, 68, "seq")
    _line(f, [(352, 0), (418, 1), (508, 0), (534, 1), (548, 0), (598, 1), (722, 0), (812, 0)], 104, 130, "data")
    _line(f, [(352, 0), (484, 1), (572, 0), (660, 1), (748, 0), (812, 0)], 172, 198, "comb")
    for x, v in zip(rises, (0, 1, 0, 1, 0)):
        f.raw(f'<circle cx="{x}" cy="{104 if v else 130}" r="4.6" class="b-paper s-data" stroke-width="2.2"/>')
    for name, y in (("clk", 55), ("d", 117), ("q", 185)):
        f.text(338, y, name, 13.5, "f-ink", mono=True, weight=700, anchor="end")
    f.wire((541, 134), "v", 145, role="hot", width=1.3, arrow=False)
    f.text(528, 154, "夹在中间的脉冲", 11.5, "t-hot", weight=650)
    f.text(582, 238, "圆圈是每个上升沿看到的 d；沿过之后，它就是 q，一直到下一个沿", 12.5, "f-ink2")
    return f


@fig("clocked_read")
def read_edge():
    """把一个上升沿放大：沿之前 q_next 已经等着，沿到了 q 换成它，然后组合逻辑重新算。"""
    f = Fig(840, 318)
    x0, xe, x1 = 118, 440, 812
    f.rect(x0, 40, xe - x0, 176, "f-paper", 4, 'stroke="none"')
    f.line(xe, 34, xe, 224, role="seq", width=1.8, dash=True)
    _line(f, [(x0, 0), (xe, 1), (x1, 1)], 48, 78, "seq", 2.2)
    _up(f, xe, 48)
    f.text(x0 - 14, 63, "clk", 14, "f-ink", mono=True, weight=700, anchor="end")
    f.text(x0 - 14, 119, "q", 14, "f-ink", mono=True, weight=700, anchor="end")
    f.text(x0 - 14, 179, "q_next", 14, "f-ink", mono=True, weight=700, anchor="end")
    f.wave(x0, 104, "=", cell=xe + 14 - x0, h=30, role="comb", labels=["3"])
    f.wave(xe + 14, 104, "=", cell=x1 - xe - 14, h=30, role="comb", labels=["4"])
    f.wave(x0, 164, "=", cell=xe + 66 - x0, h=30, role="data", labels=["4"])
    f.wave(xe + 66, 164, "=", cell=x1 - xe - 66, h=30, role="data", labels=["5"])
    f.wire((330, 168), "v", 150, "h", 470, "v", 137, role="seq", width=1.8)
    f.text(279, 22, "沿之前", 13.5, "f-ink2", weight=650)
    f.text(626, 22, "沿之后", 13.5, "f-ink2", weight=650)
    for x, y, n, role in ((160, 179, "1", "data"), (xe + 40, 119, "2", "comb"), (xe + 92, 179, "3", "data")):
        f.badge(x, y, n, role=role, r=10)
    for i, (n, role, s) in enumerate((("1", "data", "沿到来之前，q_next = q + 1 早就算好，等在寄存器门口"),
                                      ("2", "comb", "沿一到，寄存器把门口的 4 收进来，q 从 3 变成 4"),
                                      ("3", "data", "q 变了，组合逻辑马上重新算出 5。它不会再进寄存器，要等下一个沿"))):
        y = 246 + i * 26
        f.badge(132, y, n, role=role, r=9.5)
        f.text(152, y, s, 13, "f-ink", anchor="start")
    return f


@fig("clocked_sync")
def sync():
    f = Fig(840, 276)
    comb = f.box(204, 88, 270, 82, "", role="comb")
    f.text(339, 114, "组合逻辑：算出下一个值", 14, "f-ink", weight=700)
    f.text(339, 142, "rst ? 0 : en ? q + 1 : q", 13, "t-comb", mono=True, weight=600)
    r = f.reg(588, 88, 112, 82, "寄存器", role="seq", size=14)
    f.wire(comb.r, "h", r.x, role="data", bus=True)
    f.text(531, 114, "下一个值", 12, "t-data", weight=650)
    f.wire(r.r, "h", 790, role="data", bus=True)
    f.text(798, 129, "q", 15, "f-ink", mono=True, weight=700, anchor="start")
    f.dot(742, 129, "data", r=4)
    f.wire((742, 129), "v", 42, "h", 152, "v", 129, "h", comb.x, role="data", bus=True)
    f.text(446, 28, "当前值 q 绕回来，参与计算下一个值", 12.5, "t-data", weight=650)
    for name, x in (("rst", 286), ("en", 392)):
        f.wire((x, 220), "v", comb.y2, role="ctl")
        f.text(x, 233, name, 13.5, "t-ctl", mono=True, weight=700)
    f.wire((644, 220), "v", r.y2, role="seq")
    f.text(644, 233, "clk", 13.5, "t-seq", mono=True, weight=700)
    f.badge(216, 74, "1", role="comb", r=10)
    f.text(234, 74, "沿与沿之间：一直在算", 12.5, "f-ink", anchor="start", weight=600)
    f.badge(600, 74, "2", role="seq", r=10)
    f.text(618, 74, "沿到了：收下一次", 12.5, "f-ink", anchor="start", weight=600)
    f.text(420, 262, "环上有一只寄存器当闸门：绕一圈必须等一个时钟沿，所以一个周期恰好走一步", 12.5, "f-ink2")
    return f


@fig("clocked_nba")
def nba():
    """同一个上升沿，d=1、q1=0、q2=0。左：先全部读，记在本子上，再一起写。右：读一个写一个。"""
    f = Fig(840, 366)
    for col, (title, role) in enumerate((("<=　先全部读，再一起写", "mem"), ("=　读一个，写一个", "hot"))):
        x = 24 + col * 412
        f.group(x, 26, 380, 324, title, role=role, size=13.5)
        op = "<=" if col == 0 else "="
        f.rect(x + 16, 48, 128, 58, "f-paper", 8)
        f.text(x + 32, 66, f"q1 {op} d;", 13.5, "f-ink", anchor="start", mono=True, weight=600)
        f.text(x + 32, 88, f"q2 {op} q1;", 13.5, "f-ink", anchor="start", mono=True, weight=600)
        cx, cw, gap = x + 178, 50, 14
        for k, name in enumerate(("d", "q1", "q2")):
            f.text(cx + k * (cw + gap) + cw / 2, 58, name, 13, "f-ink2", mono=True, weight=650)
        f.cells(cx, 72, [("1", "data"), ("0", "seq"), ("0", "seq")], cw=cw, h=32, size=15, gap=gap)
        f.text(cx - 8, 122, "沿之前", 12, "f-ink2", anchor="end")
        c1, c2 = cx + (cw + gap) + cw / 2, cx + 2 * (cw + gap) + cw / 2
        if col == 0:
            f.rect(x + 16, 142, 348, 78, "f-gold", 8, 'stroke-width="1.2"')
            f.text(x + 30, 162, "第一步：右边都按沿之前的值算，记在本子上", 12.5, "f-ink", anchor="start", weight=600)
            f.text(x + 46, 190, "q1 将变成 1", 13, "t-data", anchor="start", weight=650)
            f.text(x + 160, 190, "q2 将变成 0", 13, "t-seq", anchor="start", weight=650)
            f.text(x + 46, 208, "（读的是 d）", 11.5, "f-ink2", anchor="start")
            f.text(x + 160, 208, "（读的是旧的 q1）", 11.5, "f-ink2", anchor="start")
            f.text(x + 30, 244, "第二步：两个一起写进去", 12.5, "f-ink", anchor="start", weight=600)
            f.cells(cx + cw + gap, 264, [("1", "data"), ("0", "seq")], cw=cw, h=32, size=15, gap=gap)
            f.text(x + 190, 330, "两只触发器，数据一个周期走一级", 13, "t-mem", weight=700)
        else:
            f.text(x + 30, 146, "第一句：q1 立刻变成 1", 12.5, "f-ink", anchor="start", weight=600)
            f.cells(cx + cw + gap, 160, [("1", "data"), ("0", "seq")], cw=cw, h=32, size=15, gap=gap)
            f.text(x + 30, 216, "第二句：读到的已经是新的 q1", 12.5, "f-ink", anchor="start", weight=600)
            f.wire((c1, 194), "v", 236, "h", c2, "v", 262, role="hot", width=1.8)
            f.cells(cx + cw + gap, 264, [("1", "data"), ("1", "hot")], cw=cw, h=32, size=15, gap=gap)
            f.text(x + 190, 330, "q1、q2 永远一样，等于只有一只触发器", 13, "t-hot", weight=700)
        f.text(cx + cw - 6, 280, "沿之后", 12, "f-ink2", anchor="end")
    return f


@fig("clocked_tb")
def tb():
    f = Fig(840, 270)
    rises, falls = [230, 430, 630], [330, 530, 730]
    clk = [(130, 0)]
    for a, b in zip(rises, falls):
        clk += [(a, 1), (b, 0)]
    clk.append((800, 0))
    for x in falls:
        f.line(x, 44, x, 152, role="ctl", width=1.2, dash=True)
    for x in rises:
        f.line(x, 44, x, 224, role="seq", width=1.2, dash=True)
    _line(f, clk, 62, 92, "seq")
    for x in rises:
        _up(f, x, 62)
    _line(f, [(130, 0), (330, 1), (530, 0), (800, 0)], 128, 152, "ctl")
    f.wave(130, 192, "=", cell=106, h=26, role="comb", labels=["3"])
    f.wave(236, 192, "=", cell=200, h=26, role="comb", labels=["3"])
    f.wave(436, 192, "=", cell=200, h=26, role="comb", labels=["4"])
    f.wave(636, 192, "=", cell=164, h=26, role="comb", labels=["4"])
    for name, y in (("clk", 77), ("en", 140), ("q", 205)):
        f.text(116, y, name, 13.5, "f-ink", mono=True, weight=700, anchor="end")
    for x in rises:
        f.raw(f'<circle cx="{x + 26}" cy="205" r="6" class="b-paper s-mem" stroke-width="2.4"/>')
    f.text(330, 28, "下降沿：测试台改输入", 12.5, "t-ctl", weight=650)
    f.text(620, 28, "上升沿：电路看输入，更新寄存器", 12.5, "t-seq", weight=650)
    f.text(456, 246, "绿圈：上升沿之后 1 ns，测试台核对输出", 12.5, "t-mem", weight=650)
    return f


@fig("clocked_enable")
def enable():
    f = Fig(840, 262)
    for k, (x, title, role) in enumerate(((20, "tick 当使能：全设计一个时钟", "mem"), (434, "把 tick 做成 slow_clk 当时钟：两个时钟", "hot"))):
        f.group(x, 32, 386, 180, title, role=role, size=13)
        div = f.reg(x + 30, 80, 118, 62, "数周期", "0 … DIV − 1", role="seq", size=13)
        cnt = f.reg(x + 276, 80, 92, 62, "count", role="seq", mono=True, size=13.5)
        f.pill(x + 14, 188, "clk", role="seq", mono=True, anchor="start", size=12)
        f.wire((x + 54, 188), "h", div.cx, "v", div.y2 + 2, role="seq", width=1.5)
        mid = (div.x2 + cnt.x) / 2
        if k == 0:
            f.wire(div.r, "h", cnt.x, role="data")
            f.text(mid, div.cy - 13, "tick", 12.5, "t-data", mono=True, weight=700)
            f.text(mid, div.cy + 14, "接使能", 12, "t-data", weight=650)
            f.wire((div.cx, 188), "h", cnt.cx, "v", cnt.y2 + 2, role="seq", width=1.5)
            f.dot(div.cx, 188, "seq")
        else:
            f.wire(div.r, "h", mid, "v", 188, "h", cnt.cx, "v", cnt.y2 + 2, role="hot", width=1.8)
            f.text(mid, div.cy - 13, "slow_clk", 12.5, "t-hot", mono=True, weight=700)
            f.text((mid + cnt.cx) / 2, 202, "接时钟端", 12, "t-hot", weight=650)
    f.text(213, 238, "两只寄存器在同一个沿更新，谁读谁都没有歧义", 12.5, "f-ink2")
    f.text(627, 238, "count 更新的时刻由另一只触发器决定，别的寄存器读它就要小心", 12, "f-ink2")
    return f


@fig("clocked_cascade")
def cascade():
    f = Fig(840, 224)
    names = [("分频", "0 … DIV − 1", "tick"), ("毫秒 ms", "0 … 999", "c_ms"), ("秒 sec", "0 … 59", "c_sec"), ("分 min", "0 … 59", "")]
    w, gap, x0, y = 130, 72, 60, 66
    prev = None
    for i, (n, rng, c) in enumerate(names):
        b = f.reg(x0 + i * (w + gap), y, w, 70, n, rng, role="seq", size=14)
        if i == 0:
            f.wire((14, b.cy), "h", b.x, role="ctl")
            f.text(30, b.cy - 13, "run", 12.5, "t-ctl", mono=True, weight=700)
        else:
            f.wire(prev.r, "h", b.x, role="data")
            f.text((prev.x2 + b.x) / 2, b.cy - 13, names[i - 1][2], 12.5, "t-data", mono=True, weight=700)
        f.text(b.x + 7, b.cy + 22, "en", 10.5, "f-dim", mono=True, anchor="start")
        if c:
            f.text(b.x2 - 7, b.cy + 22, "carry", 10.5, "f-dim", mono=True, anchor="end")
        f.wire((b.cx, 178), "v", b.y2 + 2, role="seq", width=1.5)
        prev = b
    f.wire((40, 178), "h", x0 + 3 * (w + gap) + w / 2, role="seq", width=1.5, arrow=False)
    f.text(30, 178, "clk", 12.5, "t-seq", mono=True, weight=700, anchor="end")
    for i in range(3):
        f.dot(x0 + i * (w + gap) + w / 2, 178, "seq")
    f.text(420, 28, "carry = en && (q == N − 1)：我在数，而且正好数到头了，高一级这个周期该动一下", 13, "f-ink", weight=600)
    f.text(420, 206, "四个计数器用同一个 clk。该动的在同一个沿一起动，不是一个推一个", 12.5, "f-ink2")
    return f


@fig("clocked_pwm")
def pwm():
    f = Fig(840, 268)
    x0, w, base, top = 96, 208, 154, 42
    f.line(x0, base, x0 + 3 * w + 20, base, role="io", width=1.2)
    duty = 5
    step, dh = w / 16, (base - top) / 16
    yd = base - duty * dh
    for k in range(3):
        d = [f"M{x0 + k * w:g},{base:g}"]
        for i in range(16):
            d.append(f"V{base - i * dh:g} H{x0 + k * w + (i + 1) * step:g}")
        d.append(f"V{base:g}")
        f.raw(f'<path d="{" ".join(d)}" class="f-wire s-seq" style="stroke-width:1.8"/>')
        f.rect(x0 + k * w, base - duty * dh, duty * step, duty * dh, "f-gold", 2, 'opacity=".55" stroke="none"')
    f.line(x0 - 8, yd, x0 + 3 * w + 20, yd, role="hot", width=1.6, dash=True)
    f.text(x0 + 3 * w + 27, yd, "duty = 5", 12, "t-hot", anchor="start", weight=700, mono=True)
    f.text(x0 - 14, base - 60, "cnt", 13.5, "f-ink", anchor="end", mono=True, weight=700)
    f.text(x0 - 14, top + 6, "15", 11, "f-dim", anchor="end", mono=True)
    f.text(x0 - 14, base - 4, "0", 11, "f-dim", anchor="end", mono=True)
    pts = [(x0 - 10, 0)]
    for k in range(3):
        pts += [(x0 + k * w, 1), (x0 + k * w + duty * step, 0)]
    pts.append((x0 + 3 * w + 20, 0))
    _line(f, pts, 188, 214, "comb", 2.2)
    f.text(x0 - 14, 201, "out", 13.5, "f-ink", anchor="end", mono=True, weight=700)
    f.brace(x0, x0 + w, 226, "一圈 16 个周期，其中 5 个是高电平：占空比 5 / 16", up=False, role="io", size=12)
    f.text(x0 + 1.5 * w, 22, "计数器一圈一圈地数，比 duty 小的时候输出 1", 13, "f-ink", weight=650)
    return f


@fig("clocked_shift")
def shift():
    """移位寄存器的四种用法：延迟线、串转并、并转串、首尾相接。"""
    f = Fig(840, 330)
    cw, gap = 44, 14

    def chain(x, y, labels, role="seq"):
        out = []
        for i, t in enumerate(labels):
            b = f.reg(x + i * (cw + gap), y, cw, 40, t, role=role, size=12.5, mono=True)
            if out:
                f.wire(out[-1].r, "h", b.x, role="data", width=1.6)
            out.append(b)
        return out

    def title(x, y, a, b):
        f.text(x, y, a, 13.5, "f-ink", anchor="start", weight=700)
        f.text(x, y + 19, b, 12, "f-ink2", anchor="start")

    title(24, 20, "延迟线", "N 级就晚 N 个周期")
    c = chain(76, 62, ["1", "2", "3", "4"])
    f.wire((36, 82), "h", c[0].x, role="data", width=1.6)
    f.wire(c[-1].r, "h", 372, role="data", width=1.6)
    f.text(30, 82, "d", 12.5, "f-ink", mono=True, weight=700, anchor="end")
    f.text(376, 82, "晚 4 个", 11.5, "f-ink2", anchor="start")

    title(452, 20, "首尾相接：环形计数器", "复位成 0001，一个 1 转圈")
    c = chain(496, 62, ["0", "0", "0", "1"])
    f.wire(c[-1].r, "h", c[-1].x2 + 22, "v", 126, "h", 470, "v", 82, "h", c[0].x, role="data", width=1.6)
    f.text(600, 142, "接回来时取反，就是 Johnson 计数器", 11.5, "f-ink2")

    title(24, 186, "串行 → 并行", "一位一位收进来，收满 4 位一起看")
    c = chain(76, 232, ["b0", "b1", "b2", "b3"])
    f.wire((36, 252), "h", c[0].x, role="data", width=1.6)
    f.text(30, 252, "si", 12.5, "f-ink", mono=True, weight=700, anchor="end")
    for b in c:
        f.wire((b.cx, 272), "v", 296, role="comb", width=1.6)
    f.text((c[0].cx + c[-1].cx) / 2, 310, "q[3:0]", 12.5, "t-comb", mono=True, weight=700)

    title(452, 186, "并行 → 串行", "一次装进 4 位，再一位一位送出去")
    c = chain(496, 252, ["b0", "b1", "b2", "b3"])
    for b in c:
        f.wire((b.cx, 230), "v", 252, role="comb", width=1.6)
    f.text(c[-1].x2 + 12, 230, "d[3:0]，load", 12, "t-comb", mono=False, weight=700, anchor="start")
    f.wire(c[-1].r, "h", 770, role="data", width=1.6)
    f.text(776, 272, "so", 12.5, "f-ink", mono=True, weight=700, anchor="start")
    f.text(600, 316, "b3 先出去", 11.5, "f-ink2")
    return f


@fig("clocked_button")
def button():
    f = Fig(840, 262)
    xs = [34, 236, 438, 640]
    w = 166
    heads = [("按键", "弹几下才稳定", "io"), ("① 同步", "两只触发器", "seq"), ("② 消抖", "连续 16 个周期不变才认", "seq"), ("③ 取上升沿", "这个周期 1，上个周期 0", "comb")]
    outs = ["btn_raw", "s2", "btn", "press"]
    for i, (x, (a, b, role)) in enumerate(zip(xs, heads)):
        bx = f.box(x, 26, w, 62, a, b, role=role, size=14)
        if i < 3:
            f.wire(bx.r, "h", xs[i + 1], role="data")
        y1, y0 = 142, 172
        f.text(x + 2, 122, outs[i], 13, "f-ink", mono=True, weight=700, anchor="start")
        f.line(x, 186, x + w, 186, role="io", width=0.8)
        if i == 0:
            pts = [(x, 0), (x + 34, 1), (x + 39, 0), (x + 47, 1), (x + 51, 0), (x + 62, 1), (x + 65, 0), (x + 71, 1), (x + w, 1)]
        elif i == 1:
            pts = [(x, 0), (x + 40, 1), (x + 48, 0), (x + 56, 1), (x + 64, 0), (x + 76, 1), (x + w, 1)]
        elif i == 2:
            pts = [(x, 0), (x + 128, 1), (x + w, 1)]
        else:
            pts = [(x, 0), (x + 128, 1), (x + 136, 0), (x + w, 0)]
        _line(f, pts, y1, y0, ["io", "data", "comb", "hot"][i], 1.9)
    for x, s in zip(xs, ("和时钟无关，还会抖", "跟着时钟变了，仍然在抖", "干净的电平：按着是 1", "按一次，恰好一个周期")):
        f.text(x + w / 2, 206, s, 12, "f-ink2")
    f.text(420, 244, "每一步只解决一个问题，次序不能换", 13, "f-ink", weight=650)
    return f
