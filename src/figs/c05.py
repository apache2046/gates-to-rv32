"""第 5 章的手绘图：触发器、同步电路、非阻塞赋值、时序预算、测试台节拍。"""
from figlib import Fig
from reg import fig


def _wave(f, pts, y_hi, y_lo, role, width=2):
    """Digital waveform from (x, level) change points; the last point only ends the line."""
    d, (x0, v0) = [], pts[0]
    y = y_hi if v0 else y_lo
    d.append(f"M{x0},{y}")
    for x, v in pts[1:]:
        ny = y_hi if v else y_lo
        d.append(f"H{x}")
        if ny != y:
            d.append(f"V{ny}")
        y = ny
    f.raw(f'<path d="{" ".join(d)}" class="f-wire s-{role}" style="stroke-width:{width}"/>')


@fig("c05_dff")
def dff():
    f = Fig(800, 252)
    r = f.reg(96, 62, 104, 104, "D 触发器", role="seq", size=14)
    f.wire((48, 96), "h", r.x, role="data")
    f.text(40, 96, "d", 15, "f-ink", mono=True, weight=700, anchor="end")
    f.wire((200, 96), "h", 244, role="data")
    f.text(252, 96, "q", 15, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((148, 214), "v", 166, role="seq")
    f.text(148, 226, "clk", 14, "t-seq", mono=True, weight=700)
    f.text(110, 82, "D", 11, "f-dim", mono=True)
    f.text(186, 82, "Q", 11, "f-dim", mono=True)
    f.text(50, 124, "想存的值", 11, "f-ink2")
    f.text(246, 124, "存着的值", 11, "f-ink2")
    f.text(206, 226, "什么时候存", 11, "f-ink2")
    # 示意时序
    rises = [372, 458, 544, 630, 716]
    for x in rises:
        f.line(x, 30, x, 204, role="seq", width=1.1, dash=True)
        f.raw(f'<path d="M{x - 5},{56} L{x},{46} L{x + 5},{56}" class="b-none s-seq" stroke-width="1.6"/>')
    clk = [(340, 0)]
    for x in rises:
        clk += [(x, 1), (x + 43, 0)]
    clk.append((770, 0))
    _wave(f, clk, 42, 68, "seq")
    dpts = [(340, 0), (392, 1), (482, 0), (506, 1), (522, 0), (572, 1), (690, 0), (770, 0)]
    _wave(f, dpts, 104, 130, "data")
    qpts = [(340, 0), (458, 1), (544, 0), (630, 1), (716, 0), (770, 0)]
    _wave(f, qpts, 166, 192, "comb")
    samples = [0, 1, 0, 1, 0]
    for x, v in zip(rises, samples):
        f.raw(f'<circle cx="{x}" cy="{104 if v else 130}" r="4.5" class="b-paper s-data" stroke-width="2"/>')
    for name, y in (("clk", 55), ("d", 117), ("q", 179)):
        f.text(328, y, name, 13.5, "f-ink", mono=True, weight=700, anchor="end")
    f.wire((514, 134), "v", 144, role="hot", width=1.3, arrow=False)
    f.text(514, 153, "夹在两个沿之间的脉冲：没被看到", 11, "t-hot", weight=650)
    f.text(555, 228, "圆圈：每个上升沿采到的 d，它在沿之后出现在 q 上", 12, "f-ink2")
    return f


@fig("c05_sync")
def sync():
    f = Fig(800, 262)
    comb = f.box(196, 84, 256, 78, "", role="comb")
    f.text(324, 110, "组合逻辑：算出下一个值", 14, "f-ink", weight=700)
    f.text(324, 136, "rst ? 0 : (en ? q + 1 : q)", 12.5, "t-comb", mono=True, weight=600)
    r = f.reg(556, 84, 104, 78, "寄存器", role="seq", size=14)
    f.wire(comb.r, "h", r.x, role="data", bus=True)
    f.text(504, 108, "下一个值", 11.5, "f-ink2")
    f.wire(r.r, "h", 748, role="data", bus=True)
    f.text(756, 123, "q", 15, "f-ink", mono=True, weight=700, anchor="start")
    f.dot(700, 123, "data")
    f.wire((700, 123), "v", 40, "h", 150, "v", 123, "h", comb.x, role="data", bus=True)
    f.text(425, 28, "当前值 q 绕回来，参与计算下一个值", 12, "t-data", weight=650)
    for name, x in (("rst", 270), ("en", 380)):
        f.wire((x, 214), "v", comb.y2, role="ctl")
        f.text(x, 226, name, 13.5, "t-ctl", mono=True, weight=700)
    f.wire((608, 214), "v", r.y2, role="seq")
    f.text(608, 226, "clk", 13.5, "t-seq", mono=True, weight=700)
    f.badge(210, 72, "1", role="comb")
    f.text(228, 72, "一拍之内：从 q 算到“下一个值”", 12, "f-ink", anchor="start", weight=600)
    f.badge(540, 250, "2", role="seq")
    f.text(558, 250, "时钟沿：下一个值存进寄存器", 12, "f-ink", anchor="start", weight=600)
    return f


@fig("c05_nba")
def nba():
    f = Fig(800, 300)
    for col, (title, role, code, after, verdict) in enumerate([
            ("<=  先全部读旧值，再一起写", "mem", ["q1 <= d;", "q2 <= q1;"], "10", "q2 拿到 q1 的旧值：两只触发器，数据一拍挪一级"),
            ("=  一句一句执行", "hot", ["q1 = d;", "q2 = q1;"], "11", "q2 拿到 q1 的新值：q1、q2 永远相等，只剩一只触发器")]):
        x = 30 + col * 400
        f.text(x + 170, 22, title, 14.5, f"t-{role}", weight=700, mono=False)
        f.rect(x, 40, 124, 56, "f-paper", 9)
        for k, line in enumerate(code):
            f.text(x + 14, 58 + k * 20, line, 13, "f-ink", anchor="start", mono=True, weight=600)
        cw = 54
        cx = x + 168
        f.text(cx - 12, 136, "沿之前", 12, "f-ink2", anchor="end")
        f.text(cx - 12, 226, "沿之后", 12, "f-ink2", anchor="end")
        for k, name in enumerate(["d", "q1", "q2"]):
            f.text(cx + k * (cw + 16) + cw / 2, 108, name, 12, "f-dim", mono=True)
        top = f.cells(cx, 120, [("1", "data"), ("0", "seq"), ("0", "seq")], cw=cw, h=32, size=15, gap=16)
        bot = f.cells(cx + cw + 16, 210, [(after[0], "seq"), (after[1], "seq" if col == 0 else "hot")], cw=cw, h=32, size=15, gap=16)
        f.line(top[0].cx, 154, bot[0].cx - 6, 207, role="data", width=1.6, arrow=True)
        if col == 0:
            f.line(top[1].cx, 154, bot[1].cx - 6, 207, role="seq", width=1.6, arrow=True)
            f.text(bot[1].cx - 6, 252, "读的是旧的 0", 11, "t-seq", weight=650)
        else:
            f.wire((bot[0].x2, 226), "h", bot[1].x, role="hot", width=1.6)
            f.text(bot[0].x2 + 8, 252, "读的是刚写进去的 1", 11, "t-hot", weight=650, anchor="middle")
            f.line(top[1].x + 6, 124, top[1].x2 - 6, 148, role="hot", width=1.4)
        f.text(x + 185, 284, verdict, 12, "f-ink", weight=600)
    f.line(400, 12, 400, 268, role="line", width=1.2, dash=True)
    return f


@fig("c05_timing")
def timing():
    f = Fig(800, 276)
    a = f.reg(50, 28, 92, 62, "寄存器 A", role="seq", size=13)
    c = f.box(232, 32, 336, 54, "组合逻辑（加法器、选择器 …）", role="comb", size=13.5)
    b = f.reg(658, 28, 92, 62, "寄存器 B", role="seq", size=13)
    f.wire(a.r, "h", c.x, role="data", bus=True)
    f.wire(c.r, "h", b.x, role="data", bus=True)
    x0, x1, y = 96, 704, 164
    segs = [("触发器输出延迟", "t_cq", 70, "seq"), ("组合逻辑延迟", "t_logic", 356, "comb"), ("建立时间", "t_su", 70, "ctl"), ("余量", "slack", 112, "mem")]
    x = x0
    for name, sym, w, role in segs:
        f.rect(x + 1, y, w - 2, 30, f"f-{role}", 5, 'stroke-width="1.4"')
        f.text(x + w / 2, y + 15, sym, 12.5, "f-ink", mono=True, weight=700)
        f.text(x + w / 2, y + 46, name, 11.5, "f-ink2")
        x += w
    for xe, lab in ((x0, "发射沿：A 把新值送出"), (x1, "捕获沿：B 把结果存下")):
        f.line(xe, 96, xe, y + 34, role="seq", width=1.6, dash=True)
        f.raw(f'<path d="M{xe - 6},{116} L{xe},{104} L{xe + 6},{116}" class="b-none s-seq" stroke-width="1.8"/>')
        f.text(xe, 134, lab, 11.5, "t-seq", weight=650, anchor="start" if xe == x0 else "end", extra=f'dx="{10 if xe == x0 else -10}"')
    f.brace(x0, x1, y + 62, "一个时钟周期 T", up=False, role="io", size=12.5)
    f.note(400, 252, "必须满足  T ≥ t_cq + t_logic + t_su        最高频率 f_max = 1 / (t_cq + t_logic + t_su)", role="gold", size=12.5)
    return f


@fig("c05_tb")
def tb():
    f = Fig(800, 236)
    rises, falls = [200, 400, 600], [300, 500, 700]
    clk = [(110, 0)]
    for r_, fl in zip(rises, falls):
        clk += [(r_, 1), (fl, 0)]
    clk.append((760, 0))
    _wave(f, clk, 54, 84, "seq")
    _wave(f, [(110, 0), (300, 1), (500, 0), (700, 1), (760, 1)], 122, 148, "ctl")
    _wave(f, [(110, 0), (400, 1), (600, 0), (760, 0)], 186, 212, "comb")
    for name, y in (("clk", 69), ("输入", 135), ("q", 199)):
        f.text(98, y, name, 13, "f-ink", weight=700, anchor="end", mono=(name != "输入"))
    for x in falls:
        f.line(x, 30, x, 118, role="ctl", width=1.2, dash=True)
    for x in rises:
        f.line(x, 30, x, 216, role="seq", width=1.2, dash=True)
        f.raw(f'<circle cx="{x + 22}" cy="199" r="5" class="b-paper s-mem" stroke-width="2"/>')
    f.text(300, 18, "下降沿：测试台改输入", 12, "t-ctl", weight=650)
    f.text(400, 232, "上升沿：电路采样输入，更新寄存器", 12, "t-seq", weight=650)
    f.text(646, 232, "沿后 1 ns：测试台检查", 12, "t-mem", weight=650)
    f.text(662, 18, "输入的变化离上升沿半个周期，谁先谁后一目了然", 11.5, "f-ink2")
    return f
