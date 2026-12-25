"""项目 4《给处理器加几条指令》（newinsn）的手绘图。图里的数都能在 prog/demo.s 的运行结果里找到。"""
from figlib import Fig
from reg import fig


@fig("newinsn_road")
def road():
    """一条指令从手册走到程序里，要经过哪些地方；圈号是里程碑。"""
    f = Fig(860, 298)
    man = f.box(6, 96, 96, 62, "手册", "编码、语义", role="io")
    tab = f.box(142, 96, 122, 62, "一张表", "ex/isa.py", role="gold")
    f.badge(142, 96, "1", role="gold")
    f.wire(man.r, "h", tab.x, role="io")
    asm = f.box(318, 20, 132, 48, "汇编器", role="data")
    gen = f.box(318, 103, 132, 48, "随机程序", role="data")
    sim = f.box(318, 186, 132, 48, "模拟器", role="data")
    f.wire(tab.r, "h", 290, "v", asm.cy, "h", asm.x, role="gold")
    f.wire(tab.r, "h", gen.x, role="gold")
    f.wire(tab.r, "h", 290, "v", sim.cy, "h", sim.x, role="gold")
    cpu = f.group(520, 14, 178, 150, "你的处理器", role="comb")
    dec = f.box(536, 44, 146, 44, "译码器", role="comb")
    alu = f.box(536, 106, 146, 44, "ALU", role="comb")
    f.wire(dec.b, "v", alu.y, role="ctl")
    f.badge(520, 14, "2", role="comb")
    f.wire(asm.r, "h", cpu.x, role="data")
    f.wire(gen.r, "h", cpu.x, role="data")
    f.wire(sim.r, "h", 609, "v", cpu.y2, role="data", both=True)
    f.text(529, 196, "逐条核对", 12, "t-data", weight=650)
    spec = f.box(536, 242, 146, 46, "规范", "ex/prove/zbb_spec.sv", role="ctl", size=13)
    f.badge(536, 242, "3", role="ctl")
    f.wire((660, spec.y), "v", cpu.y2, role="ctl", both=True)
    f.text(668, 196, "证明一致", 12, "t-ctl", weight=650, anchor="start")
    fast = f.box(738, 20, 114, 54, "更快的程序", "ex/fast.s", role="mem", size=13)
    small = f.box(738, 100, 114, 54, "更小的 ALU", "ex/small/", role="seq", size=13)
    f.badge(738, 20, "4", role="mem")
    f.badge(738, 100, "5", role="seq")
    f.wire((cpu.x2, fast.cy), "h", fast.x, role="mem")
    f.wire((cpu.x2, small.cy), "h", small.x, role="seq")
    return f


HEXES = "00F0005C"


@fig("newinsn_ops")
def ops():
    """同一个数 0x00F0005C，几条新指令各看出了什么。"""
    f = Fig(860, 318)
    value = int(HEXES, 16)
    w, x0 = 23.4, 96
    f.text(x0 - 12, 58, "a0", 14, "f-ink", anchor="end", mono=True, weight=700)
    for i in range(32):
        b = value >> (31 - i) & 1
        role = "comb" if b else "io"
        f.rect(x0 + i * w, 42, w - 1.5, 32, f"f-{role}", 4, 'stroke-width="1.2"' + ("" if b else ' opacity=".75"'))
        f.text(x0 + i * w + (w - 1.5) / 2, 58, str(b), 13, "t-comb" if b else "f-dim", mono=True, weight=700 if b else None)
    for k in range(8):
        f.text(x0 + (4 * k + 2) * w - 1, 88, HEXES[k], 12.5, "f-ink2", mono=True, weight=700)
    f.brace(x0, x0 + 8 * w - 2, 34, "clz = 8：最高的 1 前面有 8 个 0", role="hot", size=12.5)
    f.brace(x0 + 30 * w, x0 + 32 * w - 2, 34, "ctz = 2", role="hot", size=12.5)
    f.text(x0 + 19 * w, 18, "cpop = 8：一共 8 个 1", 12.5, "t-comb", weight=650)

    def row(y, x, name, digits, what, marks=()):
        f.text(x - 10, y + 15, name, 13, "f-ink", anchor="end", mono=True, weight=700)
        for k in range(4):
            role = marks[k] if k < len(marks) else "io"
            f.rect(x + k * 52, y, 50, 30, f"f-{role}", 5, 'stroke-width="1.3"')
            f.text(x + k * 52 + 25, y + 15, digits[2 * k:2 * k + 2], 14, "f-ink", mono=True, weight=700)
        f.text(x, y + 44, what, 12, "f-ink2", anchor="start")
    row(116, 96, "a0", HEXES, "按字节看：两个是 0，两个不是", ("io", "data", "io", "gold"))
    row(186, 96, "orc.b", "00FF00FF", "不是 0 的字节全变成 FF", ("io", "data", "io", "gold"))
    row(256, 96, "rev8", "5C00F000", "四个字节倒过来排", ("gold", "io", "data", "io"))
    row(116, 540, "rol 12", "0005C00F", "左转 12 位：掉出去的 00F 补到右边")
    row(186, 540, "ror 12", "05C00F00", "右转 12 位：掉出去的 05C 补到左边")
    f.text(540, 271, "对照：普通的左移 12 位得到 0005C000，", 12, "f-ink2", anchor="start")
    f.text(540, 289, "掉出去的就没有了", 12, "f-ink2", anchor="start")
    return f


