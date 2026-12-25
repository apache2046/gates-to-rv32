"""“总线与互连”那一章（bus）的手绘图。"""
from figlib import Fig, tw
from reg import fig


@fig("bus_map")
def bus_map():
    f = Fig(840, 372)
    m = f.box(20, 120, 112, 132, "主设备", "处理器", role="gold", size=15)
    dec = f.box(214, 26, 136, 78, "译码", "比较地址的高 20 位", role="ctl", size=15)
    rows = [(150, "RAM", "0x0000_0000 起 4 KiB", "mem", "sel_ram"), (222, "LED", "0x1000_0000", "io", "sel_led"), (294, "计数器", "0x2000_0000", "seq", "sel_cnt")]
    mx = f.mux(700, 150, h=202, w=34, n=3, labels=["", "", ""])
    f.wire((m.x2, 140), "h", 170, "v", 65, "h", dec.x, role="data", bus=True)
    f.text(160, 82, "addr", 12.5, "t-data", mono=True, weight=700, anchor="end")
    f.dot(170, 140, "data")
    f.wire((170, 140), "v", 312, "h", 470, role="data", bus=True)
    for k, (y, name, addr, role, sel) in enumerate(rows):
        b = f.box(470, y, 150, 56, name, addr, role=role, size=14)
        yy = b.cy + 6 if k < 2 else b.y + 18
        if k < 2:
            f.dot(170, yy, "data")
            f.wire((170, yy), "h", b.x, role="data", bus=True)
        sx = 330 - 34 * k
        f.wire((sx, dec.y2), "v", b.y + 12 if k < 2 else b.y + 40, "h", b.x, role="ctl")
        f.text(460, (b.y + 12 if k < 2 else b.y + 40) - 9, sel, 11.5, "t-ctl", mono=True, weight=700, anchor="end")
        f.wire((b.x2, b.cy), "h", mx["i"][k][0], role="data", bus=True)
    f.wire((dec.x2, 60), "h", 717, "v", mx["box"].y + 3, role="ctl")
    f.text(560, 46, "同一组 sel 决定交回谁的数据", 12, "t-ctl", weight=650)
    f.wire(mx["o"], "h", 790, "v", 362, "h", 76, "v", m.y2, role="data", bus=True)
    f.text(300, 350, "rdata", 12.5, "t-data", mono=True, weight=700)
    f.text(14, 22, "wdata、wstrb 也这样接到每个从设备", 11.5, "f-ink2", anchor="start")
    return f


@fig("bus_mask")
def bus_mask():
    f = Fig(840, 250)
    x0, bw = 116, 22.0

    def row(y, base, keep, name):
        bits = format(base, "032b")
        for i, b in enumerate(bits):
            on = i < keep
            f.rect(x0 + i * bw, y, bw, 26, "f-ctl" if on else "f-paper", 2, 'stroke-width="1"')
            f.text(x0 + i * bw + bw / 2, y + 13, b if on else "–", 12, "f-ink" if on else "f-dim", mono=True, weight=600 if on else None)
        f.text(x0 - 10, y + 13, name, 12.5, "f-ink", anchor="end", weight=650)
    f.text(420, 18, "掩码里的 1 表示“这一位要比较”，0 表示“随便是什么”", 13, "f-ink", weight=650)
    row(44, 0x1000_0000, 20, "4 KiB 一段")
    f.brace(x0, x0 + 20 * bw, 74, "高 20 位必须等于 0x10000：掩码 0xffff_f000", up=False, role="ctl")
    f.brace(x0 + 20 * bw + 3, x0 + 32 * bw, 74, "低 12 位选段内的哪个字节", up=False, role="io")
    row(134, 0x8000_0000, 16, "64 KiB 一段")
    f.brace(x0, x0 + 16 * bw, 164, "高 16 位必须等于 0x8000：掩码 0xffff_0000", up=False, role="ctl")
    f.brace(x0 + 16 * bw + 3, x0 + 32 * bw, 164, "低 16 位选段内的哪个字节", up=False, role="io")
    f.text(420, 224, "一段的大小必须是 2 的幂，起始地址必须是大小的整数倍，这样只比较几根高位线就够了", 12.5, "f-ink2")
    return f


