"""“手工搭门”一章（handgate）的手绘图。

这一章的颜色：data 操作数和结果，ctl 控制线，comb 库单元，gold 进位，mem 好的一边（省下来的），hot 要当心的地方，io 中性。
单元面积写在图上的，都是 sky130_fd_sc_hd 典型工艺角 .lib 里的 area，正文里用 make areas 打印过。
"""
from figlib import Fig
from reg import fig


@fig("handgate_mux")
def mux():
    """32 个 o22ai 当反相的二选一：两根选择线全体共用。"""
    f = Fig(860, 254)
    f.text(46, 42, "s", 15, "f-ink", mono=True, weight=700)
    f.box(84, 82, 92, 40, "inv_8", role="ctl", size=13, mono=True)
    f.wire((66, 42), "v", 102, "h", 83, role="ctl")
    f.dot(66, 42, "ctl")
    f.wire((56, 42), "h", 836, role="ctl", arrow=False, width=2.4)
    f.wire((176, 102), "h", 836, role="ctl", arrow=False, width=2.4)
    f.text(200, 28, "hi = s", 12.5, "t-ctl", mono=True, weight=650, anchor="start")
    f.text(200, 88, "lo = !s", 12.5, "t-ctl", mono=True, weight=650, anchor="start")
    xs = [280, 396, 700]
    for x, k in zip(xs, ("31", "30", "0")):
        f.box(x, 150, 100, 50, "o22ai_1", "6.26 µm²", role="comb", mono=True, size=13)
        f.wire((x + 38, 42), "v", 149, role="ctl")
        f.dot(x + 38, 42, "ctl")
        f.wire((x + 84, 102), "v", 149, role="ctl")
        f.dot(x + 84, 102, "ctl")
        f.wire((x + 14, 128), "v", 149, role="data")
        f.text(x + 14, 119, f"a{k}", 11.5, "f-ink2", mono=True)
        f.wire((x + 62, 128), "v", 149, role="data")
        f.text(x + 62, 119, f"b{k}", 11.5, "f-ink2", mono=True)
        f.wire((x + 50, 200), "v", 226, role="data")
        f.text(x + 50, 238, f"y{k}", 12, "f-ink", mono=True, weight=650)
    f.text(606, 175, "……", 18, "f-dim")
    f.text(46, 176, "一个单元算的是\n!((a + hi) · (b + lo))", 12.5, "f-ink2", anchor="start")
    return f


@fig("handgate_sel")
def sel():
    """同一个门，选择线的三种接法。"""
    f = Fig(800, 150)
    rows = [["hi  lo", "a + hi", "b + lo", "输出", "意思"],
            ["0   1", "a", "1", ("!a", "data"), "选 a"],
            ["1   0", "1", "b", ("!b", "data"), "选 b"],
            ["1   1", "1", "1", ("0", "gold"), "谁也不选，输出固定是 0"]]
    f.grid(60, 14, rows, [110, 110, 110, 110, 240], rh=30, size=13, mono=False)
    return f


