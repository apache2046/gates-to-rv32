"""可测性设计（dft）一章的手绘图。"""
from figlib import Fig
from reg import fig


@fig("dft_two_jobs")
def two_jobs():
    f = Fig(840, 292)
    f.group(14, 24, 372, 206, "验证：只做一次", role="comb")
    a = f.box(36, 76, 128, 66, "规格", "想要什么", role="io")
    b = f.box(236, 76, 128, 66, "设计", "RTL、网表", role="comb")
    f.wire(a.r, "h", b.x - 3, both=True, role="comb", width=2)
    f.text(200, 92, "一样吗？", 12.5, "t-comb", weight=700)
    f.text(200, 178, "找的是人犯的错：想漏了、写错了", 12.5, "f-ink")
    f.text(200, 202, "仿真、断言、形式验证，流片之前做完", 12, "f-ink2")
    f.group(454, 24, 372, 206, "测试：每一颗都要做", role="mem")
    c = f.box(476, 76, 112, 66, "设计", "认为是对的", role="comb")
    for i in range(12):
        x, y = 682 + i % 4 * 32, 66 + i // 4 * 32
        f.rect(x, y, 26, 26, "f-hot" if i == 6 else "f-mem", 4, 'stroke-width="1.3"')
        f.text(x + 13, y + 13, "×" if i == 6 else "✓", 13, "t-hot" if i == 6 else "t-mem", weight=700)
    f.wire(c.r, "h", 676, both=True, role="mem", width=2)
    f.text(632, 92, "一样吗？", 12.5, "t-mem", weight=700)
    f.text(640, 178, "找的是制造的毛病：短路、断线、灰尘", 12.5, "f-ink")
    f.text(640, 202, "一颗一颗地测，在测试机上多待一会儿都是钱", 12, "f-ink2")
    f.wire((388, 127), "h", 451, role="gold", width=2.4)
    f.text(420, 109, "流片", 12.5, "t-gold", weight=700)
    f.text(420, 262, "验证说的是“图纸对不对”，测试说的是“这一颗有没有照图纸做好”。图纸全对，芯片照样会坏。", 13, "f-ink2")
    return f


@fig("dft_defects")
def defects():
    f = Fig(840, 232)
    cols = [(150, "两根线被碰到一起", "一粒灰挡住了光，或者一点多余的金属", "和地短路：固定为 0；和电源短路：固定为 1"),
            (420, "一根线断了", "金属太薄，或者被腐蚀了一段", "后面的输入悬空，多半停在某个值上"),
            (690, "两层之间没接通", "通孔里没有填满金属", "和断线一样，只是断在竖直方向")]
    for x, head, why, then in cols:
        f.rect(x - 122, 14, 244, 128, "f-paper", 10)
        f.text(x, 166, head, 14, "f-ink", weight=700)
        f.text(x, 190, why, 11.8, "f-ink2")
        f.text(x, 214, then, 11.8, "t-hot", weight=600)
    # 短路：两条平行线，中间一团金属
    for y in (48, 104):
        f.rect(46, y - 9, 208, 18, "f-comb", 3, 'stroke-width="1.2"')
    f.raw('<path d="M132,54 C118,64 126,92 138,98 C152,106 172,94 166,78 C176,66 158,50 146,54 Z" class="f-hot" stroke-width="1.6"/>')
    f.text(76, 48, "信号", 11, "f-ink")
    f.text(76, 104, "地线", 11, "f-ink")
    # 断线
    f.rect(316, 67, 84, 18, "f-comb", 3, 'stroke-width="1.2"')
    f.rect(436, 67, 88, 18, "f-comb", 3, 'stroke-width="1.2"')
    f.raw('<path d="M400,67 l6,6 l-6,6 l6,6 M436,67 l-6,6 l6,6 l-6,6" class="b-none s-hot" stroke-width="2"/>')
    f.text(418, 48, "断口", 11.5, "t-hot", weight=700)
    # 通孔
    f.rect(586, 38, 124, 18, "f-comb", 3, 'stroke-width="1.2"')
    f.rect(670, 104, 124, 18, "f-ctl", 3, 'stroke-width="1.2"')
    f.rect(680, 56, 22, 48, "f-paper", 2, 'stroke-width="1.6" stroke-dasharray="4 3" style="stroke:var(--hot)"')
    f.rect(680, 88, 22, 16, "f-ctl", 1, 'stroke-width="1"')
    f.text(640, 47, "上层金属", 11, "f-ink")
    f.text(748, 113, "下层金属", 11, "f-ink")
    f.text(738, 78, "没填满", 11.5, "t-hot", weight=700)
    return f