@fig("bus_topo")
def bus_topo():
    f = Fig(840, 330)
    f.line(420, 12, 420, 318, role="line", width=1.2, dash=True)
    f.text(210, 20, "一条总线：同一时刻只有一次访问", 14, "f-ink", weight=700)
    f.text(630, 20, "crossbar：去不同从设备的可以同时走", 14, "f-ink", weight=700)
    # 左：总线
    for i, x in enumerate((70, 250)):
        f.box(x, 44, 100, 38, f"主设备 {i}", role=("gold", "comb")[i], size=13)
        f.wire((x + 50, 82), "v", 118, role=("gold", "comb")[i], both=True)
        f.box(x, 160, 100, 38, f"从设备 {i}", role="mem", size=13)
        f.wire((x + 50, 126), "v", 160, role="mem", both=True)
    f.rect(44, 118, 332, 8, "b-ctl", 4)
    f.text(210, 142, "仲裁器决定现在归谁", 11.5, "f-ink2")
    # 右：crossbar
    for i, y in enumerate((56, 100)):
        f.box(462, y - 19, 92, 36, f"主设备 {i}", role=("gold", "comb")[i], size=13)
        f.wire((554, y), "h", 790, role=("gold", "comb")[i], arrow=False)
    for i, x in enumerate((640, 750)):
        f.box(x - 48, 162, 96, 36, f"从设备 {i}", role="mem", size=13)
        f.wire((x, 40), "v", 160, role="mem")
    f.dot(640, 56, "gold", r=7)
    f.dot(750, 100, "comb", r=7)
    for x, y in ((750, 56), (640, 100)):
        f.raw(f'<circle cx="{x}" cy="{y}" r="6" class="b-paper s-ink" stroke-width="1.3"/>')
    f.text(596, 142, "每个交叉点是一组开关", 11.5, "f-ink2", anchor="end")
    # 时间条
    for col, x0 in ((0, 78), (1, 498)):
        f.text(x0 - 8, 236, "从设备 0", 11.5, "f-ink", anchor="end")
        f.text(x0 - 8, 270, "从设备 1", 11.5, "f-ink", anchor="end")
        f.line(x0, 292, x0 + 318, 292, role="ink", arrow=True, width=1.2)
        f.text(x0 + 306, 308, "时间", 11, "f-dim")
        w = 74
        for k in range(4 if col == 0 else 2):
            if col == 0:
                y, r = ((224, "gold"), (258, "comb"))[k % 2]
                f.rect(x0 + k * (w + 3), y, w, 24, f"f-{r}", 4, 'stroke-width="1.3"')
                f.text(x0 + k * (w + 3) + w / 2, y + 12, f"主设备 {k % 2}", 11, "f-ink")
            else:
                for j, (y, r) in enumerate(((224, "gold"), (258, "comb"))):
                    f.rect(x0 + k * (w + 3), y, w, 24, f"f-{r}", 4, 'stroke-width="1.3"')
                    f.text(x0 + k * (w + 3) + w / 2, y + 12, f"主设备 {j}", 11, "f-ink")
    return f