@fig("handgate_half")
def half():
    """半和借用产生门的输出。"""
    f = Fig(860, 250)
    for x0, title, role in ((20, "各做各的：12.51 µm²", "hot"), (450, "共用一个 nand2：8.76 µm²", "mem")):
        f.text(x0 + 195, 18, title, 14, f"t-{role}", weight=700)
        f.rect(x0, 36, 390, 200, "f-paper", 10, 'stroke-width="1"')
    # 左：nand2 + xnor2（它里面又有一个 nand2）
    f.text(44, 84, "a", 14, "f-ink", mono=True, weight=700)
    f.text(44, 112, "b", 14, "f-ink", mono=True, weight=700)
    f.box(120, 66, 96, 46, "nand2_1", "3.75", role="comb", mono=True, size=13)
    f.wire((54, 84), "h", 119, role="data")
    f.wire((54, 112), "h", 78, "v", 98, "h", 119, role="data")
    f.wire((216, 89), "h", 330, role="gold")
    f.text(368, 89, "产生 g", 12.5, "t-gold", weight=650)
    f.group(108, 146, 212, 74, "xnor2_1 里面：8.76", role="io")
    f.box(122, 164, 78, 40, "与非", role="io", size=12.5)
    f.box(226, 164, 78, 40, "或与非", role="io", size=12.5)
    f.wire((200, 184), "h", 225, role="io")
    f.wire((78, 112), "v", 192, "h", 121, role="data")
    f.dot(78, 112, "data")
    f.wire((94, 84), "v", 176, "h", 121, role="data")
    f.dot(94, 84, "data")
    f.wire((320, 184), "h", 338, role="data")
    f.text(368, 184, "半和", 12.5, "t-data", weight=650)
    # 右：一个 nand2 + 一个 o21ai
    f.text(474, 84, "a", 14, "f-ink", mono=True, weight=700)
    f.text(474, 112, "b", 14, "f-ink", mono=True, weight=700)
    f.box(550, 66, 96, 46, "nand2_1", "3.75", role="comb", mono=True, size=13)
    f.wire((484, 84), "h", 549, role="data")
    f.wire((484, 112), "h", 508, "v", 98, "h", 549, role="data")
    f.wire((646, 89), "h", 760, role="gold")
    f.text(798, 89, "产生 g", 12.5, "t-gold", weight=650)
    f.box(610, 160, 96, 46, "o21ai_1", "5.00", role="mem", mono=True, size=13)
    f.wire((680, 89), "v", 159, role="gold")
    f.dot(680, 89, "gold")
    f.wire((508, 112), "v", 193, "h", 609, role="data")
    f.dot(508, 112, "data")
    f.wire((526, 84), "v", 175, "h", 609, role="data")
    f.dot(526, 84, "data")
    f.wire((706, 183), "h", 768, role="data")
    f.text(798, 183, "半和", 12.5, "t-data", weight=650)
    return f


@fig("handgate_polarity")
def polarity():
    """一级高有效、一级低有效地交替，不用反相器。"""
    f = Fig(860, 236)
    f.text(20, 24, "一路同相：每一级是一个反相的门，再补一个反相器", 13, "f-ink2", weight=650, anchor="start")
    f.text(20, 136, "一级一级交替：反相不用补，下一级换一种门接着算", 13, "f-ink2", weight=650, anchor="start")
    x = 30
    for k in range(3):
        a = f.box(x, 46, 92, 44, "a21oi", "5.00", role="comb", mono=True, size=13)
        b = f.box(x + 118, 46, 66, 44, "inv", "3.75", role="hot", mono=True, size=13)
        f.wire(a.r, "h", b.x - 1, role="gold")
        if k < 2:
            f.wire(b.r, "h", x + 183 + 66, role="gold")
        x += 250
    f.wire((750 - 36, 68), "h", 800, role="gold")
    f.text(824, 68, "进位", 12.5, "t-gold", weight=650)
    names = [("nand2", "3.75", "低"), ("o21ai", "5.00", "高"), ("a21oi", "5.00", "低"), ("o21ai", "5.00", "高")]
    x = 30
    for k, (n, a, p) in enumerate(names):
        q = f.box(x, 160, 104, 44, n, a, role="mem", mono=True, size=13)
        f.wire(q.r, "h", x + 183 if k < 3 else 800, role="gold")
        f.text(x + 144, 148 + 20, p + "有效", 11.5, "t-gold", weight=600)
        x += 184
    f.text(824, 182, "进位", 12.5, "t-gold", weight=650)
    return f