def _mux(f, x0=0, y0=0, names=True, role="data"):
    """四个门的 mux2；返回各条线的坐标，后面的图共用。"""
    inv = f.gate("not", x0 + 196, y0 + 88, s=0.8)
    a1 = f.gate("and", x0 + 330, y0 + 40)
    a2 = f.gate("and", x0 + 330, y0 + 170)
    orr = f.gate("or", x0 + 470, y0 + 105)
    ya, ysel, yb = a1["a"][1], inv["a"][1], a2["b"][1]
    f.wire((x0 + 60, ya), "h", a1["a"][0], role=role, arrow=False)
    f.wire((x0 + 60, ysel), "h", inv["a"][0], role=role, arrow=False)
    f.dot(x0 + 150, ysel, role)
    f.wire((x0 + 150, ysel), "v", a2["a"][1], "h", a2["a"][0], role=role, arrow=False)
    f.wire(inv["o"], "h", x0 + 286, "v", a1["b"][1], "h", a1["b"][0], role=role, arrow=False)
    f.wire((x0 + 60, yb), "h", a2["b"][0], role=role, arrow=False)
    f.wire(a1["o"], "h", x0 + 430, "v", orr["a"][1], "h", orr["a"][0], role=role, arrow=False)
    f.wire(a2["o"], "h", x0 + 430, "v", orr["b"][1], "h", orr["b"][0], role=role, arrow=False)
    f.wire(orr["o"], "h", x0 + 590, role=role)
    if names:
        for nm, y in (("a", ya), ("sel", ysel), ("b", yb)):
            f.text(x0 + 50, y, nm, 14, "f-ink", weight=700, mono=True, anchor="end")
        f.text(x0 + 602, orr["o"][1], "y", 14, "f-ink", weight=700, mono=True, anchor="start")
    return {"a": (x0 + 100, ya), "sel": (x0 + 100, ysel), "sn": (x0 + 173, ysel), "su": (x0 + 240, a2["a"][1]), "b": (x0 + 100, yb),
            "n": (x0 + 262, ysel), "t": (x0 + 403, a1["o"][1]), "u": (x0 + 403, a2["o"][1]), "y": (x0 + 548, orr["o"][1])}


@fig("dft_places")
def places():
    f = Fig(840, 262)
    p = _mux(f, 20, 8)
    for i, k in enumerate(["a", "b", "sel", "sn", "su", "n", "t", "u", "y"]):
        x, y = p[k]
        f.badge(x, y, str(i + 1), role="hot", r=10)
    f.text(656, 34, "九处可能坏的地方", 14, "f-ink", weight=700, anchor="start")
    for i, s in enumerate(["① a　② b　③ sel 整根线", "④ sel 通到非门的那一段", "⑤ sel 通到下面与门的那一段", "⑥ n　⑦ t　⑧ u　⑨ y"]):
        f.text(656, 62 + i * 25, s, 12.5, "f-ink2", anchor="start")
    f.text(656, 176, "每处两种坏法，", 13, "f-ink", anchor="start", weight=650)
    f.text(656, 198, "一共 18 个故障", 13, "t-hot", anchor="start", weight=700)
    f.text(330, 246, "③ 坏了，两个分支一起坏；④ 坏了，⑤ 还是好的：所以分支要另外算", 12.5, "f-ink2")
    return f


@fig("dft_one_fault")
def one_fault():
    f = Fig(840, 286)
    p = _mux(f, 20, 16)
    vals = {"a": ("0", "0"), "sel": ("1", "1"), "b": ("1", "1"), "n": ("0", "0"), "t": ("0", "0"), "u": ("1", "0"), "y": ("1", "0")}
    for k, (g, b) in vals.items():
        x, y = p[k]
        if g == b:
            f.pill(x, y - 17, g, role="io", mono=True)
        else:
            f.pill(x + (2 if k == "u" else 6), y - 17, f"{g}→{b}", role="hot", mono=True)
    x, y = p["u"]
    f.raw(f'<path d="M{x - 7},{y - 7} l14,14 M{x + 7},{y - 7} l-14,14" class="b-none s-hot" stroke-width="3"/>')
    f.text(x + 4, y + 26, "固定为 0", 12.5, "t-hot", weight=700)
    f.text(656, 46, "a = 0，b = 1，sel = 1", 13.5, "f-ink", weight=700, anchor="start")
    for i, (s, r) in enumerate([("好的：y = 1", "t-mem"), ("坏的：y = 0", "t-hot")]):
        f.text(656, 76 + i * 24, s, 13, r, weight=700, anchor="start")
    f.text(656, 136, "输出不一样，这组输入", 12.5, "f-ink2", anchor="start")
    f.text(656, 156, "测得出 u 固定为 0", 12.5, "f-ink2", anchor="start")
    f.text(330, 268, "“1→0”读作：好的芯片上是 1，坏的这颗上是 0", 12.5, "f-ink2")
    return f