@fig("bus_xbar")
def bus_xbar():
    f = Fig(840, 372)
    ms = [(66, "主设备 0", "gold"), (168, "主设备 1", "comb")]
    decs = []
    for k, (y, name, role) in enumerate(ms):
        b = f.box(16, y, 92, 52, name, role=role, size=13)
        d = f.box(150, y, 92, 52, "译码", "去哪个从口？", role="ctl", size=13)
        f.wire(b.r, "h", d.x, role=role)
        decs.append(d)
    ports = [(24, "从口 0", "RAM", "mem"), (134, "从口 1", "APB 桥", "io"), (244, "从口 2", "默认从设备", "hot")]
    for s, (y, name, dev, role) in enumerate(ports):
        p = f.box(396, y, 236, 88, "", role="io")
        f.text(p.x + 12, y + 16, name, 12.5, "f-ink", weight=700, anchor="start")
        a = f.box(410, y + 32, 92, 44, "仲裁", "轮流", role="ctl", size=12.5)
        g = f.box(520, y + 32, 100, 44, "锁住", "直到响应结束", role="seq", size=12.5)
        f.wire(a.r, "h", g.x, role="ctl")
        e = f.box(700, y + 22, 124, 48, dev, "回答：出错" if s == 2 else None, role=role, size=13)
        f.wire((p.x2, y + 38), "h", e.x, role="data")
        f.wire((e.x, y + 56), "h", p.x2, role="data")
        for k, d in enumerate(decs):
            r = ms[k][2]
            f.wire((d.x2, d.cy - 12 + 12 * s), "h", 280 + 26 * k + 9 * s, "v", y + 42 + 18 * k, "h", p.x - 1, role=r, width=1.4)
    f.text(666, 48, "请求", 11, "f-ink2")
    f.text(666, 94, "响应", 11, "f-ink2")
    f.text(420, 356, "谁都不认领的地址去从口 2：它把整次访问走完，每一拍都回答“出错”，主设备不会卡住", 12.5, "f-ink2")
    return f


@fig("bus_apb_fsm")
def bus_apb_fsm():
    f = Fig(840, 308)
    y = 112
    a = f.state(130, y, "IDLE", r=40, role="io")
    b = f.state(400, y, "SETUP", r=40, role="ctl")
    c = f.state(670, y, "ACCESS", r=40, role="comb")
    f.arc(a, b, "", bend=0.0)
    f.text(265, y - 14, "有访问要做", 12, "f-ink2")
    f.arc(b, c, "", bend=0.0)
    f.text(535, y - 14, "下个周期一定走", 12, "f-ink2")
    f.loop(a, "没有访问", at="t")
    f.loop(c, "pready = 0：等", at="t", role="hot")
    f.arc(c, b, "", bend=0.2)
    f.text(500, y + 84, "pready = 1，还有下一次", 12, "f-ink2")
    f.arc(c, a, "", bend=0.26, role="mem")
    f.text(400, y + 174, "pready = 1，没有了", 12, "t-mem", weight=650)
    f.pill(66, y + 66, "psel = 0", role="io", mono=True)
    f.pill(400, 36, "psel = 1，penable = 0", role="ctl", mono=True)
    f.pill(740, y + 66, "psel = 1，penable = 1", role="comb", mono=True)
    return f


