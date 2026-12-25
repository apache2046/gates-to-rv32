"""项目 3 抓虫大赛（bughunt）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("bughunt_flow")
def flow():
    f = Fig(840, 322)
    # 左边：读者手里的两样
    a = f.box(18, 40, 150, 74, "规格书", "16 条，条条能检查", role="io")
    b = f.box(18, 176, 150, 96, "", role="data", rx=10)
    f.text(93, 198, "你写的测试台", 14, "f-ink", weight=700)
    f.text(93, 220, "SystemVerilog、cocotb", 11.5, "f-ink2")
    f.text(93, 237, "或 .sby，几份都行", 11.5, "f-ink2")
    f.text(93, 256, "ex/bughunt/", 11.5, "t-data", mono=True, weight=650)
    f.wire(a.b, "v", b.y - 3, role="io", width=2)
    f.text(104, 144, "照着它写", 12, "f-ink2", anchor="start")
    # 中间：14 个版本
    f.group(262, 30, 286, 262, "14 个 ptimer，端口全都一样", role="io")
    for i, s in enumerate(("甲", "乙")):
        f.rect(284 + i * 124, 54, 118, 46, "f-mem", 8, 'stroke-width="1.5"')
        f.text(343 + i * 124, 70, f"正确的（{s}）", 13, "f-ink", weight=650)
        f.text(343 + i * 124, 88, "golden/", 11, "t-mem", mono=True)
    for i in range(12):
        x, y = 284 + (i % 4) * 62, 114 + (i // 4) * 54
        f.rect(x, y, 56, 46, "f-io", 8, 'stroke-width="1.5"')
        f.text(x + 28, y + 17, f"{i + 1:02d}", 14, "f-ink", weight=700, mono=True)
        f.text(x + 28, y + 35, "?", 12, "t-hot", weight=700)
    f.wire(b.r, "h", 259, role="data", width=2)
    f.text(214, 210, "逐个去测", 12, "t-data", weight=650)
    # 右边：计分板
    f.box(640, 40, 182, 232, "", role="gold", rx=12)
    f.text(731, 62, "裁判的计分板", 14, "f-ink", weight=700)
    f.text(656, 92, "正确的设计", 12.5, "f-ink", anchor="start", weight=650)
    f.text(656, 112, "两份都要放行", 12, "f-ink2", anchor="start")
    f.text(656, 130, "误报一份，总分归零", 12, "t-hot", anchor="start", weight=650)
    f.line(656, 148, 806, 148, role="gold", width=1)
    f.text(656, 168, "错误的版本", 12.5, "f-ink", anchor="start", weight=650)
    f.text(656, 188, "抓住一个得 1 分", 12, "f-ink2", anchor="start")
    f.text(656, 206, "只说几号，不说错在哪", 12, "f-ink2", anchor="start")
    f.pill(731, 246, "10 分过关，12 分满分", role="gold", size=12)
    f.wire((548, 161), "h", 637, role="gold", width=2)
    f.text(593, 149, "放行 / 报错", 11.5, "t-gold", weight=650)
    f.text(420, 310, "你看不到里面：文件名只有编号，端口就是你和它之间的全部联系", 12.5, "f-ink2")
    return f


@fig("bughunt_device")
def device():
    f = Fig(840, 388)
    f.group(146, 30, 548, 336, "ptimer", role="io")
    # 软件写的值与生效值
    w = f.box(176, 58, 128, 100, "", role="ctl")
    f.text(240, 74, "寄存器", 13, "f-ink", weight=700)
    for i, s in enumerate(("PRESC", "PERIOD", "CMP")):
        f.text(240, 96 + i * 19, s, 12.5, "t-ctl", mono=True, weight=650)
    e = f.reg(366, 58, 112, 100)
    f.text(422, 74, "生效值", 13, "f-ink", weight=700)
    for i, s in enumerate(("PRESC", "PERIOD", "CMP")):
        f.text(422, 96 + i * 19, s, 12.5, "t-seq", mono=True, weight=650)
    f.wire((304, 108), "h", 363, role="seq", width=2)
    f.text(335, 96, "回零时", 11, "f-ink2")
    f.text(335, 122, "换新", 11, "f-ink2")
    # 预分频、计数、比较
    p = f.box(176, 204, 128, 54, "预分频", "每 PRESC + 1 个周期", role="comb")
    c = f.reg(366, 204, 112, 54, "COUNT", "数到 PERIOD", mono=True)
    q = f.box(542, 84, 118, 48, "COUNT < CMP", role="comb", size=12.5, mono=True)
    f.wire(p.r, "h", c.x - 3, role="comb", width=2)
    f.wire((390, 158), "v", 180, "h", 240, "v", p.y - 3, role="seq")
    f.text(314, 171, "PRESC", 11, "t-seq", mono=True, weight=650)
    f.wire((454, 158), "v", c.y - 3, role="seq")
    f.text(460, 181, "PERIOD", 11, "t-seq", anchor="start", mono=True, weight=650)
    f.text(335, 219, "节拍", 11.5, "t-comb", weight=650)
    f.wire((478, 108), "h", q.x - 3, role="seq")
    f.wire((478, 222), "h", 520, "v", 122, "h", q.x - 3, role="seq")
    # 捕获与标志
    k = f.reg(366, 296, 112, 48, "CAPT", mono=True)
    f.wire(c.b, "v", k.y - 3, role="data")
    f.text(430, 278, "上升沿时记下", 11, "f-ink2", anchor="start")
    g = f.box(542, 216, 118, 128, "", role="mem")
    f.text(601, 234, "FLAG", 13, "f-ink", mono=True, weight=700)
    for i, (s, t) in enumerate((("WRAP", "回零过"), ("GOT", "捕获到了"), ("LOST", "丢了一次"))):
        f.text(553, 260 + i * 27, s, 12, "t-mem", anchor="start", mono=True, weight=700)
        f.text(652, 260 + i * 27, t, 11, "f-ink2", anchor="end")
    f.wire((478, 244), "h", 539, role="mem")
    f.text(509, 254, "回零", 11, "t-mem", weight=650)
    f.wire((478, 326), "h", 539, role="mem")
    # 端口
    def port(y, name, inward, x0, x1, role="io", bus=False):
        (a, b) = (x0, x1) if inward else (x1, x0)
        f.wire((a, y), "h", b, role=role, bus=bus, width=3 if bus else 1.8)
    for y, name, bus in ((62, "we", False), (84, "addr[2:0]", True), (106, "wdata[15:0]", True)):
        port(y, name, True, 108, 172, "ctl", bus)
        f.text(102, y, name, 12.5, "f-ink", anchor="end", mono=True, weight=650)
    f.wire((176, 146), "h", 110, role="ctl", width=3)
    f.text(102, 146, "rdata[15:0]", 12.5, "f-ink", anchor="end", mono=True, weight=650)
    f.wire((108, 320), "h", k.x - 3, role="data", width=1.8)
    f.text(102, 320, "cap", 12.5, "f-ink", anchor="end", mono=True, weight=650)
    f.text(240, 309, "找上升沿", 11.5, "t-data", weight=650)
    f.text(102, 214, "clk", 12.5, "f-ink", anchor="end", mono=True, weight=650)
    f.text(102, 240, "rst", 12.5, "f-ink", anchor="end", mono=True, weight=650)
    f.wire((108, 214), "h", 146, role="seq", width=1.8)
    f.wire((108, 240), "h", 146, role="seq", width=1.8)
    f.wire(q.r, "h", 740, role="comb", width=1.8)
    f.text(748, 108, "pwm", 12.5, "f-ink", anchor="start", mono=True, weight=650)
    f.wire(g.r, "h", 740, role="mem", width=1.8)
    f.text(748, 280, "irq", 12.5, "f-ink", anchor="start", mono=True, weight=650)
    f.text(717, 268, "& IE", 11, "t-ctl", mono=True, weight=650)
    f.text(748, 126, "PWM 输出", 11, "f-ink2", anchor="start")
    f.text(748, 298, "中断", 11, "f-ink2", anchor="start")
    f.text(102, 338, "捕获输入", 11, "f-ink2", anchor="end")
    f.text(102, 164, "组合读出", 11, "f-ink2", anchor="end")
    return f


@fig("bughunt_regs")
def regs():
    f = Fig(840, 396)
    x0, bw, y0, dy = 118, 43.0, 50, 46
    rows = [(0, "CTRL", [(15, 7, "", "io"), (6, 4, "IE", "ctl"), (3, 2, "", "io"), (1, 1, "ONE", "ctl"), (0, 0, "EN", "ctl")]),
            (1, "PRESC", [(15, 8, "", "io"), (7, 0, "预分频", "ctl")]),
            (2, "PERIOD", [(15, 0, "周期", "ctl")]),
            (3, "CMP", [(15, 0, "比较值", "ctl")]),
            (4, "COUNT", [(15, 0, "现在数到几", "seq")]),
            (5, "CAPT", [(15, 0, "捕获到的 COUNT", "seq")]),
            (6, "FLAG", [(15, 3, "", "io"), (2, 2, "LOST", "mem"), (1, 1, "GOT", "mem"), (0, 0, "WRAP", "mem")])]
    for x, s in ((20, "地址"), (52, "名字")):
        f.text(x, 18, s, 11.5, "f-ink2", anchor="start", weight=600)
    for i, (a, name, fields) in enumerate(rows):
        y = y0 + i * dy
        cy = y + 15
        f.text(32, cy, str(a), 13.5, "f-ink", mono=True, weight=700)
        f.text(52, cy, name, 13, "f-ink", anchor="start", mono=True, weight=700)
        for hi, lo, label, role in fields:
            fx, fw = x0 + (15 - hi) * bw, (hi - lo + 1) * bw
            f.rect(fx, y, fw, 30, f"f-{role}", 4, 'stroke-width="1.3"' + (' stroke-dasharray="4 3" opacity=".6"' if not label else ""))
            if label:
                f.text(fx + fw / 2, cy, label, 12, "f-ink", mono=label.isascii(), weight=650)
            f.text(fx + 3, y - 8, str(hi), 10, "f-dim", anchor="start", mono=True, over=True)
            if hi != lo:
                f.text(fx + fw - 3, y - 8, str(lo), 10, "f-dim", anchor="end", mono=True, over=True)
    f.text(420, 382, "虚线格子没有定义：读出 0，写了没有效果。7 号地址整个没有定义", 12, "f-ink2")
    return f


@fig("bughunt_sweep")
def sweep():
    f = Fig(840, 304)
    x0, cw, y0, rh = 188, 64, 62, 32
    count = ["0", "1", "2", "3", "0", "1", "2", "3", "0"]
    f.text(x0 - 14, y0 - 22, "COUNT", 12.5, "f-ink", anchor="end", mono=True, weight=700)
    f.cells(x0, y0 - 36, [(v, "seq" if v != "0" else "gold") for v in count], cw=cw, h=26)
    # 两条回零的沿
    for k in (4, 8):
        f.line(x0 + k * cw, y0 - 44, x0 + k * cw, y0 + 6 * rh + 8, role="gold", width=2.4)
        f.text(x0 + k * cw, y0 - 53, "回零的沿", 11.5, "t-gold", weight=650)
    for r in range(6):
        y = y0 + 8 + r * rh
        edge = r + 1
        hit = edge == 4
        f.text(x0 - 14, y + 11, f"第 {r + 1} 次：启动后等 {r} 个周期", 12, "f-ink" if hit else "f-ink2", anchor="end", weight=700 if hit else None)
        f.line(x0, y + 24, x0 + 9 * cw, y + 24, role="line", width=1)
        x = x0 + edge * cw
        f.wire((x, y + 1), "v", y + 22, role="hot" if hit else "ctl", width=2.4)
        f.pill(x - 34, y + 10, "动作", role="hot" if hit else "ctl", size=11, solid=hit)
    f.text(x0 + 4 * cw + 14, y0 + 8 + 3 * rh + 11, "这一次正好撞上", 12.5, "t-hot", anchor="start", weight=700)
    f.text(420, 290, "PERIOD 只有 3，一圈才 4 个周期：等 0、1、2、3 个周期各试一次，回零的沿一定会被撞上一次", 12.5, "f-ink2")
    return f


@fig("bughunt_order")
def order():
    f = Fig(840, 236)
    f.text(210, 20, "同一个时钟沿上发生了什么", 13.5, "f-ink", weight=700)
    f.text(630, 20, "参考模型里：谁先谁后，就是谁写在前面", 13.5, "f-ink", weight=700)
    ev = [("软件清标志", "写 FLAG", "ctl"), ("硬件置标志", "回零、捕获、丢失", "mem"), ("计数、单次结束", "COUNT、EN", "seq"), ("软件写寄存器", "CTRL、PRESC……", "ctl"), ("更新生效值", "EN = 0 或回零时", "gold")]
    for i, (a, b, role) in enumerate(ev):
        y = 40 + i * 38
        x = 36 + (i % 2) * 14
        f.box(x, y, 330, 30, "", role=role, rx=7)
        f.text(x + 14, y + 15, a, 13, "f-ink", anchor="start", weight=650)
        f.text(x + 316, y + 15, b, 11.5, "f-ink2", anchor="end")
        f.wire((x + 332, y + 15), "h", 458, role=role, width=1.6)
        f.badge(474, y + 15, str(i + 1), role=role, r=11)
    for i, (s, role) in enumerate((("先清，后置：又置又清的结果是 1（S15）", "mem"), ("", "mem"), ("先结束，后写：软件说了算（S8）", "ctl"), ("", "ctl"), ("最后一步：同一个沿写进来的值也算（S10）", "gold"))):
        if s:
            f.text(498, 55 + i * 38 + (19 if i < 4 else 0), s, 13, "f-ink", anchor="start", weight=600)
    for y in (55, 131):
        f.wire((489, y), "v", y + 38, role="io", arrow=False, width=1.6)
    return f