@fig("dft_bitpar")
def bitpar():
    f = Fig(840, 318)
    rows = [("a", "00001111", "io"), ("b", "00110011", "io"), ("sel", "01010101", "io"), ("n", "10101010", "comb"), ("t", "00001010", "comb"), ("u", "00010001", "comb"), ("y", "00011011", "comb")]
    f.text(98, 24, "线", 12.5, "f-ink2", weight=650, anchor="end")
    f.text(262, 24, "第 1 – 8 组输入", 12.5, "f-ink2", weight=650)
    for i, (nm, bits, role) in enumerate(rows):
        y = 42 + i * 34
        f.text(98, y + 13, nm, 14, "f-ink", weight=700, mono=True, anchor="end")
        f.cells(118, y, [(b, "data" if b == "1" else "io") for b in bits], cw=36, h=26, size=13)
    f.brace(118, 406, 286, "", up=False)
    f.text(262, 306, "一行就是一个整数，八组输入在同一个数里", 12.5, "f-ink2")
    f.text(452, 60, "一次一组", 14, "t-hot", weight=700, anchor="start")
    f.text(452, 84, "8 组输入 × 4 个门 = 算 32 次", 13, "f-ink", anchor="start")
    f.text(452, 128, "一次八组", 14, "t-mem", weight=700, anchor="start")
    for i, s in enumerate(["n = ~sel", "t = a & n", "u = b & sel", "y = t | u"]):
        f.text(462, 154 + i * 23, s, 13.5, "f-ink", anchor="start", mono=True, weight=600)
    f.text(610, 154, "4 次运算，8 组答案都有了", 13, "f-ink", anchor="start")
    f.text(610, 178, "Python 的整数多长都行：", 12.5, "f-ink2", anchor="start")
    f.text(610, 200, "一次 2048 组也是 4 次运算", 12.5, "f-ink2", anchor="start")
    f.text(452, 262, "坏的那一份再算一遍，和 y 异或，", 13, "f-ink", anchor="start")
    f.text(452, 284, "结果里的每个 1 就是一组测得出故障的输入", 13, "f-ink", anchor="start")
    return f


@fig("dft_three_steps")
def three_steps():
    f = Fig(840, 370)
    p = _mux(f, 20, 14)
    x, y = p["u"]
    f.raw(f'<path d="M{x - 7},{y - 7} l14,14 M{x + 7},{y - 7} l-14,14" class="b-none s-hot" stroke-width="3"/>')
    f.pill(x + 2, y - 18, "1→0", role="hot", mono=True)
    f.badge(x + 2, y + 24, "1", role="hot", r=11)
    f.pill(p["t"][0], p["t"][1] - 17, "0", role="ctl", mono=True)
    f.badge(p["t"][0], p["t"][1] + 22, "2", role="ctl", r=11)
    f.pill(p["y"][0] + 8, p["y"][1] - 17, "1→0", role="hot", mono=True)
    for k, v in (("b", "1"), ("sel", "1"), ("a", "任意")):
        f.pill(p[k][0], p[k][1] - 17, v, role="mem" if v == "1" else "io", mono=v == "1")
    f.badge(p["b"][0], p["b"][1] + 20, "3", role="mem", r=11)
    f.pill(p["n"][0], p["n"][1] - 17, "0", role="io", mono=True)
    steps = [("1", "激活", "让坏的地方在好芯片上是相反的值：", "u 固定为 0，就要让 u 本来是 1", "hot"),
             ("2", "传播", "给它一条路走到输出：或门的另一个", "输入要是 0，差别才穿得过去", "ctl"),
             ("3", "回推", "往回找输入：u = 1 要 b = 1、sel = 1；", "sel = 1 时 n = 0，t 自然是 0", "mem")]
    for i, (n, head, s1, s2, role) in enumerate(steps):
        x0 = 30 + i * 268
        f.box(x0, 268, 254, 86, "", role=role, rx=10)
        f.badge(x0 + 20, 288, n, role=role, r=11)
        f.text(x0 + 40, 288, head, 14, "f-ink", weight=700, anchor="start")
        f.text(x0 + 14, 314, s1, 11.8, "f-ink2", anchor="start")
        f.text(x0 + 14, 334, s2, 11.8, "f-ink2", anchor="start")
    f.text(656, 48, "目标：找一组输入，", 13, "f-ink", anchor="start", weight=650)
    f.text(656, 70, "测出 u 固定为 0", 13, "t-hot", anchor="start", weight=700)
    f.text(656, 112, "答案：b = 1，sel = 1", 13, "t-mem", anchor="start", weight=700)
    f.text(656, 134, "a 是 0 是 1 都行", 12.5, "f-ink2", anchor="start")
    return f