@fig("bus_wait")
def bus_wait():
    f = Fig(840, 384)
    f.line(420, 34, 420, 316, role="line", width=1.2, dash=True)
    f.text(210, 20, "读", 15, "f-ink", weight=700)
    f.text(630, 20, "写", 15, "f-ink", weight=700)

    def sig(x, y, s, who):
        w = tw(s, 13, True) + 22
        f.rect(x - w / 2, y - 15, w, 30, "f-gold" if who == "m" else "f-mem", 7, 'stroke-width="1.4"')
        f.text(x, y, s, 13, "f-ink", mono=True, weight=700)
    # 读
    sig(110, 70, "ARVALID", "m"); sig(310, 70, "ARREADY", "s")
    sig(310, 230, "RVALID", "s"); sig(110, 230, "RREADY", "m")
    f.wire((156, 62), "h", 262, dash=True, role="ink")
    f.wire((262, 80), "h", 156, role="hot", dash=True)
    f.raw('<path d="M203,74 l12,12 m0,-12 l-12,12" class="b-none s-hot" stroke-width="2.6"/>')
    f.wire((110, 87), "v", 150, "h", 296, "v", 212, role="mem", width=2.4)
    f.wire((318, 87), "v", 212, role="mem", width=2.4)
    f.text(204, 138, "两个都为 1 之后，才能给数据", 11.5, "t-mem", weight=650)
    f.wire((264, 222), "h", 154, dash=True, role="ink")
    f.wire((154, 240), "h", 264, role="hot", dash=True)
    f.raw('<path d="M203,234 l12,12 m0,-12 l-12,12" class="b-none s-hot" stroke-width="2.6"/>')
    # 写
    sig(490, 70, "AWVALID", "m"); sig(600, 70, "AWREADY", "s")
    sig(690, 70, "WVALID", "m"); sig(784, 70, "WREADY", "s")
    sig(716, 230, "BVALID", "s"); sig(530, 230, "BREADY", "m")
    for x in (490, 600, 690, 784):
        f.wire((x, 87), "v", 150, role="mem", width=2, arrow=False)
    f.wire((490, 150), "h", 784, role="mem", width=2.4, arrow=False)
    f.wire((716, 150), "v", 212, role="mem", width=2.4)
    f.text(576, 168, "地址、最后一拍数据都收下之后，才能给响应", 11.5, "t-mem", weight=650)
    f.wire((672, 222), "h", 574, dash=True, role="ink")
    f.wire((574, 240), "h", 672, role="hot", dash=True)
    f.raw('<path d="M617,234 l12,12 m0,-12 l-12,12" class="b-none s-hot" stroke-width="2.6"/>')
    for a, b in ((590, 500), (610, 680), (776, 704)):       # 主设备的两个 valid，都不许等从设备的 ready
        f.wire((a, 52), "v", 42, "h", b, "v", 52, role="hot", dash=True)
        f.raw(f'<path d="M{(a + b) / 2 - 6:g},36 l12,12 m0,-12 l-12,12" class="b-none s-hot" stroke-width="2.6"/>')
    f.text(645, 112, "谁先到都行", 11.5, "f-ink2")
    # 图例
    y = 338
    f.wire((40, y), "h", 84, role="mem", width=2.4)
    f.text(94, y, "必须等：前面的都发生了，后面的才能为 1", 12, "f-ink", anchor="start")
    f.wire((370, y), "h", 414, role="ink", dash=True)
    f.text(424, y, "可以等", 12, "f-ink", anchor="start")
    f.wire((500, y), "h", 544, role="hot", dash=True)
    f.raw('<path d="M514,332 l12,12 m0,-12 l-12,12" class="b-none s-hot" stroke-width="2.6"/>')
    f.text(554, y, "不许等：一等就可能两边都等下去", 12, "f-ink", anchor="start")
    f.text(420, 366, "黄框由主设备给，绿框由从设备给。箭头从“原因”指向“结果”", 12, "f-ink2")
    return f


@fig("bus_axil_chan")
def bus_axil_chan():
    f = Fig(840, 286)
    m = f.box(24, 36, 118, 226, "主设备", "Manager", role="gold", size=15)
    s = f.box(698, 36, 118, 226, "从设备", "Subordinate", role="mem", size=15)
    ch = [("AW", "写地址", "awaddr", True, "gold"), ("W", "写数据", "wdata  wstrb", True, "gold"), ("B", "写响应", "bresp", False, "mem"),
          ("AR", "读地址", "araddr", True, "gold"), ("R", "读数据", "rdata  rresp", False, "mem")]
    for k, (n, zh, sigs, right, role) in enumerate(ch):
        y = 58 + k * 44 + (10 if k > 2 else 0)
        a, b = (m.x2, s.x) if right else (s.x, m.x2)
        f.wire((a, y), "h", b, role=role, width=2.4)
        f.wire((b, y + 14), "h", a, role="ink", dash=True, width=1.2)
        f.pill(238, y, n, role=role, mono=True, size=12.5, solid=True)
        f.text(300, y - 11, zh, 12.5, "f-ink", weight=650)
        f.text(486, y - 11, sigs, 12.5, f"t-{role}", mono=True, weight=700)
        f.text(620, y + 25 if False else y - 11, "", 11)
    f.text(420, 278, "实线是 valid 和内容，虚线是对方的 ready。写用三个通道，读用两个", 12, "f-ink2")
    f.text(420, 14, "五个通道，每个都是一次独立的握手", 13.5, "f-ink", weight=700)
    return f