@fig("handgate_slice")
def slice_():
    """手工 ALU 的一位：加、减、与、或、异或走同一条路。"""
    f = Fig(880, 372)
    f.text(30, 96, "b", 15, "f-ink", mono=True, weight=700)
    f.text(30, 206, "a", 15, "f-ink", mono=True, weight=700)
    bx = f.box(74, 74, 86, 44, "xor2", "8.76", role="comb", mono=True, size=13)
    f.wire((40, 96), "h", 73, role="data")
    f.pill(117, 40, "sub", "ctl", mono=True)
    f.wire((117, 50), "v", 73, role="ctl")
    gn = f.box(236, 52, 92, 44, "nand3", "5.00", role="comb", mono=True, size=13)
    pn = f.box(236, 132, 92, 44, "nor3", "5.00", role="comb", mono=True, size=13)
    hn = f.box(236, 232, 92, 44, "o31ai", "7.51", role="comb", mono=True, size=13)
    # b' 送到三个门
    f.wire((160, 96), "h", 192, role="data", arrow=False)
    f.wire((192, 96), "v", 74, "h", 235, role="data")
    f.wire((192, 96), "v", 154, "h", 235, role="data")
    f.wire((192, 154), "v", 244, "h", 235, role="data")
    f.dot(192, 96, "data")
    f.dot(192, 154, "data")
    f.text(176, 82, "b'", 12.5, "t-data", mono=True, weight=650)
    # a
    f.wire((40, 206), "h", 212, role="data", arrow=False)
    f.wire((212, 206), "v", 88, "h", 235, role="data")
    f.wire((212, 168), "h", 235, role="data")
    f.wire((212, 206), "v", 264, "h", 235, role="data")
    f.dot(212, 206, "data")
    f.dot(212, 168, "data")
    f.pill(282, 22, "x", "ctl", mono=True)
    f.wire((282, 32), "v", 51, role="ctl")
    f.pill(282, 112, "z1", "ctl", mono=True)
    f.wire((282, 122), "v", 131, role="ctl")
    f.pill(282, 308, "z2", "ctl", mono=True)
    f.wire((282, 298), "v", 277, role="ctl")
    net = f.box(410, 62, 120, 106, "进位网络", "前缀树", role="gold")
    f.wire(gn.r, "h", 409, role="gold")
    f.wire(pn.r, "h", 409, role="gold")
    f.wire((350, 74), "v", 214, "h", 306, "v", 231, role="gold")
    f.dot(350, 74, "gold")
    f.pill(470, 28, "cin", "ctl", mono=True)
    f.wire((470, 38), "v", 61, role="ctl")
    sm = f.box(596, 200, 92, 44, "xor2", "8.76", role="comb", mono=True, size=13)
    f.wire((530, 115), "h", 560, "v", 211, "h", 595, role="gold")
    f.text(576, 170, "这一位\n的进位", 11.5, "t-gold", weight=600, anchor="start")
    f.wire(hn.r, "h", 560, "v", 233, "h", 595, role="data")
    f.text(440, 242, "半和", 12, "t-data", weight=600)
    y = f.box(744, 214, 92, 48, "a21oi", "5.00", role="mem", mono=True, size=13)
    f.wire((688, 222), "h", 743, role="data")
    f.pill(790, 180, "en", "ctl", mono=True)
    f.wire((790, 190), "v", 213, role="ctl")
    f.box(560, 304, 128, 44, "移位器", "一位约 44", role="io")
    f.wire((688, 326), "h", 716, "v", 250, "h", 743, role="data")
    f.wire((836, 238), "h", 858, role="data")
    f.text(866, 238, "y", 15, "f-ink", mono=True, weight=700)
    f.text(30, 350, "数字是每个单元的面积，µm²。蓝紫色的小标签是控制线，32 位共用。", 12, "f-ink2", anchor="start")
    return f


