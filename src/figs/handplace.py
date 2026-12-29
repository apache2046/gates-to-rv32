"""“手工布局布线”的手绘图。带数字的图由 src/gens/handplace.py 从运行结果画。"""
from figlib import Fig
from reg import fig


@fig("handplace_bit")
def bit():
    """一位存储：两个与或非门互相咬住。"""
    f = Fig(860, 300)
    f.text(236, 18, "两个 a21oi_1 互相咬住：4 + 4 格", 14, "f-ink", weight=700)

    def aoi(x, y, name, role):
        """与或非门：左边一个与，右边一个或非。"""
        f.raw(f'<path d="M{x},{y} h26 a21,21 0 0 1 0,42 h-26 Z" class="f-{role}" stroke-width="1.6"/>')
        f.raw(f'<path d="M{x + 62},{y + 4} q14,29 0,58 q38,0 52,-29 q-14,-29 -52,-29 Z" class="f-{role}" stroke-width="1.6"/>')
        f.raw(f'<circle cx="{x + 119}" cy="{y + 33}" r="4.5" class="f-{role}" stroke-width="1.6"/>')
        f.wire((x + 47, y + 21), "h", x + 67, arrow=False)
        f.text(x + 23, y + 21, "与", 12, "f-ink")
        f.text(x + 86, y + 33, "或非", 12, "f-ink")
        f.text(x + 128, y + 16, name, 15, f"t-{role}", weight=700, anchor="start", mono=True)
        return (x + 124, y + 33), (x + 66, y + 52)
    n_out, n_fb = aoi(150, 46, "n", "comb")
    q_out, q_fb = aoi(150, 176, "q", "seq")
    f.text(52, 56, "d", 14, "f-ink", mono=True, weight=700, anchor="end")
    f.wire((60, 56), "h", 150, arrow=False, role="data")
    f.text(52, 208, "dn", 14, "f-ink", mono=True, weight=700, anchor="end")
    f.wire((60, 208), "h", 150, arrow=False, role="data")
    f.text(52, 132, "g", 14, "t-hot", mono=True, weight=700, anchor="end")
    f.wire((60, 132), "h", 112, "v", 80, "h", 150, arrow=False, role="hot", radius=5)
    f.wire((112, 132), "v", 186, "h", 150, arrow=False, role="hot", radius=5)
    f.dot(112, 132, "hot")
    f.wire(n_out, "h", 330, "v", 128, "h", 207, "v", q_fb[1], "h", q_fb[0], arrow=False, role="comb", radius=6)
    f.wire(q_out, "h", 350, "v", 150, "h", 200, "v", n_fb[1], "h", n_fb[0], arrow=False, role="seq", radius=6)
    f.wire((330, n_out[1]), "h", 402, role="comb")
    f.dot(330, n_out[1], "comb")
    f.text(410, n_out[1], "两个读口", 12.5, "f-ink", anchor="start")
    f.text(236, 262, "dn 是 d 的反相，32 位各一根，所有的字共用", 12.5, "f-ink2")
    f.text(236, 284, "g 是这个字的写脉冲", 12.5, "f-ink2")
    # 右：三种情形
    x = 530
    f.text(x, 18, "三种情形", 14, "f-ink", weight=700, anchor="start")
    rows = [("g = 1，d = 1", "上面的与门出 1，n 被压到 0\n下面两个输入都是 0，q 升到 1"), ("g = 1，d = 0", "下面的与门出 1，q 被压到 0\n上面两个输入都是 0，n 升到 1"), ("g = 0", "与门都出 0，剩下两个首尾相接的反相器\n互相撑住，d 怎样动都不管")]
    for k, (a, b) in enumerate(rows):
        y = 44 + 80 * k
        f.box(x, y, 310, 66, "", role=("comb", "seq", "mem")[k], rx=7)
        f.text(x + 14, y + 17, a, 13, "f-ink", weight=700, anchor="start", mono=False)
        f.text(x + 14, y + 44, b, 12, "f-ink2", anchor="start")
    return f