@fig("bus_axil_slave")
def bus_axil_slave():
    f = Fig(840, 318)
    f.group(196, 26, 626, 180, "写", role="comb", size=13)
    aw = f.reg(222, 52, 118, 50, "aw_full", "地址格子", role="seq", size=12.5, mono=True)
    w = f.reg(222, 132, 118, 50, "w_full", "数据格子", role="seq", size=12.5, mono=True)
    go = f.gate("and", 420, 96, s=1.35)
    f.wire(aw.r, "h", 384, "v", go["a"][1], "h", go["a"][0], role="ctl")
    f.wire(w.r, "h", 384, "v", go["b"][1], "h", go["b"][0], role="ctl")
    f.text(515, 100, "do_write", 12.5, "t-ctl", mono=True, weight=700, anchor="middle")
    rg = f.reg(584, 52, 104, 50, "next", "寄存器", role="mem", size=12.5, mono=True)
    bv = f.reg(584, 132, 104, 50, "bvalid", role="seq", size=12.5, mono=True)
    f.wire(go["o"], "h", 560, "v", 77, "h", rg.x, role="ctl")
    f.dot(560, 119, "ctl")
    f.wire((560, 119), "v", 157, "h", bv.x, role="ctl")
    f.wire((bv.cx, bv.y2), "v", 196, "h", 406, "v", 140, "h", 420, role="hot", dash=True)
    f.text(496, 184, "还举着，就先不写", 11.5, "t-hot", weight=650)
    f.group(196, 232, 626, 72, "读", role="mem", size=13)
    rv = f.reg(520, 244, 170, 48, "rvalid  rdata", role="seq", size=12.5, mono=True)
    f.text(330, 268, "收下地址的那个沿就取数，锁进寄存器", 12, "f-ink2")
    for y, n, right, x in ((77, "AW", True, aw.x), (157, "W", True, w.x), (252, "AR", True, 206)):
        f.pill(60, y, n, role="gold", mono=True, solid=True, size=12.5)
        f.wire((84, y), "h", x, role="gold", width=2)
    f.wire((206, 252), "h", 212, role="gold", arrow=False)
    f.wire((212, 252), "h", rv.x, role="gold", width=1.4)
    f.wire(bv.r, "h", 774, role="mem", width=2)
    f.pill(796, 157, "B", role="mem", mono=True, solid=True, size=12.5)
    f.wire(rv.r, "h", 774, role="mem", width=2)
    f.pill(796, 268, "R", role="mem", mono=True, solid=True, size=12.5)
    f.text(130, 118, "谁先到都行", 11.5, "f-ink2")
    return f


@fig("bus_rules")
def bus_rules():
    f = Fig(840, 262)
    r = f.box(300, 26, 240, 84, "axil_rules", "每条规矩一根线，违反的周期为 1", role="ctl", size=15, mono=True)
    f.text(420, 14, "", 11)
    a = f.box(28, 168, 350, 72, "仿真", role="io", size=14)
    f.text(203, 226, "任何一根线为 1：打印是哪一条，停下", 12, "f-ink2")
    b = f.box(462, 168, 350, 72, "形式验证", role="io", size=14)
    f.text(637, 226, "主设备的线：assume；从设备的线：assert", 12, "f-ink2")
    f.wire((360, r.y2), "v", 138, "h", 203, "v", a.y, role="ctl")
    f.wire((480, r.y2), "v", 138, "h", 637, "v", b.y, role="ctl")
    f.wire((150, 50), "h", r.x, role="data", bus=True)
    f.text(144, 50, "总线上的全部信号", 12.5, "f-ink", anchor="end")
    f.text(222, 38, "只看不碰", 11.5, "f-ink2")
    f.text(560, 58, "m_bad[2:0]  主设备犯的", 12, "f-ink2", anchor="start")
    f.text(560, 80, "s_bad[5:0]  从设备犯的", 12, "f-ink2", anchor="start")
    return f