@fig("handgate_shift")
def shift():
    """移位器：七排同样的门。"""
    f = Fig(860, 350)
    rows = [("首", "左移时颠倒", "l、r", "comb"), ("16", "右移 16 位", "sh[4]", "comb"), ("8", "右移 8 位", "sh[3]", "comb"), ("4", "右移 4 位", "sh[2]", "comb"),
            ("2", "右移 2 位", "sh[1]", "comb"), ("1", "右移 1 位", "sh[0]", "comb"), ("尾", "左移时再颠倒", "l、r", "comb")]
    y = 34
    f.text(330, 14, "a[31:0]", 13, "f-ink", mono=True, weight=650)
    for k, (n, what, ctl, role) in enumerate(rows):
        f.box(150, y, 360, 30, f"32 个 o22ai_1：{what}" if n in ("首", "尾") else f"{32 - int(n)} 个 o22ai_1 + {n} 个 o21ai_1：{what}", role="comb", size=12.5, weight=600)
        f.wire((330, y - 12), "v", y - 1, role="data")
        f.pill(92, y + 15, ctl, "ctl", mono=True, size=11.5)
        f.wire((122, y + 15), "h", 149, role="ctl")
        f.text(526, y + 15, "低有效" if k % 2 == 0 else "高有效", 12, "t-data" if k % 2 == 0 else "f-ink2", weight=600, anchor="start")
        y += 42
    f.wire((330, y - 12), "v", y + 8, role="data")
    f.text(344, y + 4, "低有效的结果", 12, "t-data", weight=600, anchor="start")
    f.note(706, 90, "七级都反相，结果低有效，\n正好接在最后的 a21oi 上", "mem", size=12)
    f.note(706, 160, "右移时空出来的位置补同一个值，\n少一只输入脚，用 o21ai_1", "io", size=12)
    f.note(706, 236, "不移位时每级两根选择线都是 1：\n全部输出 0，操作数怎样变，\n里面的门也不翻", "gold", size=12)
    return f


@fig("handgate_tdm")
def tdm():
    """一列里先加谁：到达时间说了算。"""
    f = Fig(860, 268)
    f.text(24, 22, "同一列的七位，方块里是到达时间（ps）", 13, "f-ink2", weight=650, anchor="start")
    f.text(24, 60, "随手拿三位", 13, "t-hot", weight=700, anchor="start")
    f.text(24, 170, "每次拿最早的三位", 13, "t-mem", weight=700, anchor="start")

    def lane(y, first, groups, end, role):
        x = 158
        f.cells(x, y, first, cw=42, h=30, role="data", size=12.5)
        x += 42 * len(first) + 12
        for label, out in groups:
            f.box(x, y - 5, 94, 40, "全加器", label, role="comb", size=12)
            x += 104
        f.wire((x - 12, y + 15), "h", x + 14, role=role)
        f.text(x + 20, y + 15, end, 13, f"t-{role}", weight=700, anchor="start")
    lane(44, ["110", "110", "110", "110", "520", "700", "880"], [("700 880 110", ""), ("1430 520 110", ""), ("1980 110 110", "")], "2530 ps", "hot")
    lane(154, ["110", "110", "110", "110", "520", "700", "880"], [("110 110 110", ""), ("110 520 660", ""), ("700 880 1210", "")], "1760 ps", "mem")
    f.text(158, 106, "晚到的先进了加法器，后面每一个都跟着等它", 12.5, "f-ink2", anchor="start")
    f.text(158, 216, "晚到的留到最后，路上只经过一个加法器", 12.5, "f-ink2", anchor="start")
    f.text(24, 252, "全加器的和按 550 ps 算。送到左边一列的进位也跟着早到或晚到，所以差别会一列一列积累起来。", 12, "f-dim", anchor="start")
    return f


@fig("handgate_algebra")
def algebra():
    """从后往前，把全加器的两个输出换成三个输入。"""
    f = Fig(860, 214)
    f.box(40, 74, 110, 60, "fa_1", role="comb", mono=True)
    for k, n in enumerate(("A", "B", "CIN")):
        f.wire((58 + 36 * k, 44), "v", 73, role="data")
        f.text(58 + 36 * k, 32, n, 12.5, "f-ink", mono=True, weight=650)
    f.wire((70, 134), "v", 166, role="gold")
    f.wire((122, 134), "v", 166, role="data")
    f.text(66, 180, "COUT", 12.5, "t-gold", mono=True, weight=650)
    f.text(126, 180, "SUM", 12.5, "t-data", mono=True, weight=650)
    f.text(212, 60, "2 · COUT + SUM = A + B + CIN", 15, "f-ink", mono=True, weight=700, anchor="start")
    f.text(212, 86, "八种输入都成立，一次式，没有乘积项", 12.5, "f-ink2", anchor="start")
    f.text(212, 124, "… + 2⁹·COUT + 2⁸·SUM + …", 14, "f-ink", mono=True, anchor="start")
    f.wire((470, 124), "h", 540, role="mem")
    f.text(556, 124, "… + 2⁸·A + 2⁸·B + 2⁸·CIN + …", 14, "t-mem", mono=True, weight=650, anchor="start")
    f.text(212, 164, "从乘法器的结果往回换，九百个全加器换完，只剩输入 a、b 的乘积项。", 12.5, "f-ink2", anchor="start")
    f.text(212, 186, "进位接错一列，权就不是二比一，当场停下。", 12.5, "t-hot", weight=600, anchor="start")
    return f


