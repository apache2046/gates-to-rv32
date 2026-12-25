"""第 fpga 章（FPGA 里有什么）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("fpga_flow")
def flow():
    f = Fig(860, 316)
    y, h = 40, 58
    sv = f.box(10, y, 104, h, "源代码", "*.sv", role="data", size=14)
    syn = f.box(156, y, 112, h, "综合", "Yosys", role="comb", size=14)
    net = f.box(310, y, 104, h, "网表", "LUT、触发器…", role="data", size=14)
    pnr = f.box(456, y, 118, h, "布局布线", "nextpnr", role="comb", size=14)
    asc = f.box(616, y, 96, h, "打包", "ecppack…", role="comb", size=14)
    brd = f.box(754, y, 96, h, "芯片", "上电就是它", role="hot", size=14)
    for a, b in ((sv, syn), (syn, net), (net, pnr), (pnr, asc), (asc, brd)):
        f.wire(a.r, "h", b.x, role="data")
    f.text((asc.x2 + brd.x) / 2, y + 12, "位流", 11.5, "t-data", weight=650)
    cst = f.box(456, 158, 118, 46, "约束文件", "引脚、时钟", role="gold", size=13)
    f.wire(cst.t, "v", pnr.y2, role="gold")
    rep = f.box(616, 158, 96, 46, "报告", "最高频率", role="io", size=13)
    f.wire((pnr.x2 - 18, pnr.y2), "v", 130, "h", rep.cx, "v", rep.y, role="io")
    s1 = f.box(10, 158, 104, 46, "RTL 仿真", "快，天天跑", role="mem", size=13)
    f.wire(sv.b, "v", s1.y, role="mem")
    s2 = f.box(310, 158, 104, 46, "门级仿真", "慢，偶尔跑", role="mem", size=13)
    f.wire(net.b, "v", s2.y, role="mem")
    f.brace(10, 414, 236, "这一章：代码变成哪些单元", up=False, role="comb", size=13)
    f.brace(456, 574, 236, "下一章：摆在哪里、多快", up=False, role="comb", size=13)
    f.brace(616, 850, 236, "再下一章：接到板子上", up=False, role="hot", size=13)
    f.text(430, 298, "同一份源代码，同一个测试台：仿真的和下载的是同一样东西", 12.5, "f-ink2")
    return f


@fig("fpga_lut")
def lut():
    f = Fig(860, 380)
    init = "1111011001100110"                                      # 第 15 位在左
    f.text(20, 11, "16 个配置位：第 k 位 = 输入是 k 时的输出", 13, "f-ink", weight=700, anchor="start")
    x0, cw = 20, 25
    sel = 0b1001                                                   # a b c d = 1 0 0 1
    for i in range(16):
        k = i
        bit = init[15 - k]
        yy = 44 + i * 20
        role = "hot" if k == sel else "gold" if bit == "1" else "io"
        f.rect(x0 + 96, yy, 26, 18, f"f-{role}", 3, 'stroke-width="1.2"')
        f.text(x0 + 109, yy + 9, bit, 12, "f-ink", mono=True, weight=700)
        f.text(x0 + 84, yy + 9, f"{k >> 3 & 1} {k >> 2 & 1} {k >> 1 & 1} {k & 1}", 12, "f-ink" if k == sel else "f-ink2", mono=True, anchor="end", weight=700 if k == sel else None)
    f.text(x0 + 50, 374, "a b c d", 12, "f-ink2", mono=True, weight=700)
    # 四级 2 选 1
    lv = []
    prev = [(x0 + 122, 53 + i * 20) for i in range(16)]
    val = [int(init[15 - k]) for k in range(16)]
    sels = [sel & 1, sel >> 1 & 1, sel >> 2 & 1, sel >> 3 & 1]
    names = ["d", "c", "b", "a"]
    x = 206
    for s in range(4):
        cur, nv = [], []
        n = len(prev) // 2
        for j in range(n):
            y1, y2 = prev[2 * j][1], prev[2 * j + 1][1]
            cy = (y1 + y2) / 2
            hh = max(24, (y2 - y1) * .72) if s else 26
            on = all((sel >> (b + 1)) == (sel >> (b + 1)) for b in range(1)) and (sel >> (s + 1)) == j
            m = f.mux(x, cy - hh / 2, h=hh, w=18, n=2, role="hot" if on else "ctl")
            pick = 2 * j + sels[s]
            for t, src in enumerate((2 * j, 2 * j + 1)):
                sx, sy = prev[src]
                hot = on and src == pick
                f.wire((sx, sy), "h", x - 14 - s * 2, "v", m["i"][t][1], "h", x, role="hot" if hot else "io", arrow=False, width=2.6 if hot else 1.0, radius=3)
            cur.append(m["o"])
            nv.append(val[2 * j + sels[s]])
        lv.append(x)
        f.text(x + 9, 33, names[s], 13, "t-ctl", mono=True, weight=700)
        f.text(x + 9, 374, f"{names[s]} = {sels[s]}", 12, "t-hot", mono=True, weight=700)
        prev, val = cur, nv
        x += 84
    o = prev[0]
    f.wire(o, "h", o[0] + 46, role="hot", width=2.6)
    f.text(o[0] + 54, o[1], "y = 1", 14, "t-hot", mono=True, weight=700, anchor="start")
    f.note(716, 78, "y = (a & b) | (c ^ d)\n把 16 种输入各算一次，\n答案抄进 16 个配置位：\n1111 0110 0110 0110\n= 16'hf666", role="gold", size=12.5)
    f.note(716, 300, "换一个函数，\n只要换这 16 位。\n电路一根线也不动，\n快慢也不变。", role="comb", size=12.5)
    return f


@fig("fpga_cell")
def cell():
    f = Fig(860, 300)
    f.group(196, 24, 560, 236, "一个逻辑单元", role="comb")
    for i in range(4):
        m = f.mux(230, 44 + i * 52, h=42, w=22, n=3)
        for p in m["i"]:
            f.wire((204, p[1]), "h", 230, role="data", arrow=False, width=1.1)
        f.wire(m["o"], "h", 330, role="data")
        f.text(292, m["o"][1] - 10, f"in[{i}]", 11.5, "t-data", mono=True, weight=650)
    f.rect(176, 36, 16, 212, "f-data", 4, 'stroke-width="1.3"')
    f.text(110, 118, "32 根线", 13.5, "f-ink", weight=700)
    f.text(110, 140, "16 个单元的输出", 12, "f-ink2")
    f.text(110, 158, "8 个输入脚", 12, "f-ink2")
    f.text(110, 176, "8 个恒为 0", 12, "f-ink2")
    t = f.box(330, 58, 120, 180, "真值表", "16 格", role="gold", size=14)
    r = f.reg(506, 178, 64, 52, "触发器", size=13)
    f.wire((t.x2, 100), "h", 640, role="data")
    f.wire((480, 100), "v", 204, "h", r.x, role="data")
    f.dot(480, 100, "data")
    m = f.mux(640, 84, h=140, w=26, n=2, labels=["0", "1"])
    f.wire(r.r, "h", 604, "v", m["i"][1][1], "h", 640, role="data")
    f.wire(m["o"], "h", 806, role="data")
    f.text(812, m["o"][1], "out", 13, "f-ink", mono=True, weight=700, anchor="start")
    for x, y, s in ((390, 212, "16 位"), (653, 240, "1 位"), (258, 252, "4 × 5 位")):
        f.pill(x, y, s, role="gold", size=11.5)
    f.text(476, 284, "金色的 37 位就是配置：16 位说“算什么”，1 位说“要不要寄存”，20 位说“输入接谁”", 12.5, "f-ink2")
    return f


@fig("fpga_mini")
def mini():
    f = Fig(860, 300)
    f.group(120, 20, 620, 226, "mini_fpga：16 个逻辑单元", role="comb")
    boxes = []
    for i in range(16):
        x, y = 150 + (i % 8) * 72, 48 + (i // 8) * 96
        boxes.append(f.box(x, y, 60, 46, f"单元 {i}", role="comb", size=12))
    f.rect(140, 106, 584, 14, "f-data", 5, 'stroke-width="1.2"')
    f.text(432, 113, "32 根线，谁都够得着", 11.5, "t-data", weight=700)
    for i, b in enumerate(boxes):
        if i < 8:
            f.wire((b.cx - 12, 106), "v", b.y2, role="data", width=1.1)
            f.wire((b.cx + 12, b.y2), "v", 106, role="data", width=1.1)
        else:
            f.wire((b.cx - 12, 120), "v", b.y, role="data", width=1.1)
            f.wire((b.cx + 12, b.y), "v", 120, role="data", width=1.1)
    f.wire((28, 113), "h", 140, role="data", bus=True)
    f.text(64, 98, "pin_in", 12.5, "f-ink", mono=True, weight=700)
    f.wire((724, 113), "h", 826, role="data", bus=True)
    f.text(790, 98, "pin_out", 12.5, "f-ink", mono=True, weight=700)
    f.wire((28, 218), "h", 734, role="gold", width=2.4)
    f.text(64, 204, "cfg_in", 12.5, "f-ink", mono=True, weight=700)
    f.text(432, 232, "632 个配置位串成一条长长的移位寄存器：位流从这里一位一位流进去", 12, "t-gold", weight=650)
    f.text(430, 278, "装配置的时候所有单元都被按住；cfg_en 落下的那个周期起，它就是你的电路", 12.5, "f-ink2")
    return f


@fig("fpga_merge")
def merge():
    f = Fig(860, 250)
    for x0, t in ((10, "代码里写的"), (470, "综合器给的")):
        f.text(x0 + 190, 16, t, 13.5, "f-ink", weight=700)
    m = f.box(96, 46, 130, 78, "存储器", "异步读", role="mem", size=14)
    r = f.reg(290, 56, 62, 58, "触发器", "32 只", size=13)
    f.text(14, 85, "raddr", 12.5, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((60, 85), "h", m.x, role="data", bus=True)
    f.wire(m.r, "h", r.x, role="data", bus=True)
    f.wire(r.r, "h", 398, role="data", bus=True)
    f.text(404, 85, "q", 12.5, "f-ink", mono=True, weight=700, anchor="start")
    g = f.group(566, 32, 214, 104, "DP16KD：块 RAM", role="mem")
    m2 = f.box(582, 56, 104, 60, "存储阵列", role="mem", size=13.5)
    r2 = f.reg(712, 60, 54, 52, "输出\n寄存", size=12)
    f.wire((516, 86), "h", m2.x, role="data", bus=True)
    f.text(470, 86, "raddr", 12.5, "f-ink", mono=True, weight=700, anchor="start")
    f.wire(m2.r, "h", r2.x, role="data", bus=True)
    f.wire(r2.r, "h", 826, role="data", bus=True)
    f.text(832, 86, "q", 12.5, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((430, 85), "h", 456, role="hot", width=2.6)
    f.text(190, 156, "块 RAM 只会同步读。单看存储器，对不上", 12.5, "f-ink2")
    f.text(672, 156, "把后面那排触发器并进来，就对上了", 12.5, "f-ink2")
    f.note(430, 206, "五级流水线的取指和装入，读出来的数正好马上进流水线寄存器，所以天生合块 RAM 的胃口；\n单周期处理器要当拍用读出来的指令，存储器后面没有触发器，只能用几千个查找表去拼", role="gold", size=12.5)
    return f


@fig("fpga_fir")
def fir():
    f = Fig(912, 318)
    hot, thin = {"role": "hot", "width": 2.4}, {"role": "data", "width": 1.4}
    for x, name, path in ((8, "直接型", "乘一次，再把全部乘积加完"), (306, "加法树", "每一段只乘一次，或者只加一次"), (604, "转置型", "乘一次，加一次")):
        f.text(x + 146, 14, name, 14.5, "f-ink", weight=700)
        f.text(x + 146, 36, path, 12.5, "t-hot", weight=650)

    def queue(x):
        """样本排成一队，每个后面引出一根线，往下到自己的乘法器。返回四根线的位置"""
        f.text(x + 6, 76, "x", 13, "f-ink", mono=True, weight=700)
        at, prev = [], x + 14
        for k in range(4):
            r = f.reg(x + 30 + 62 * k, 60, 34, 32, f"d{k}", size=12, mono=True)
            f.wire((prev, 76), "h", r.x, **thin)
            to = r.x2 + 13
            f.wire((r.x2, 76), "h", to, "v", 101, **(thin if k else hot))
            if k < 3:
                f.dot(to, 76, "data" if k else "hot", 2.8)
            f.adder(to, 112, 11, "×")
            f.text(to - 21, 112, f"c{k}", 11.5, "t-gold", mono=True, weight=700)
            at.append(to)
            prev = to
        return at

    # 直接型：一条横着的加法链
    at = queue(8)
    f.wire((at[0], 123), "v", 164, "h", at[1] - 11, **hot)
    for k in (1, 2, 3):
        f.wire((at[k], 123), "v", 153, **thin)
        f.adder(at[k], 164, 11)
        if k < 3:
            f.wire((at[k] + 11, 164), "h", at[k + 1] - 11, **hot)
    f.wire((at[3], 175), "v", 200, **hot)
    f.reg(at[3] - 17, 200, 34, 30, "y", size=12.5, mono=True)
    # 加法树：每一层后面一排寄存器
    at = queue(306)
    for k in range(4):
        f.wire((at[k], 123), "v", 136, **(thin if k else hot))
        f.reg(at[k] - 13, 136, 26, 20)
    mid = [(at[0] + at[1]) / 2, (at[2] + at[3]) / 2]
    for m, (a, b) in zip(mid, ((at[0], at[1]), (at[2], at[3]))):
        f.wire((a, 156), "v", 184, "h", m - 11, **thin)
        f.wire((b, 156), "v", 184, "h", m + 11, **thin)
        f.adder(m, 184, 11)
        f.wire((m, 195), "v", 208, **thin)
        f.reg(m - 13, 208, 26, 20)
    c = sum(mid) / 2
    f.wire((mid[0], 228), "v", 254, "h", c - 11, **thin)
    f.wire((mid[1], 228), "v", 254, "h", c + 11, **thin)
    f.adder(c, 254, 11)
    f.wire((c, 265), "v", 280, **thin)
    f.reg(c - 17, 280, 34, 30, "y", size=12.5, mono=True)
    # 转置型：样本同时到四个乘法器，往前走的是和
    x = 604
    f.text(x + 6, 76, "x", 13, "f-ink", mono=True, weight=700)
    r = f.reg(x + 22, 60, 34, 32, "x", size=12, mono=True)
    f.wire((x + 14, 76), "h", r.x, **thin)
    at = [x + 82 + 58 * j for j in range(4)]
    f.wire((r.x2, 76), "h", at[3], "v", 101, **hot)
    for j in range(4):
        if j < 3:
            f.dot(at[j], 76, "hot", 2.8)
            f.wire((at[j], 76), "v", 101, **thin)
        f.adder(at[j], 112, 11, "×")
        f.text(at[j] - 21, 112, f"c{3 - j}", 11.5, "t-gold", mono=True, weight=700)
        if j == 0:
            f.wire((at[0], 123), "v", 164, "h", at[0] + 16, **thin)
        else:
            f.wire((at[j], 123), "v", 153, **(hot if j == 3 else thin))
            f.adder(at[j], 164, 11)
            f.wire((at[j] + 11, 164), "h", at[j] + 17, arrow=False, **(hot if j == 3 else thin))
        s = f.reg(at[j] + (16 if j == 0 else 17), 149, 24, 30)
        if j < 3:
            f.wire((s.x2, 164), "h", at[j + 1] - 11, arrow=False, **thin)
    f.text(s.cx, 196, "y", 13, "f-ink", mono=True, weight=700)
    f.text(x + 168, 226, "寄存器里是没有加完的和，", 12, "f-ink2")
    f.text(x + 168, 244, "往出口走，一路添上自己的一份", 12, "f-ink2")
    return f