@fig("bus_burst")
def bus_burst():
    f = Fig(840, 292)
    f.text(420, 16, "起始地址 0x38，每拍 4 字节，一共 4 拍。三种类型，三串地址", 13.5, "f-ink", weight=650)
    x0, w = 210, 58.0
    words = list(range(0x30, 0x50, 4))
    for i, a in enumerate(words):
        f.rect(x0 + i * w, 42, w, 24, "f-io", 3, 'stroke-width="1"')
        f.text(x0 + i * w + w / 2, 54, f"0x{a:02x}", 11.5, "f-ink", mono=True)
    f.line(x0 + 4 * w, 36, x0 + 4 * w, 262, role="hot", width=1.4, dash=True)
    f.text(x0 + 4 * w + 6, 274, "16 字节的边界", 11.5, "t-hot", weight=650, anchor="start")
    rows = [("INCR", "01", [0x38, 0x3c, 0x40, 0x44], "comb", "一直往上加"), ("WRAP", "10", [0x38, 0x3c, 0x30, 0x34], "ctl", "到了边界绕回去"), ("FIXED", "00", [0x38] * 4, "gold", "停在同一个地址")]
    for k, (n, code, seq, role, note) in enumerate(rows):
        y = 84 + k * 62
        f.text(18, y + 14, n, 14, f"t-{role}", mono=True, weight=700, anchor="start")
        f.text(76, y + 14, code, 12, "f-dim", mono=True, anchor="start")
        f.text(18, y + 34, note, 11.8, "f-ink2", anchor="start")
        if n == "FIXED":
            i = words.index(0x38)
            for j in range(4):
                f.rect(x0 + i * w + 4 + j * 13, y + 4, 12, 28, f"f-{role}", 3, 'stroke-width="1.3"')
                f.text(x0 + i * w + 10 + j * 13, y + 18, str(j + 1), 11, "f-ink", mono=True, weight=700)
        else:
            for j, a in enumerate(seq):
                i = words.index(a)
                f.rect(x0 + i * w + 4, y + 4, w - 8, 28, f"f-{role}", 4, 'stroke-width="1.3"')
                f.text(x0 + i * w + w / 2, y + 18, f"第 {j + 1} 拍", 11.5, "f-ink", weight=600)
        if n == "WRAP":
            f.wire((x0 + 4 * w - 6, y + 34), "v", y + 48, "h", x0 + 12, "v", y + 35, role=role)
    f.text(756, 98, "普通的搬运", 11.8, "f-ink2")
    f.text(756, 160, "cache 要的字先来", 11.8, "f-ink2")
    f.text(756, 222, "往 FIFO 里灌", 11.8, "f-ink2")
    return f


@fig("bus_4k")
def bus_4k():
    f = Fig(840, 236)
    x0, w = 60, 720
    mid = x0 + w * 0.5
    f.rect(x0, 40, w / 2, 40, "f-mem", 4, 'stroke-width="1.4"')
    f.rect(mid, 40, w / 2, 40, "f-io", 4, 'stroke-width="1.4"')
    f.text(x0 + w * .22, 60, "从设备 A：0x0000 – 0x0fff", 13, "f-ink", weight=650)
    f.text(mid + w * .26, 60, "从设备 B：0x1000 – 0x1fff", 13, "f-ink", weight=650)
    f.line(mid, 26, mid, 212, role="hot", width=1.8, dash=True)
    f.text(mid, 16, "0x1000：4 KB 边界", 12.5, "t-hot", weight=700)
    a, b = mid - 116, mid + 232
    f.rect(a, 100, b - a, 26, "f-hot", 5, 'stroke-width="1.4"')
    f.text(a - 10, 113, "一次 12 拍，从 0x0ff0 开始", 12.5, "f-ink", anchor="end", weight=650)
    f.text(b + 10, 113, "后 8 拍该归谁？", 12, "t-hot", anchor="start", weight=650)
    f.rect(a, 148, mid - a - 2, 26, "f-comb", 5, 'stroke-width="1.4"')
    f.text((a + mid) / 2, 161, "4 拍", 12, "f-ink", weight=650)
    f.rect(mid + 2, 148, b - mid - 2, 26, "f-comb", 5, 'stroke-width="1.4"')
    f.text((mid + b) / 2, 161, "8 拍，第二次 burst", 12, "f-ink", weight=650)
    f.text(a - 10, 161, "拆成两次就没有问题", 12.5, "f-ink", anchor="end", weight=650)
    f.text(420, 224, "互连只看第一拍的地址就决定送给谁，后面的拍都跟着去同一个从设备", 12.5, "f-ink2")
    return f


