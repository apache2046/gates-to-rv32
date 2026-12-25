"""第 mem 章（存储器与寄存器堆）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("mem_struct")
def struct():
    f = Fig(840, 330)
    f.text(420, 18, "写 5a 到单元 2，同时读单元 1", 14, "f-ink", weight=700)
    dec = f.box(150, 62, 96, 210, "写译码器", "waddr → 一行", role="comb", size=13.5)
    f.text(34, 142, "waddr = 2", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((112, 142), "h", dec.x, role="ctl", bus=True)
    f.text(34, 192, "we = 1", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((90, 192), "h", dec.x, role="ctl")
    m = f.mux(610, 56, h=222, w=36, n=5, labels=[""] * 5)
    names = ["mem[0]", "mem[1]", "mem[2]", "⋮", "mem[15]"]
    for i, name in enumerate(names):
        y = 72 + i * 40
        hot, rd = i == 2, i == 1
        f.box(344, y, 168, 28, name if name != "⋮" else "", role="gold" if hot else "mem", size=12.5, mono=True)
        if name == "⋮":
            f.text(428, y + 14, "⋮", 15, "f-ink2", weight=700)
        f.wire((dec.x2, y + 14), "h", 344, role="ctl", width=2.6 if hot else 1.1, arrow=hot, dash=not hot)
        f.wire((512, y + 14), "h", 566, "v", m["i"][i][1], "h", 610, role="data", width=2.6 if rd else 1.1, arrow=rd, dash=not rd, radius=4)
    for i, v in enumerate("00101"[:3]):
        f.text(262, 76 + i * 40, v, 12, "t-ctl", mono=True, weight=700)
    f.text(214, 46, "wdata = 5a", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((300, 46), "h", 428, "v", 72, role="data", bus=True)
    f.text(440, 46, "送到每一行，只有被点名的那一行在时钟沿收下", 12, "f-ink2", anchor="start")
    f.wire(m["o"], "h", 706, role="data", bus=True)
    f.text(716, m["o"][1], "rdata", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.text(628, 314, "raddr = 1", 13, "f-ink", mono=True, weight=700)
    f.wire((628, 303), "v", m["s"][1] + 1, role="ctl", bus=True)
    f.text(198, 296, "写：译码器点名", 12.5, "t-comb", weight=650)
    f.text(716, 200, "读：选择器", 12.5, "t-ctl", weight=650, anchor="start")
    f.text(716, 220, "挑一行送出去", 12.5, "t-ctl", weight=650, anchor="start")
    f.text(428, 296, "每一行是 8 只触发器", 12.5, "t-mem", weight=650)
    return f


def _hfet(f: Fig, x, y, role="comb"):
    """横放的 MOS 管：沟道左右走，栅极朝上。返回 (左端, 右端, 栅极)。"""
    f.raw(f'<path d="M{x - 26},{y} H{x - 12} V{y - 8} H{x + 12} V{y} H{x + 26}" class="b-none s-{role}" stroke-width="1.8" stroke-linecap="round"/>')
    f.raw(f'<path d="M{x - 12},{y - 13} H{x + 12}" class="b-none s-{role}" stroke-width="2.2"/>')
    f.raw(f'<path d="M{x},{y - 13} V{y - 30}" class="b-none s-{role}" stroke-width="1.8"/>')
    return (x - 26, y), (x + 26, y), (x, y - 30)


@fig("mem_cells")
def cells():
    f = Fig(860, 340)
    # ── 左：SRAM 六管单元
    f.group(14, 26, 512, 300, "SRAM 的一位：6 个晶体管", role="mem")
    wl = 74
    f.line(58, wl, 482, wl, role="ctl", width=2.6)
    f.text(270, wl - 13, "字线（word line）：拉高 = 选中这一行", 12, "t-ctl", weight=650)
    for x, name in ((58, "位线 BL"), (482, "位线 BLB")):
        f.line(x, 92, x, 262, role="data", width=2.6)
        f.text(x, 276, name, 12, "t-data", weight=650)
    y = 160
    l, r, g = _hfet(f, 118, y)
    f.wire((58, y), "h", l[0], role="data", arrow=False)
    f.wire((g[0], wl), "v", g[1], role="ctl", arrow=False)
    f.dot(g[0], wl, "ctl")
    l2, r2, g2 = _hfet(f, 422, y)
    f.wire((482, y), "h", r2[0], role="data", arrow=False)
    f.wire((g2[0], wl), "v", g2[1], role="ctl", arrow=False)
    f.dot(g2[0], wl, "ctl")
    # 两个交叉连接的反相器
    a = f.gate("not", 247, 122, role="mem")                              # 左 → 右
    b_y = 198
    f.raw(f'<path d="M293,{b_y - 17} L255,{b_y} L293,{b_y + 17} Z" class="f-mem" stroke-width="1.5" stroke-linejoin="round"/>')
    f.raw(f'<circle cx="251" cy="{b_y}" r="3.6" class="f-mem" stroke-width="1.5"/>')
    f.wire((r[0], y), "h", 196, role="mem", arrow=False)
    f.wire((l2[0], y), "h", 344, role="mem", arrow=False)
    f.wire((196, y), "v", a["a"][1], "h", a["a"][0], role="mem", arrow=False)
    f.wire(a["o"], "h", 344, "v", y, role="mem", arrow=False)
    f.wire((344, y), "v", b_y, "h", 293, role="mem", arrow=False)
    f.wire((247, b_y), "h", 196, "v", y, role="mem", arrow=False)
    f.dot(196, y, "mem")
    f.dot(344, y, "mem")
    f.text(186, y + 17, "Q", 13, "t-mem", mono=True, weight=700, anchor="end")
    f.text(356, y + 17, "非 Q", 12.5, "t-mem", weight=700, anchor="start")
    f.text(270, y + 9, "4 个管子", 11.5, "f-ink2")
    f.text(118, y + 34, "1 个管子", 11.5, "f-ink2")
    f.text(422, y + 34, "1 个管子", 11.5, "f-ink2")
    f.text(270, 240, "两个反相器头尾相接，互相撑着对方", 12, "f-ink2")
    f.text(270, 300, "不断电就一直记得，读多少次都不变", 12.5, "f-ink", weight=650)
    # ── 右：DRAM 单元
    f.group(546, 26, 300, 300, "DRAM 的一位：1 个晶体管加 1 个电容", role="io")
    f.line(590, wl, 812, wl, role="ctl", width=2.6)
    f.text(700, wl - 13, "字线", 12, "t-ctl", weight=650)
    f.line(604, 92, 604, 262, role="data", width=2.6)
    f.text(604, 276, "位线", 12, "t-data", weight=650)
    l3, r3, g3 = _hfet(f, 668, y)
    f.wire((604, y), "h", l3[0], role="data", arrow=False)
    f.wire((g3[0], wl), "v", g3[1], role="ctl", arrow=False)
    f.dot(g3[0], wl, "ctl")
    f.wire((r3[0], y), "h", 744, "v", 190, role="gold", arrow=False, width=2)
    f.line(724, 190, 764, 190, role="gold", width=3)
    f.line(724, 200, 764, 200, role="gold", width=3)
    f.line(744, 200, 744, 224, role="gold", width=2)
    for k, w in enumerate((16, 10, 4)):
        f.line(744 - w, 224 + k * 5, 744 + w, 224 + k * 5, role="gold", width=1.8)
    f.text(776, 189, "电容", 12, "t-gold", weight=650, anchor="start")
    f.text(776, 207, "有电 = 1", 11.5, "f-ink2", anchor="start")
    f.text(690, 258, "电荷会慢慢漏掉", 12, "t-hot", weight=650, anchor="start")
    f.text(696, 300, "读一次就没了，放着也会漏：要刷新", 12.5, "f-ink", weight=650)
    return f


@fig("mem_family")
def family():
    f = Fig(860, 380)
    cols = [("触发器阵列", "seq", "一只触发器", "寄存器堆", "几十到几千位", "想要几个有几个", "0.54 ns"),
            ("LUT RAM", "ctl", "查找表里的格子", "ECP5：16 × 4 位", "整片 194 Kbit", "一写，加几个读", "一级查找表"),
            ("块 RAM", "mem", "FPGA 里的 SRAM 块", "ECP5：每块 18 Kbit", "整片 1008 Kbit", "两个口", "2.15 ns"),
            ("SRAM 硬宏", "mem", "6 个晶体管", "处理器里的 cache", "每 mm² 38 Mbit", "一到两个口", "一个周期"),
            ("DRAM", "io", "1 管 + 1 电容", "内存条上的一颗", "每颗 16 Gbit", "一个口", "27.5 ns 起")]
    heads = ["一位存在哪", "例子", "容量", "同时读写几处", "多久出数据"]
    x0, w, y0, rh = 112, 146, 20, 50
    for i, h in enumerate(heads):
        f.text(100, y0 + 62 + i * rh, h, 12.5, "f-ink2", anchor="end", weight=650)
        if i:
            f.line(16, y0 + 62 + i * rh - rh / 2, 848, y0 + 62 + i * rh - rh / 2, role="line", width=1)
    for k, (name, role, *vals) in enumerate(cols):
        x = x0 + k * (w + 1)
        f.rect(x + 3, y0, w - 6, 34 + rh * 5 + 4, f"f-{role}", 10, 'stroke-width="1.3" fill-opacity=".45"')
        f.text(x + w / 2, y0 + 18, name, 14.5, "f-ink", weight=700)
        for i, v in enumerate(vals):
            f.text(x + w / 2, y0 + 62 + i * rh, v, 12.6, "f-ink", weight=700 if i in (2, 4) else None)
    y = 336
    f.wire((x0 + 6, y), "h", x0 + 5 * w - 2, role="gold", width=2.6)
    f.text(x0 + 6, y + 20, "离运算近，快，贵，端口多", 12.5, "t-gold", anchor="start", weight=650)
    f.text(x0 + 5 * w - 2, y + 20, "离得远，慢，便宜，装得多", 12.5, "t-gold", anchor="end", weight=650)
    return f


@fig("mem_tile")
def tile():
    f = Fig(860, 326)

    def frame(x, w, title, sub):
        f.text(x + w / 2, 20, title, 13.5, "f-ink", weight=700)
        f.text(x + w / 2, 40, sub, 12, "f-ink2")
    # A：2K × 2，十六块并排
    frame(16, 330, "iCE40：每块当成 2K × 2", "只在宽度方向拼")
    for k in range(16):
        x = 20 + k * 20.2
        f.rect(x, 62, 18.4, 156, "f-mem", 3, 'stroke-width="1.2"')
    f.text(29, 231, "31:30", 11, "f-ink2", mono=True, anchor="start")
    f.text(338, 231, "1:0", 11, "f-ink2", mono=True, anchor="end")
    f.pill(181, 140, "每块 2048 行", role="mem", size=12.5)
    f.text(181, 262, "16 块", 15, "t-mem", weight=700)
    f.text(181, 284, "每块出 2 位，拼成 32 位，外面不加电路", 12, "f-ink2")
    # B：256 × 16，两列八行
    frame(372, 300, "iCE40：每块当成 256 × 16", "宽度、深度两个方向都拼")
    for r in range(8):
        for c in range(2):
            f.rect(384 + c * 92, 62 + r * 19.6, 88, 17.8, "f-mem", 3, 'stroke-width="1.2"')
    f.text(428, 231, "31:16", 11, "f-ink2", mono=True)
    f.text(520, 231, "15:0", 11, "f-ink2", mono=True)
    m = f.mux(610, 60, h=160, w=28, n=2, labels=["", ""])
    for r in range(8):
        f.wire((568, 71 + r * 19.6), "h", 610, role="data", arrow=False, width=1.1)
    f.wire(m["o"], "h", 672, role="data")
    f.text(624, 231, "8 选 1", 11.5, "t-ctl", weight=650)
    f.text(522, 262, "也是 16 块", 15, "t-mem", weight=700)
    f.text(522, 284, "地址高 3 位选一行：多出译码和选择器", 12, "f-ink2")
    # C：ECP5
    frame(700, 150, "ECP5：2K × 9", "每块 18 Kbit")
    for k in range(4):
        f.rect(706 + k * 35, 62, 32, 156, "f-mem", 4, 'stroke-width="1.2"')
        f.text(722 + k * 35, 140, f"{31 - 8 * k}:{24 - 8 * k}", 10.5, "f-ink", mono=True, extra=f'transform="rotate(-90 {722 + k * 35} 140)"')
    f.text(775, 262, "4 块", 15, "t-mem", weight=700)
    f.text(775, 284, "每块第 9 位空着", 12, "f-ink2")
    for x in (359, 686):
        f.line(x, 10, x, 296, role="line", width=1.2, dash=True)
    f.text(430, 314, "同样的 2K × 32，三种拼法。综合器会替你选，你要做的是估得出大概几块。", 12.5, "f-ink2")
    return f


@fig("mem_regfile")
def regfile():
    f = Fig(860, 330)
    f.group(306, 28, 232, 210, "32 个 32 位寄存器", role="mem")
    f.box(326, 48, 192, 26, "x0：恒为 0，写不进去", role="io", size=12, dash=True)
    for i, n in enumerate(["x1", "x2", "", "x31"]):
        y = 82 + i * 36
        if n:
            f.box(326, y, 192, 28, n, role="mem", size=13, mono=True)
        else:
            f.text(422, y + 14, "⋮", 16, "f-ink2", weight=700)
    for y, name, role in ((86, "waddr", "ctl"), (128, "wdata", "data"), (170, "we", "ctl")):
        f.text(30, y, name, 13.5, "f-ink", mono=True, weight=700, anchor="start")
        f.wire((86, y), "h", 306, role=role, bus=name != "we")
    f.text(196, 66, "一个写口", 12.5, "f-ink2")
    f.text(690, 40, "两个读口：同时读两个寄存器", 12.5, "f-ink2")
    for k, (y, name) in enumerate(((64, "1"), (176, "2"))):
        m = f.mux(618, y, h=70, w=30, n=2, labels=["", ""])
        f.wire((538, m["i"][0][1]), "h", 618, role="data", bus=True)
        f.wire(m["o"], "h", 730, role="data", bus=True)
        f.text(742, m["o"][1], f"rdata{name}", 13.5, "f-ink", mono=True, weight=700, anchor="start")
        f.text(690, y + 84, f"raddr{name}", 12.5, "f-ink", mono=True, weight=700, anchor="start")
        f.wire((684, y + 84), "h", 633, "v", m["s"][1] + 1, role="ctl", bus=True)
    by1, by2 = 64 + 70 * 2 / 3, 176 + 70 * 2 / 3
    f.wire((150, 128), "v", 284, "h", 580, "v", by2, "h", 618, role="hot", dash=True, width=1.9)
    f.wire((580, by2), "v", by1, "h", 618, role="hot", dash=True, width=1.9)
    f.dot(150, 128, "hot")
    f.dot(580, by2, "hot")
    f.text(365, 306, "旁路（BYPASS = 1 才有）：读的正是这个周期要写的寄存器，就把 wdata 直接送过去", 12.5, "t-hot", weight=650)
    return f


@fig("mem_ring")
def ring():
    f = Fig(860, 360)
    f.text(20, 22, "触发器版：每来一个数，6 个数一起往右挪一格", 13.5, "f-ink", weight=700, anchor="start")
    rows = [("第 7 个沿之后", ["07", "06", "05", "04", "03", "02"]), ("第 8 个沿之后", ["08", "07", "06", "05", "04", "03"])]
    for i, (t, vals) in enumerate(rows):
        y = 44 + i * 58
        f.text(128, y + 17, t, 12.5, "f-ink2", anchor="end")
        bs = f.cells(150, y, [(v, "gold" if v == "05" else "seq") for v in vals], cw=74, h=34, size=13.5)
        if i == 0:
            for k in range(5):
                f.wire((bs[k].cx, y + 34), "to", bs[k + 1].cx, y + 58, role="hot" if vals[k] == "05" else "io", width=2 if vals[k] == "05" else 1.2)
        f.text(612, y + 17, f"dout = {vals[-1]}", 13, "t-data", mono=True, weight=700, anchor="start")
    f.text(732, 74, "05 每次都在搬家", 12.5, "t-hot", weight=650, anchor="start")
    f.line(16, 160, 844, 160, role="line", width=1.2, dash=True)
    f.text(20, 184, "RAM 版：数据写进去就不动，动的是指针 p；最后一级是 RAM 自己的输出寄存器", 13.5, "f-ink", weight=700, anchor="start")
    rows = [("第 7 个沿之后", ["06", "07", "03", "04", "05"], 2, "02"), ("第 8 个沿之后", ["06", "07", "08", "04", "05"], 3, "03")]
    for i, (t, vals, p, out) in enumerate(rows):
        y = 220 + i * 72
        f.text(128, y + 17, t, 12.5, "f-ink2", anchor="end")
        bs = f.cells(150, y, [(v, "gold" if v == "05" else "mem") for v in vals], cw=74, h=34, size=13.5)
        f.text(bs[p].cx, y - 13, "p", 13, "t-ctl", mono=True, weight=700)
        f.wire((bs[p].cx + 10, y - 13), "h", bs[p].cx + 34, role="ctl", width=1.6)
        f.box(542, y, 56, 34, out, role="seq", size=13.5, mono=True)
        f.text(612, y + 17, f"dout = {out}", 13, "t-data", mono=True, weight=700, anchor="start")
        for k, b in enumerate(bs):
            f.text(b.cx, y + 45, str(k), 10.5, "f-dim", mono=True)
    f.text(732, 237, "p 指着最老的 03", 12.5, "t-ctl", weight=650, anchor="start")
    f.text(732, 299, "取走 03，在原处", 12.5, "t-ctl", weight=650, anchor="start")
    f.text(732, 317, "放进 08，p 走一格", 12.5, "t-ctl", weight=650, anchor="start")
    return f


@fig("mem_rowcol")
def rowcol():
    """块 RAM 内部：行译码、位线、灵敏放大器；说明为什么一个周期只能动一行。"""
    f = Fig(860, 300)
    f.group(196, 34, 300, 176, "存储阵列：一行一根字线，一列一对位线", role="mem")
    for r in range(5):
        for c in range(10):
            on = r == 2
            f.rect(214 + c * 27, 56 + r * 28, 22, 20, "f-gold" if on else "f-mem", 3, 'stroke-width="1.1"')
    f.box(70, 48, 88, 152, "行译码", role="comb", size=13.5)
    for r in range(5):
        f.wire((158, 66 + r * 28), "h", 208, role="ctl", width=2.6 if r == 2 else 1, arrow=False)
    f.text(20, 124, "地址", 13, "f-ink", weight=700, anchor="start")
    f.wire((50, 124), "h", 70, role="ctl", bus=True)
    for c in range(10):
        f.wire((225 + c * 27, 196), "v", 226, role="data", width=1.2)
    f.box(204, 226, 284, 30, "灵敏放大器 + 输出锁存", role="seq", size=13)
    f.wire((488, 241), "h", 560, role="data", bus=True)
    f.text(572, 241, "整行一起出来", 13, "t-data", weight=650, anchor="start")
    notes = ["① 位线事先充到高电平；时钟沿把地址存下来", "② 一根字线拉高，整行单元接到位线上", "③ 灵敏放大器认出 0 / 1，存进输出锁存",
             "④ 一对位线同一时刻只能给一行用，", "     所以一个口一个周期只能动一个地址"]
    for i, t in enumerate(notes):
        f.text(540, 58 + i * 27, t, 12.8, "f-ink" if i < 3 else "t-hot", anchor="start", weight=None if i < 3 else 650)
    f.text(346, 280, "一个阵列只配一套译码和放大器：位越多，摊到每一位的开销越小", 12.5, "f-ink2")
    return f