@fig("handgate_pairs")
def pairs():
    """比较器的第一级：每位两个门再合并，和一口气吃进两位。"""
    f = Fig(860, 300)
    f.text(20, 20, "第一版：每位先算 g、p，再两位一合", 13.5, "t-hot", weight=700, anchor="start")
    f.text(460, 20, "第二版：第一级门就吃两位", 13.5, "t-mem", weight=700, anchor="start")
    f.line(438, 10, 438, 290, role="line", width=1.2, dash=True)
    for k, (y, n) in enumerate(((44, "高位"), (132, "低位"))):
        f.text(30, y + 32, n, 12.5, "f-ink2", weight=600, anchor="start")
        f.box(84, y, 92, 32, "nand2_1", role="comb", mono=True, size=12.5)
        f.box(84, y + 40, 92, 32, "nor2_1", role="comb", mono=True, size=12.5)
        f.wire((176, y + 16), "h", 214, role="gold", arrow=False)
        f.wire((176, y + 56), "h", 214, role="data", arrow=False)
        f.text(196, y + 6, "g", 12, "t-gold", mono=True, weight=650)
        f.text(196, y + 46, "p", 12, "t-data", mono=True, weight=650)
    f.box(262, 62, 92, 36, "o21ai_1", role="comb", mono=True, size=12.5)
    f.box(262, 158, 92, 36, "nor2_1", role="comb", mono=True, size=12.5)
    f.wire((214, 60), "h", 236, "v", 72, "h", 261, role="gold")
    f.wire((214, 148), "h", 226, "v", 90, "h", 261, role="gold")
    f.wire((214, 100), "h", 246, "v", 168, "h", 261, role="data")
    f.wire((246, 100), "v", 81, "h", 261, role="data")
    f.dot(246, 100, "data")
    f.wire((214, 188), "h", 261, role="data")
    f.wire((354, 80), "h", 392, role="gold")
    f.wire((354, 176), "h", 392, role="data")
    f.text(400, 80, "G", 13, "t-gold", mono=True, weight=700, anchor="start")
    f.text(400, 176, "P", 13, "t-data", mono=True, weight=700, anchor="start")
    f.note(216, 262, "两位 23.77 µm²，两级门", "hot", size=12.5)
    f.box(560, 66, 104, 40, "a22oi_1", "7.51", role="mem", mono=True, size=12.5)
    f.box(560, 158, 104, 40, "o22ai_1", "6.26", role="mem", mono=True, size=12.5)
    f.text(470, 86, "两位的 !a、b", 12, "f-ink2", anchor="start")
    f.wire((545, 86), "h", 559, role="data")
    f.text(470, 170, "错开一位的", 12, "f-ink2", anchor="start")
    f.text(470, 187, "两位 !a、b", 12, "f-ink2", anchor="start")
    f.wire((545, 178), "h", 559, role="data")
    f.wire((664, 86), "h", 712, role="gold")
    f.wire((664, 178), "h", 712, role="data")
    f.text(720, 86, "两位里有一位产生", 12.5, "t-gold", weight=600, anchor="start")
    f.text(720, 178, "两位都传播", 12.5, "t-data", weight=600, anchor="start")
    f.note(650, 262, "两位 13.76 µm²，一级门", "mem", size=12.5)
    return f