@fig("dft_sat")
def sat():
    f = Fig(840, 250)
    f.box(20, 96, 118, 60, "同一组输入", "由求解器来填", role="gold")
    g = f.box(222, 34, 210, 70, "好的电路", "每个门照真值表写成子句", role="mem")
    b = f.box(222, 146, 210, 70, "带着故障的电路", "坏的那根线写死成 0 或 1", role="hot")
    f.wire((138, 126), "h", 180, "v", g.cy, "h", g.x, role="gold")
    f.wire((138, 126), "h", 180, "v", b.cy, "h", b.x, role="gold")
    f.dot(180, 126, "gold")
    c = f.box(512, 92, 134, 66, "输出不一样", "至少有一个", role="ctl")
    f.wire(g.r, "h", 472, "v", 110, "h", c.x, role="mem")
    f.wire(b.r, "h", 472, "v", 140, "h", c.x, role="hot")
    f.wire(c.r, "h", 676, "v", 74, "h", 700, role="ctl")
    f.wire(c.r, "h", 676, "v", 176, "h", 700, role="ctl")
    f.text(706, 62, "sat", 14, "t-mem", weight=700, mono=True, anchor="start")
    f.text(706, 84, "填得出来：就是", 12.3, "f-ink2", anchor="start")
    f.text(706, 102, "一组测试向量", 12.3, "f-ink2", anchor="start")
    f.text(706, 164, "unsat", 14, "t-hot", weight=700, mono=True, anchor="start")
    f.text(706, 186, "证明填不出来：", 12.3, "f-ink2", anchor="start")
    f.text(706, 204, "谁也测不出它", 12.3, "f-ink2", anchor="start")
    return f


@fig("dft_scancell")
def scancell():
    f = Fig(840, 250)
    f.text(180, 24, "普通触发器 dfxtp", 14, "f-ink", weight=700)
    r = f.reg(140, 82, 90, 84, "D 触发器", size=13)
    f.wire((66, 124), "h", 140, role="data")
    f.wire(r.r, "h", 306, role="data")
    f.text(58, 124, "D", 13.5, "f-ink", weight=700, mono=True, anchor="end")
    f.text(314, 124, "Q", 13.5, "f-ink", weight=700, mono=True, anchor="start")
    f.wire((185, 206), "v", 168, role="seq")
    f.text(185, 218, "CLK", 12, "t-seq", weight=700, mono=True)
    f.raw('<path d="M360,40 V226" class="f-wire f-dash s-line"/>')
    f.text(600, 24, "扫描触发器 sdfxtp：前面多一个二选一", 14, "f-ink", weight=700)
    m = f.mux(516, 76, h=96, w=32, labels=["0", "1"])
    r2 = f.reg(620, 82, 90, 84, "D 触发器", size=13)
    f.wire((440, m["i"][0][1]), "h", 516, role="data")
    f.wire((440, m["i"][1][1]), "h", 516, role="gold")
    f.wire(m["o"], "h", 620, role="data")
    f.wire(r2.r, "h", 786, role="data")
    f.wire((665, 206), "v", 168, role="seq")
    f.wire((m["s"][0], 206), "v", m["s"][1] + 3, role="ctl")
    f.text(432, m["i"][0][1], "D", 13.5, "f-ink", weight=700, mono=True, anchor="end")
    f.text(432, m["i"][1][1], "SCD", 13.5, "t-gold", weight=700, mono=True, anchor="end")
    f.text(m["s"][0], 218, "SCE", 12, "t-ctl", weight=700, mono=True)
    f.text(665, 218, "CLK", 12, "t-seq", weight=700, mono=True)
    f.text(794, 124, "Q", 13.5, "f-ink", weight=700, mono=True, anchor="start")
    f.text(716, 148, "接到下一个的 SCD", 11.5, "t-gold", weight=600, anchor="start")
    f.text(600, 240, "SCE = 0 照常工作；SCE = 1 只听 SCD 的", 12.5, "f-ink2")
    return f