@fig("newinsn_enc")
def enc():
    """六条有代表性的编码。rs2 那一格：有时是寄存器，有时是常数，有时是编码的一部分。"""
    f = Fig(860, 372)
    bw, x0 = 22.2, 146
    rows = [("andn", "rd, rs1, rs2", "0100000", ("rs2", "seq"), "111", "0110011"),
            ("rol", "rd, rs1, rs2", "0110000", ("rs2", "seq"), "001", "0110011"),
            ("rori", "rd, rs1, n", "0110000", ("n", "data"), "101", "0010011"),
            ("clz", "rd, rs1", "0110000", ("00000", "hot"), "001", "0010011"),
            ("ctz", "rd, rs1", "0110000", ("00001", "hot"), "001", "0010011"),
            ("zext.h", "rd, rs1", "0000100", ("00000", "hot"), "100", "0110011")]
    for hi, lo, name in ((31, 25, "funct7"), (24, 20, "rs2 那一格"), (19, 15, "rs1"), (14, 12, "funct3"), (11, 7, "rd"), (6, 0, "opcode")):
        xa, xb = x0 + (31 - hi) * bw, x0 + (32 - lo) * bw
        f.text((xa + xb) / 2, 12, name, 12.5, "f-ink2", weight=650, mono=name.isascii())
        f.text(xa + 2, 30, str(hi), 10.5, "f-dim", anchor="start", mono=True)
        f.text(xb - 2, 30, str(lo), 10.5, "f-dim", anchor="end", mono=True)
    for k, (name, form, f7, (mid, role), f3, op) in enumerate(rows):
        y = 40 + k * 46
        f.text(x0 - 12, y + 10, name, 14, "f-ink", anchor="end", mono=True, weight=700)
        f.text(x0 - 12, y + 27, form, 11.2, "f-dim", anchor="end", mono=True)
        for hi, lo, txt, r in ((31, 25, f7, "ctl"), (24, 20, mid, role), (19, 15, "rs1", "seq"), (14, 12, f3, "ctl"), (11, 7, "rd", "seq"), (6, 0, op, "comb")):
            xa, w = x0 + (31 - hi) * bw, (hi - lo + 1) * bw
            f.rect(xa, y, w - 2, 36, f"f-{r}", 5, 'stroke-width="1.4"')
            f.text(xa + w / 2 - 1, y + 18, txt, 13, f"t-{r}", mono=True, weight=700)
    y = 330
    for x, role, words in ((x0, "seq", "寄存器的编号"), (x0 + 170, "data", "移位量，直接写在指令里"), (x0 + 410, "hot", "编码的一部分：和寄存器无关")):
        f.rect(x, y, 18, 18, f"f-{role}", 4, 'stroke-width="1.4"')
        f.text(x + 26, y + 9, words, 12.5, "f-ink", anchor="start")
    return f


@fig("newinsn_where")
def where():
    """流水线里要改的只有两处。"""
    f = Fig(860, 236)
    names = ("IF", "ID", "EX", "MEM", "WB")
    xs = (8, 118, 392, 640, 758)
    ws = (92, 256, 230, 100, 94)
    for n, x, w in zip(names, xs, ws):
        f.rect(x, 26, w, 150, "f-paper", 9, 'stroke-width="1.1" opacity=".9"')
        f.text(x + w / 2, 14, n, 13, "f-ink2", mono=True, weight=700)
    f.box(20, 74, 68, 46, "取指", role="io", size=13)
    dec = f.box(134, 44, 118, 50, "译码器", role="comb")
    f.box(134, 114, 118, 46, "寄存器堆", role="io", size=13)
    f.badge(134, 44, "改", role="hot", r=13)
    stop = f.box(272, 114, 90, 46, "要不要 stall", role="io", size=12)
    alu = f.box(486, 44, 118, 50, "ALU", role="comb")
    f.badge(486, 44, "改", role="hot", r=13)
    f.box(408, 114, 118, 46, "forwarding", role="io", size=13, mono=True)
    f.wire(dec.r, "h", alu.x, role="ctl", width=2.2)
    f.text(376, 56, "alu_op：4 位变 5 位", 12, "t-ctl", weight=700)
    f.wire((dec.x2, 82), "h", 317, "v", stop.y, role="ctl")
    f.text(323, 101, "uses_rs2", 11.5, "t-ctl", mono=True, weight=650, anchor="start")
    f.box(650, 74, 80, 46, "访存", role="io", size=13)
    f.box(768, 74, 74, 46, "写回", role="io", size=13)
    f.text(430, 204, "灰色的全部不动。新指令和 add 一样走完五段：同样的 forwarding，同样的 stall，同样会被中断打断。\n"
                     "前提是译码器把 uses_rs1、uses_rs2 说对了，stall 全靠它们判断。", 12.5, "f-ink")
    return f