@fig("bus_ot")
def bus_ot():
    """按比例画：第一拍等 20 个周期，一次 16 拍。"""
    f = Fig(840, 300)
    s, x0 = 6.6, 118
    f.text(420, 16, "每次 burst 16 拍，第一拍要等 20 个周期（按比例画，横轴是周期）", 13.5, "f-ink", weight=650)

    def band(y, rows, title, sub):
        f.text(108, y + 10, title, 12.5, "f-ink", anchor="end", weight=700)
        f.text(108, y + 28, sub, 11.2, "f-ink2", anchor="end")
        for k, (t, data_at) in enumerate(rows):
            yy = y + k * 21
            if x0 + (data_at + 16) * s > 832:
                break
            f.rect(x0 + t * s, yy, (data_at - t) * s, 17, "f-io", 3, 'stroke-width="1" stroke-dasharray="4 3"')
            f.rect(x0 + data_at * s, yy, 16 * s, 17, "f-data", 3, 'stroke-width="1.2"')
            f.text(x0 + (data_at + 8) * s, yy + 9, "16 拍", 10.8, "f-ink", weight=600)
            if (data_at - t) * s > 60:
                f.text(x0 + (t + data_at) / 2 * s, yy + 9, "等", 10.8, "f-ink2")
    band(40, [(0, 20), (36, 56), (72, 92)], "一次一个", "等完再发下一个")
    band(120, [(0, 20), (1, 36), (36, 56), (52, 72), (72, 92)], "同时两个", "等的时间重叠了")
    f.line(x0, 236, 826, 236, role="ink", width=1.2, arrow=True)
    for t in range(0, 101, 20):
        f.line(x0 + t * s, 232, x0 + t * s, 240, role="ink", width=1.1)
        f.text(x0 + t * s, 252, str(t), 11, "f-dim", mono=True)
    f.text(420, 280, "数据通道上，深色的部分才是在干活。同时在路上的请求越多，空白越少", 12.5, "f-ink2")
    return f


@fig("bus_chip")
def bus_chip():
    f = Fig(840, 318)
    ms = [("取指令", "gold"), ("读写数据", "gold"), ("DMA", "comb")]
    for i, (n, r) in enumerate(ms):
        b = f.box(160 + i * 190, 18, 128, 42, n, role=r, size=13.5)
        f.wire(b.b, "v", 104, role="data", both=True, bus=True)
    f.group(144, 8, 354, 62, "", role="gold")
    f.text(132, 38, "处理器", 12.5, "t-gold", weight=700, anchor="end")
    x = f.box(110, 104, 560, 44, "mbus crossbar", role="ctl", size=15)
    f.text(690, 126, "快：能 burst，", 12, "f-ink2", anchor="start")
    f.text(690, 143, "两路同时走", 12, "f-ink2", anchor="start")
    ram = f.box(130, 188, 140, 44, "RAM", role="mem", size=14)
    br = f.box(430, 188, 150, 44, "mbus → APB 桥", role="ctl", size=13)
    f.wire((200, 148), "v", ram.y, role="data", both=True, bus=True)
    f.wire((505, 148), "v", br.y, role="data", both=True, bus=True)
    f.rect(270, 254, 540, 6, "b-io", 3)
    f.wire((505, 232), "v", 254, role="io", both=True)
    for i, n in enumerate(("UART", "定时器", "中断控制", "GPIO", "……")):
        b = f.box(282 + i * 106, 278, 92, 34, n, role="io", size=12.5)
        f.wire((b.cx, 260), "v", b.y, role="io", both=True)
    f.text(262, 257, "APB：慢，但是省", 12, "f-ink2", anchor="end")
    return f