@fig("dft_chain")
def chain():
    f = Fig(840, 336)
    cl = f.box(150, 34, 540, 76, "组合逻辑", "它的输入是引脚和触发器，输出也是引脚和触发器", role="comb", rx=14)
    xs = [190, 326, 462, 598]
    for i, x in enumerate(xs):
        r = f.reg(x, 178, 64, 62, f"{i}", size=16, mono=True)
        f.wire((x + 16, cl.y2), "v", r.y - 2, role="data")
        f.wire((x + 48, r.y), "v", cl.y2 + 2, role="data")
    f.wire((60, 209), "h", xs[0] - 2, role="gold", width=2.6)
    for i in range(3):
        f.wire((xs[i] + 64, 209), "h", xs[i + 1] - 2, role="gold", width=2.6)
    f.wire((xs[3] + 64, 209), "h", 782, role="gold", width=2.6)
    f.text(60, 190, "scan_in", 13, "t-gold", weight=700, mono=True, anchor="start")
    f.text(784, 190, "scan_out", 13, "t-gold", weight=700, mono=True, anchor="end")
    f.wire((40, 60), "h", 148, role="io")
    f.wire((692, 60), "h", 800, role="io")
    f.text(84, 44, "输入引脚", 12, "f-ink2")
    f.text(752, 44, "输出引脚", 12, "f-ink2")
    f.text(36, 134, "平时走的路：", 12.3, "t-data", weight=600, anchor="start")
    f.text(36, 153, "每个周期算一次，存一次", 12.3, "t-data", weight=600, anchor="start")
    f.text(420, 268, "scan_en = 1 时走的路：四个触发器首尾相接，一个周期移一位", 12.3, "t-gold", weight=600)
    f.text(420, 304, "有了黄色这条路，每个触发器都能从外面写、从外面读。对测试来说，它们变成了组合逻辑的输入和输出引脚", 12.8, "f-ink")
    return f


@fig("dft_shift_capture")
def shift_capture():
    f = Fig(840, 226)
    x0, cw = 128, 40
    f.wave(x0, 40, "p" * 17, cell=cw, h=22, role="seq", name="clk")
    f.wave(x0, 80, "1" + "." * 7 + "0" + "1" + "." * 7, cell=cw, h=22, role="ctl", name="scan_en")
    f.wave(x0, 120, "=......." + "x" + "=.......", cell=cw, h=24, role="gold", name="scan_in", labels=["第 1 组要装进去的 8 位", "第 2 组要装进去的 8 位"])
    f.wave(x0, 160, "x......." + "x" + "=.......", cell=cw, h=24, role="mem", name="scan_out", labels=["第 1 组的结果，一位一位出来"])
    for a, b, s, role in ((0, 8, "移入 8 个周期", "gold"), (9, 17, "移出，同时移入下一组", "mem")):
        f.brace(x0 + a * cw + 4, x0 + b * cw - 4, 192, s, up=False, role=role)
    f.text(x0 + 8.5 * cw, 20, "捕获", 12.5, "t-hot", weight=700)
    f.raw(f'<rect x="{x0 + 8 * cw}" y="32" width="{cw}" height="156" class="b-hot" opacity=".10"/>')
    return f


@fig("dft_bist")
def bist():
    f = Fig(840, 194)
    f.group(116, 26, 610, 150, "都在芯片里面", role="io")
    l = f.reg(146, 66, 122, 68, "LFSR", "出题", role="gold")
    c = f.box(356, 60, 130, 80, "被测电路", "alu4", role="comb")
    m = f.reg(574, 66, 122, 68, "MISR", "收答案", role="mem")
    f.wire(l.r, "h", c.x, role="gold", bus=True)
    f.wire(c.r, "h", m.x, role="comb", bus=True)
    f.text(312, 84, "每周期一组", 11.5, "f-ink2")
    f.text(530, 84, "答案", 11.5, "f-ink2")
    f.wire((40, 100), "h", 144, role="ctl")
    f.text(40, 84, "start", 13, "t-ctl", weight=700, mono=True, anchor="start")
    f.wire(m.r, "h", 800, role="mem")
    f.text(802, 84, "pass", 13, "t-mem", weight=700, mono=True, anchor="end")
    f.text(748, 122, "和标准签名", 11.5, "f-ink2", anchor="start")
    f.text(748, 138, "比一次", 11.5, "f-ink2", anchor="start")
    return f