@fig("newinsn_prove")
def prove():
    """两份各写各的描述，交给求解器去找不一致的输入。"""
    f = Fig(840, 208)
    inp = f.box(8, 66, 150, 76, "insn、a、b", "三个 32 位数，任意取值", role="io", size=14)
    you = f.box(256, 18, 230, 62, "你的电路", "译码器 + ALU", role="comb")
    spec = f.box(256, 128, 230, 62, "你的规范", "照手册写的 18 行", role="ctl")
    f.wire(inp.r, "h", 206, "v", you.cy, "h", you.x, role="io", width=2)
    f.wire(inp.r, "h", 206, "v", spec.cy, "h", spec.x, role="io", width=2)
    eq = f.box(576, 72, 104, 64, "一样吗", role="gold")
    f.wire(you.r, "h", 530, "v", eq.cy - 12, "h", eq.x, role="comb", width=2)
    f.wire(spec.r, "h", 530, "v", eq.cy + 12, "h", eq.x, role="ctl", width=2)
    f.wire(eq.r, "h", 712, "v", 48, "h", 730, role="mem")
    f.wire(eq.r, "h", 712, "v", 160, "h", 730, role="hot")
    f.text(738, 48, "总是一样：\n证明完成", 12.5, "t-mem", weight=700, anchor="start")
    f.text(738, 160, "有不一样的：\n交出这组输入", 12.5, "t-hot", weight=700, anchor="start")
    return f


@fig("newinsn_strlen")
def strlen():
    """用 orc.b 和 ctz 找字里的第一个 0 字节。"""
    f = Fig(860, 262)
    steps = [("lw    t1, 0(t0)", ["78", "00", "6B", "6F"], "从内存取来的字：“ok” 后面是 0，再后面是没有用的 'x'"),
             ("orc.b t1, t1", ["FF", "00", "FF", "FF"], "不是 0 的字节变成 FF。整个字等于 -1，就说明没有 0"),
             ("not   t1, t1", ["00", "FF", "00", "00"], "反过来：是 0 的字节变成 FF"),
             ("ctz   t1, t1", None, "= 16：最低的 1 在第 16 位"),
             ("srli  t1, t1, 3", None, "= 2：第一个 0 在第 2 个字节，前面有 2 个字符")]
    for k, t in enumerate(("地址 +3", "+2", "+1", "+0")):
        f.text(226 + 62 * k + 29, 12, t, 11.5, "f-dim")
    for i, (code, cells, words) in enumerate(steps):
        y = 26 + i * 47
        f.text(12, y + 16, code, 13, "f-ink", anchor="start", mono=True, weight=700)
        for k, c in enumerate(cells or []):
            zero = k == 1
            f.rect(226 + 62 * k, y, 58, 32, "f-hot" if zero else "f-data" if i == 0 else "f-io", 5, 'stroke-width="1.4"')
            f.text(226 + 62 * k + 29, y + 16, c, 14, "t-hot" if zero else "f-ink", mono=True, weight=700)
        f.text(490 if cells else 226, y + 16, words, 12.5, "f-ink", anchor="start")
    return f


@fig("newinsn_funnel")
def funnel():
    """五种移位共用一个漏斗移位器：换的只是 63 位长条里放什么、窗口往高处挪几位。"""
    f = Fig(860, 296)
    x0, u = 150, 8.4                                        # 每一位画多宽
    f.text(x0 + 31 * u / 2, 12, "高 31 位", 12, "f-dim")
    f.text(x0 + 31 * u + 32 * u / 2, 12, "低 32 位", 12, "f-dim")
    f.text(x0 + 63 * u + 90, 12, "窗口往高处挪几位", 12, "f-dim")
    rows = [("srl", [("31 个 0", 31, "io"), ("a", 32, "comb")], "n"),
            ("sra", [("31 个符号位", 31, "hot"), ("a", 32, "comb")], "n"),
            ("ror", [("a 的低 31 位", 31, "gold"), ("a", 32, "comb")], "n"),
            ("rol", [("a 的低 31 位", 31, "gold"), ("a", 32, "comb")], "32 - n，即 ~n + 1 的低 5 位"),
            ("sll", [("a", 32, "comb"), ("31 个 0", 31, "io")], "31 - n，也就是 ~n")]
    for k, (name, parts, shift) in enumerate(rows):
        y = 26 + k * 44
        f.text(x0 - 14, y + 16, name, 14, "f-ink", anchor="end", mono=True, weight=700)
        x = x0
        for label, n, role in parts:
            f.rect(x, y, n * u - 2, 32, f"f-{role}", 5, 'stroke-width="1.4"')
            f.text(x + n * u / 2, y + 16, label, 12.5, f"t-{role}", weight=700, mono=label.isascii())
            x += n * u
        f.text(x0 + 63 * u + 14, y + 16, shift, 12.5, "f-ink", anchor="start", mono=shift == "n")
    f.text(430, 268, "取出来的总是窗口里的 32 位。ror 和 rol 的长条一样，只差窗口的位置：左转 n 位就是右转 32 - n 位。", 12.5, "f-ink")
    return f