@fig("handplace_phase")
def phase():
    """为什么在 clk 为低的时候写。"""
    f = Fig(860, 274)
    x0, w = 120, 640
    rise, fall, end = x0 + 20, x0 + 20 + 290, x0 + 20 + 580
    f.text(18, 40, "clk", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.raw(f'<path d="M{x0},52 H{rise} V28 H{fall} V52 H{end} V28 H{x0 + w}" class="b-none s-ink" stroke-width="2"/>')
    f.text(18, 88, "we waddr", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.text(18, 104, "wdata", 13, "f-ink", mono=True, weight=700, anchor="start")
    a = rise + 58
    f.raw(f'<path d="M{x0},84 H{a - 14} L{a},108 H{end + 44} L{end + 58},84 M{x0},108 H{a - 14} L{a},84 H{end + 44} L{end + 58},108" class="b-none s-data" stroke-width="2"/>')
    f.text((a + end) / 2 + 20, 96, "这个周期要写什么，一直不动", 12.5, "t-data", weight=600)
    f.text(18, 150, "写脉冲 g", 13, "t-hot", weight=700, anchor="start")
    f.raw(f'<path d="M{x0},162 H{fall + 34} l8,-24 H{end + 16} l8,24 H{x0 + w}" class="b-none s-hot" stroke-width="2.2"/>')
    f.text((fall + end) / 2 + 20, 150, "锁存器开着", 12.5, "t-hot", weight=650)
    f.text(18, 202, "rdata", 13, "f-ink", mono=True, weight=700, anchor="start")
    b = fall + 150
    f.raw(f'<path d="M{x0},190 H{b - 12} L{b},214 H{x0 + w} M{x0},214 H{b - 12} L{b},190 H{x0 + w}" class="b-none s-mem" stroke-width="2"/>')
    f.text(b + 74, 202, "已经是新值", 12.5, "t-mem", weight=650)
    f.text((x0 + b) / 2, 202, "旧值", 12.5, "f-ink2")
    f.line(fall, 60, fall, 222, role="io", dash=True, width=1)
    f.line(end, 60, end, 222, role="io", dash=True, width=1)
    f.brace(rise, fall, 236, "前半段：译码，脉冲还关着", up=False, role="ctl")
    f.brace(fall, end, 236, "后半段：写，并且读出来", up=False, role="hot")
    return f


@fig("handplace_rows")
def rows():
    """一个字一行：两行、四位，加中间的合并门。"""
    f = Fig(860, 330)
    x0, S, y0, H = 112, 12.2, 74, 78
    f.text(x0, 16, "从真的坐标里剪出来的两行、四位：每格 0.46 µm", 13, "f-ink", weight=650, anchor="start")
    for r, (w, p) in enumerate(((11, 2), (10, 1))):
        y = y0 + r * (H + 4)
        f.text(x0 - 14, y + H / 2 - 9, f"x{w}", 14, "f-ink", weight=700, anchor="end", mono=True)
        f.text(x0 - 14, y + H / 2 + 11, "这一行", 11.5, "f-ink2", anchor="end")
        f.box(x0, y, S, H, "", role="io", rx=1)
        for j in range(4):
            at = x0 + (1 + 13 * j + (5 if j >= 2 else 0)) * S
            for k, (name, n, role) in enumerate((("q", 4, "seq"), ("n", 4, "comb"), (f"口 {p}", 5, "ctl"))):
                f.box(at + (0, 4, 8)[k] * S, y, n * S - 1, H, name, role=role, rx=3, size=13)
        f.box(x0 + 27 * S, y, 5 * S - 1, H, "合", role="gold", rx=3, size=13)
    for j in range(4):
        at = x0 + (1 + 13 * j + (5 if j >= 2 else 0)) * S
        f.brace(at + 2, at + 13 * S - 3, y0 - 8, f"第 {31 - j} 位", up=True, role="io", size=12)
    top, low = y0 - 2, y0 + 2 * H + 6
    for j in range(4):                                                # 竖线：数据
        at = x0 + (1 + 13 * j + (5 if j >= 2 else 0)) * S
        for dx in (1.1, 6.9):
            f.line(at + dx * S, top, at + dx * S, low + 22, role="data", width=2.2)
    for r in range(2):                                                # 横线：写脉冲、两根选择线
        y = y0 + r * (H + 4)
        for k, (dy, role) in enumerate(((12, "hot"), (H - 24, "ctl"), (H - 12, "ctl"))):
            f.line(x0 - 4, y + dy, x0 + 59 * S, y + dy, role=role, width=2)
    y = low + 44
    for k, (role, t) in enumerate((("hot", "写脉冲：每个字一根，横着"), ("ctl", "选择线：每行两根，横着"), ("data", "数据和反相数据：每位各一根，竖着"))):
        x = x0 + (0, 200, 385)[k]
        f.line(x, y, x + 24, y, role=role, width=2.4)
        f.text(x + 32, y, t, 12.5, "f-ink", anchor="start")
    f.text(x0, y + 28, "“口 1”“口 2”是两个读口的第一级，管上下两行的两个字；“合”把八个字的四个结果并成一根；最左边那一窄条是阱接触", 12, "f-ink2", anchor="start")
    return f


@fig("handplace_race")
def race():
    """写脉冲结束和新数据到来的赛跑。"""
    f = Fig(860, 220)
    f.text(20, 22, "同一个上升沿，两条路赛跑", 14, "f-ink", weight=700, anchor="start")
    ck = f.pill(66, 110, "clk 升起", role="ctl", size=12.5)
    a = f.box(210, 52, 210, 44, "两级门，再推一整行", "写脉冲关掉", role="hot", size=12.5)
    b1 = f.box(210, 126, 104, 44, "MEM/WB", "触发器", role="seq", size=12.5)
    b2 = f.box(346, 126, 140, 44, "反相器，长线", "新的写数据", role="data", size=12.5)
    c = f.box(612, 76, 170, 70, "存储门", "脉冲先关，才算守住", role="mem", size=13)
    f.wire((ck.x2, 110), "h", 160, "v", a.cy, "h", a.x, role="hot")
    f.wire((160, 110), "v", b1.cy, "h", b1.x, role="seq")
    f.wire(b1.r, "h", b2.x, role="data")
    f.wire(a.r, "h", 560, "v", 98, "h", c.x, role="hot")
    f.wire(b2.r, "h", 560, "v", 126, "h", c.x, role="data")
    f.text(515, 62, "要先到", 12, "t-hot", weight=650)
    f.text(524, 166, "要后到", 12, "t-data", weight=650)
    f.text(430, 204, "式子里没有周期：时钟放慢也救不了。时钟晚到寄存器堆多少，富余就少多少", 12.5, "f-ink2")
    return f