@fig("dft_march")
def march():
    f = Fig(840, 318)
    rows = [("1", "up", ["w0"], "全部写成 0"), ("2", "up", ["r0", "w1"], "读到 0 才对，再写 1"), ("3", "up", ["r1", "w0"], "读到 1 才对，再写 0"),
            ("4", "down", ["r0", "w1"], "反方向再来一遍"), ("5", "down", ["r1", "w0"], "也是反方向"), ("6", "up", ["r0"], "最后再读一次")]
    f.text(56, 24, "第几行", 12, "f-ink2", weight=650)
    f.text(258, 24, "8 个格子，按这个方向走", 12, "f-ink2", weight=650)
    f.text(512, 24, "每个格子上做什么", 12, "f-ink2", weight=650)
    for i, (n, way, ops, note) in enumerate(rows):
        y = 42 + i * 43
        f.badge(56, y + 14, n, role="io", r=11)
        f.cells(112, y, [""] * 8, cw=36, h=28, role="io")
        if way == "up":
            f.wire((120, y + 14), "h", 394, role="data", width=2.4)
        else:
            f.wire((392, y + 14), "h", 118, role="ctl", width=2.4)
        for k, op in enumerate(ops):
            f.pill(486 + k * 54, y + 14, op, role="mem" if op[0] == "r" else "seq", mono=True, size=13)
        f.text(596, y + 14, note, 12.5, "f-ink2", anchor="start")
    f.text(420, 308, "r0：读，应当是 0　　w1：写 1　　一共 1 + 2 + 2 + 2 + 2 + 1 = 10 次，所以记作 10N", 12.8, "f-ink")
    return f


@fig("dft_board")
def board():
    f = Fig(840, 306)
    f.rect(16, 20, 808, 270, "f-paper", 14)
    f.box(56, 62, 212, 176, "", role="comb", rx=12)
    f.box(572, 62, 212, 176, "", role="comb", rx=12)
    f.text(138, 140, "芯片 A", 15, "f-ink", weight=700)
    f.text(138, 162, "里面是什么", 11.5, "f-ink2")
    f.text(138, 178, "不用知道", 11.5, "f-ink2")
    f.text(706, 150, "芯片 B", 15, "f-ink", weight=700)
    ys = [84, 122, 160, 198]
    for i, y in enumerate(ys):
        f.rect(232, y, 26, 24, "f-gold", 4, 'stroke-width="1.4"')
        f.rect(582, y, 26, 24, "f-gold", 4, 'stroke-width="1.4"')
        f.text(245, y + 12, str(i), 12, "f-ink", mono=True, weight=700)
        f.text(595, y + 12, str(i), 12, "f-ink", mono=True, weight=700)
        if i == 3:
            f.wire((258, y + 12), "h", 398, role="data", arrow=False)
            f.wire((440, y + 12), "h", 580, role="data", arrow=False)
            f.text(419, y + 12, "断", 13, "t-hot", weight=700)
        else:
            f.wire((258, y + 12), "h", 580, role="data", arrow=False)
        if i < 3:
            f.wire((245, y + 24), "v", ys[i + 1] - 1, role="gold", width=2)
            f.wire((595, y + 24), "v", ys[i + 1] - 1, role="gold", width=2)
    f.raw('<ellipse cx="419" cy="153" rx="15" ry="26" class="f-hot" stroke-width="1.5"/>')
    f.text(419, 153, "连锡", 11.5, "t-hot", weight=700)
    f.wire((245, 36), "v", 82, role="gold", width=2)
    f.text(236, 40, "TDI", 12.5, "t-gold", weight=700, mono=True, anchor="end")
    f.wire((245, 222), "v", 262, "h", 540, "v", 46, "h", 595, "v", 82, role="gold", width=2)
    f.wire((595, 222), "v", 276, role="gold", width=2)
    f.text(606, 266, "TDO", 12.5, "t-gold", weight=700, mono=True, anchor="start")
    return f
