"""isa 一章的手绘图。指令各字段的配色在全书保持一致：opcode 灰、rd 橙、funct 紫、rs1 蓝、rs2 青、立即数金。"""
from figlib import Fig, tw
from reg import fig

OPC, RD, F3, RS1, RS2, F7, IMM = "io", "seq", "ctl", "comb", "data", "ctl", "gold"


@fig("isa_model")
def model():
    f = Fig(840, 330)
    f.text(262, 20, "程序看得见的全部状态", 14, "f-ink", weight=700)
    f.reg(40, 50, 128, 44, "PC", role="seq", size=14, mono=True)
    f.text(104, 110, "现在执行到哪个地址", 12, "f-ink2")
    names = [("x0", "恒为 0", "io"), ("x1", "", "seq"), ("x2", "", "seq"), ("…", "", "seq"), ("x31", "", "seq")]
    f.text(104, 140, "32 个寄存器，每个 32 位", 12, "f-ink2")
    for i, (num, what, role) in enumerate(names):
        y = 154 + i * 27
        f.rect(40, y, 128, 24, f"f-{role}", 4, 'stroke-width="1.3"')
        f.text(104, y + 12, num, 12.5, "f-ink", mono=True, weight=700)
        if what:
            f.text(176, y + 12, what, 11.5, "f-ink2", anchor="start")
    f.text(104, 306, "快，但只有 32 个", 12, "f-ink2")
    f.text(400, 50, "存储器：每个地址放 1 个字节", 12, "f-ink2")
    rows = [("0x0000_0000", "指令", "comb"), ("0x0000_0004", "指令", "comb"), ("0x0000_0008", "指令", "comb"), ("…", "", "io"),
            ("0x0000_0100", "数据", "mem"), ("0x0000_0104", "数据", "mem"), ("…", "", "io")]
    for i, (addr, what, role) in enumerate(rows):
        y = 64 + i * 31
        f.rect(372, y, 118, 28, f"f-{role}", 4, 'stroke-width="1.3"')
        f.text(431, y + 14, what or "⋮", 12.5, "f-ink", weight=600)
        f.text(364, y + 14, addr, 11, "f-dim", anchor="end", mono=True)
    f.text(431, 306, "大，指令和数据都住在里面", 12, "f-ink2")
    f.wire((272, 232), "h", 192, role="data", both=True, width=2)
    f.text(232, 216, "取数 / 存数", 11.5, "t-data", weight=650)
    f.line(540, 34, 540, 312, role="line", width=1.2, dash=True)
    f.text(690, 20, "处理器永远在重复这四步", 14, "f-ink", weight=700)
    steps = [("取指", "按 PC 从存储器读出一条指令", "comb"), ("译码", "看它要做什么、用哪些寄存器", "ctl"),
             ("执行", "算出结果，需要的话读写存储器", "data"), ("写回", "更新寄存器，把 PC 指向下一条", "seq")]
    prev = None
    for i, (name, sub, role) in enumerate(steps):
        b = f.box(580, 52 + i * 66, 200, 46, name, sub, role=role, size=14)
        if prev:
            f.wire(prev.b, "v", b.y, role="ink")
        prev = b
    f.wire((780, 273), "h", 808, "v", 75, "h", 780, role="ink")
    return f


@fig("isa_c2asm")
def c2asm():
    f = Fig(840, 262)
    f.text(420, 20, "C 里一句话，处理器要分几步做", 14, "f-ink", weight=700)
    x0, y0 = 300, 62
    parts = [("d", "seq"), (" = ", None), ("a", "comb"), (" + ", None), ("b", "data"), (" - ", None), ("c", "mem"), (";", None)]
    x = x0
    pos = {}
    for s, role in parts:
        w = tw(s, 22, True)
        if role:
            f.rect(x - 4, y0 - 17, w + 8, 34, f"f-{role}", 6, 'stroke-width="1.3"')
            pos[s] = x + w / 2
        x += 5 if s == ";" else 0
        f.text(x + w / 2, y0, s, 22, "f-ink", mono=True, weight=700)
        x += w
    regs = {"a": "a0", "b": "a1", "c": "a2", "d": "a3"}
    f.text(272, 108, "先给每个变量分一个寄存器", 12, "f-ink2", anchor="end")
    for v, r in regs.items():
        f.wire((pos[v], y0 + 18), "v", 98, role={"a": "comb", "b": "data", "c": "mem", "d": "seq"}[v], width=1.5)
        f.text(pos[v], 109, r, 13, f"t-{ {'a': 'comb', 'b': 'data', 'c': 'mem', 'd': 'seq'}[v] }", mono=True, weight=700)
    rows = [("add", [("t0", "gold"), ("a0", "comb"), ("a1", "data")], "先算 a + b，中间结果放进 t0"),
            ("sub", [("a3", "seq"), ("t0", "gold"), ("a2", "mem")], "再减 c，结果就是 d")]
    for i, (op, args, what) in enumerate(rows):
        y = 158 + i * 46
        f.badge(196, y, str(i + 1), role="ctl", r=11)
        f.text(222, y, op, 17, "t-ctl", anchor="start", mono=True, weight=700)
        for k, (r, role) in enumerate(args):
            f.box(278 + k * 62, y - 16, 46, 32, r, role=role, size=14.5, mono=True, rx=6)
            if k < 2:
                f.text(332 + k * 62, y + 4, ",", 16, "f-ink", mono=True)
        f.text(480, y, what, 13, "f-ink", anchor="start")
    f.text(301, 240, "目的", 11.5, "f-ink2")
    f.text(394, 240, "两个操作数", 11.5, "f-ink2")
    return f


@fig("isa_line")
def line():
    f = Fig(840, 190)
    y = 64
    for s, x, w, role in [("loop:", 40, 74, "gold"), ("addi", 134, 62, "ctl"), ("t0", 216, 44, "seq"), ("t0", 280, 44, "comb"), ("1", 344, 40, "gold"), ("# t0 = t0 + 1", 410, 160, "io")]:
        f.rect(x, y - 18, w, 36, f"f-{role}", 7, 'stroke-width="1.4"')
        f.text(x + w / 2, y, s, 15.5, "f-ink", mono=True, weight=700)
    for cx in (268, 332):
        f.text(cx, y + 4, ",", 16, "f-ink", mono=True)
    lab = [(77, "标号", "这个地址的名字", "gold"), (165, "助记符", "做什么", "ctl"), (238, "rd", "结果放哪", "seq"), (302, "rs1", "从哪取数", "comb"), (364, "立即数", "写死的常数", "gold"), (490, "注释", "给人看的", "io")]
    for k, (x, a, b, role) in enumerate(lab):
        f.wire((x, y + 20), "v", y + 40, role=role, arrow=False, width=1.4)
        f.text(x, y + 52, a, 13, f"t-{role}", weight=700)
        f.text(x, y + 71, b, 11.5, "f-ink2")
    f.text(420, 20, "一行汇编 = 一条指令。目的寄存器总是写在最前面", 14, "f-ink", weight=700)
    f.note(708, y + 4, "读作：把 t0 加 1，\n结果放回 t0", role="gold", size=13)
    f.text(420, 174, "例外只有存数和分支：它们没有目的寄存器，写在前面的是两个操作数", 12.5, "f-ink2")
    return f


@fig("isa_flow")
def flow():
    f = Fig(840, 214)
    src = f.box(20, 76, 128, 60, "sum.s", "你写的汇编", role="io", size=14, mono=True)
    asm = f.box(204, 76, 128, 60, "rvasm", "汇编器", role="ctl", size=14, mono=True)
    hexf = f.box(388, 76, 128, 60, "sum.hex", "机器码，每行一个字", role="mem", size=14, mono=True)
    sim = f.box(592, 26, 226, 60, "rvsim", "指令集模拟器：标准答案", role="comb", size=14, mono=True)
    cpu = f.box(592, 126, 226, 60, "你做的处理器", "把 .hex 装进存储器，开始取指", role="seq", size=14)
    f.wire(src.r, "h", asm.x, role="ink")
    f.wire(asm.r, "h", hexf.x, role="ink")
    f.wire(hexf.r, "h", 554, "v", sim.cy, "h", sim.x, role="ink")
    f.wire((554, 106), "v", cpu.cy, "h", cpu.x, role="ink")
    f.dot(554, 106, "ink")
    f.wire((705, 86), "v", 126, role="hot", both=True, width=2)
    f.text(718, 106, "逐条对照", 12, "t-hot", weight=650, anchor="start")
    f.text(268, 160, "这一章", 12, "f-ink2")
    f.text(268, 60, "一行变一个字", 12, "f-ink2")
    f.text(705, 204, "从单周期处理器那一章开始", 12, "f-ink2")
    return f


@fig("isa_control")
def control():
    """花括号在存储器里的样子：if-else、while、switch。"""
    f = Fig(840, 330)

    def col(x, w, title, rows):
        f.text(x + w / 2, 20, title, 14, "f-ink", weight=700)
        boxes = []
        for i, (s, role) in enumerate(rows):
            boxes.append(f.box(x, 40 + i * 44, w, 36, s, role=role, size=12.5, weight=600, rx=5))
        return boxes

    b = col(24, 190, "if … else", [("条件不成立就跳走", "ctl"), ("if 的那一支", "data"), ("跳过 else", "ctl"), ("else 的那一支", "mem"), ("后面的代码", "io")])
    f.wire(b[0].r, "h", 238, "v", b[3].cy, "h", b[3].x2 + 2, role="ctl")
    f.wire(b[2].l, "h", 8, "v", b[4].cy, "h", b[4].x - 2, role="ctl")
    b = col(318, 190, "while / for", [("条件不成立就跳走", "ctl"), ("循环体", "data"), ("跳回去重新判断", "ctl"), ("后面的代码", "io")])
    f.wire(b[0].r, "h", 532, "v", b[3].cy, "h", b[3].x2 + 2, role="ctl")
    f.wire(b[2].l, "h", 300, "v", b[0].cy, "h", b[0].x - 2, role="ctl")
    f.text(413, 236, "for (i = 0; i < n; i++)", 12, "f-ink", mono=True, weight=600)
    f.text(413, 256, "就是先 i = 0，再 while，", 12, "f-ink2")
    f.text(413, 274, "i++ 放在循环体的最后", 12, "f-ink2")
    x = 612
    f.text(x + 100, 20, "switch", 14, "f-ink", weight=700)
    f.box(x, 40, 200, 36, "取 table[op]，跳过去", role="ctl", size=12.5, weight=600, rx=5)
    f.text(x + 44, 96, "跳转表", 12, "f-ink2")
    tab = [f.box(x, 108 + i * 34, 88, 30, s, role="gold", size=12, rx=4, weight=600) for i, s in enumerate(["地址 0", "地址 1", "地址 2"])]
    cs = [f.box(x + 128, 108 + i * 34, 72, 30, s, role="data", size=12, rx=4, weight=600, mono=True) for i, s in enumerate(["case 0", "case 1", "case 2"])]
    for a, c in zip(tab, cs):
        f.wire(a.r, "h", c.x, role="ctl")
    f.box(x, 222, 200, 36, "后面的代码", role="io", size=12.5, weight=600, rx=5)
    f.text(x + 100, 276, "每一支做完都跳到这里（break）", 12, "f-ink2")
    f.text(420, 312, "存储器里没有花括号，指令一条挨一条。所谓“结构”，全靠跳转绕出来", 13, "f-ink", weight=600)
    return f


FORMATS = [
    ("R", "寄存器 ○ 寄存器", [(31, 25, "funct7", F7), (24, 20, "rs2", RS2), (19, 15, "rs1", RS1), (14, 12, "funct3", F3), (11, 7, "rd", RD), (6, 0, "opcode", OPC)]),
    ("I", "寄存器 ○ 常数、取数", [(31, 20, "imm[11:0]", IMM), (19, 15, "rs1", RS1), (14, 12, "funct3", F3), (11, 7, "rd", RD), (6, 0, "opcode", OPC)]),
    ("S", "存数", [(31, 25, "imm[11:5]", IMM), (24, 20, "rs2", RS2), (19, 15, "rs1", RS1), (14, 12, "funct3", F3), (11, 7, "imm[4:0]", IMM), (6, 0, "opcode", OPC)]),
    ("B", "条件分支", [(31, 31, "12", IMM), (30, 25, "imm[10:5]", IMM), (24, 20, "rs2", RS2), (19, 15, "rs1", RS1), (14, 12, "funct3", F3), (11, 8, "imm[4:1]", IMM),
                    (7, 7, "11", IMM), (6, 0, "opcode", OPC)]),
    ("U", "20 位的高位常数", [(31, 12, "imm[31:12]", IMM), (11, 7, "rd", RD), (6, 0, "opcode", OPC)]),
    ("J", "跳转", [(31, 31, "20", IMM), (30, 21, "imm[10:1]", IMM), (20, 20, "11", IMM), (19, 12, "imm[19:12]", IMM), (11, 7, "rd", RD), (6, 0, "opcode", OPC)]),
]


@fig("isa_formats")
def formats():
    f = Fig(840, 392)
    x0, bw = 146, 21.4
    for i, (name, what, fields) in enumerate(FORMATS):
        y = 34 + i * 57
        f.text(16, y + 9, f"{name} 型", 15, "f-ink", weight=700, anchor="start")
        f.text(16, y + 28, what, 11.5, "f-ink2", anchor="start")
        f.bits(x0, y, fields, bit_w=bw, h=33, size=12.5)
    for hi, lo, lab in ((24, 20, "rs2 只在这里"), (19, 15, "rs1 只在这里"), (11, 7, "rd 只在这里"), (6, 0, "opcode 只在这里")):
        xa, xb = x0 + (31 - hi) * bw, x0 + (32 - lo) * bw
        f.text((xa + xb) / 2, 380, lab, 12, "f-ink2", weight=600)
    return f


@fig("isa_fields")
def fields():
    """字段位置固定，寄存器堆可以和译码同时开始工作。"""
    f = Fig(840, 304)
    f.text(420, 18, "指令一到，五根线直接接到寄存器堆的读口，不用等译码", 14, "f-ink", weight=700)
    x0, bw = 60, 22.5
    bs = f.bits(x0, 56, [(31, 25, "", "io"), (24, 20, "rs2", RS2), (19, 15, "rs1", RS1), (14, 12, "funct3", F3), (11, 7, "rd", RD), (6, 0, "opcode", OPC)], bit_w=bw, h=36, size=13)
    f.text(x0 + 3.5 * bw, 74, "31 … 25", 11.5, "f-ink2", mono=True)
    rf = f.box(238, 176, 190, 92, "", role="seq")
    f.text(333, 206, "寄存器堆", 14.5, "f-ink", weight=700)
    f.text(333, 228, "32 × 32 位", 12, "f-ink2")
    f.wire(bs[1].b, "v", rf.y, role=RS2, width=2)
    f.wire(bs[2].b, "v", rf.y, role=RS1, width=2)
    f.text(bs[1].cx - 9, 160, "读口 2", 11.5, "t-data", anchor="end", weight=650)
    f.text(bs[2].cx + 9, 160, "读口 1", 11.5, "t-comb", anchor="start", weight=650)
    f.wire((428, 206), "h", 480, role=RS1, width=2)
    f.wire((428, 240), "h", 480, role=RS2, width=2)
    f.text(488, 206, "rs1 的值", 12.5, "t-comb", anchor="start", weight=650)
    f.text(488, 240, "rs2 的值", 12.5, "t-data", anchor="start", weight=650)
    dec = f.box(618, 176, 176, 92, "", role="ctl")
    f.text(706, 206, "译码器", 14.5, "f-ink", weight=700)
    f.text(706, 228, "这是什么指令？", 12, "f-ink2")
    f.wire(bs[5].b, "v", dec.y, role=OPC, width=2)
    f.wire(bs[3].b, "v", 128, "h", 652, "v", dec.y, role=F3, width=2)
    f.brace(238, 794, 276, "两边同时开工", up=False, role="mem", size=12.5)
    return f


@fig("isa_immb")
def immb():
    f = Fig(840, 312)
    x0, bw = 72, 21.8
    word = 0xFE535CE3

    def val(hi, lo):
        return format((word >> lo) & ((1 << (hi - lo + 1)) - 1), f"0{hi - lo + 1}b")

    f.text(420, 16, "机器码 0xfe535ce3，sum.s 里的 ble t0, t1, loop", 14, "f-ink", weight=700)
    top = f.bits(x0, 52, [(31, 31, "12", IMM, val(31, 31)), (30, 25, "imm[10:5]", IMM, val(30, 25)), (24, 20, "rs2", RS2, val(24, 20)), (19, 15, "rs1", RS1, val(19, 15)),
                          (14, 12, "funct3", F3, val(14, 12)), (11, 8, "imm[4:1]", IMM, val(11, 8)), (7, 7, "11", IMM, val(7, 7)), (6, 0, "opcode", OPC, val(6, 0))],
                 bit_w=bw, h=44, size=12.5)
    iw = 31
    ix = 420 - 13 * iw / 2
    pieces = [(12, 12, "1"), (11, 11, "1"), (10, 5, "111111"), (4, 1, "1100"), (0, 0, "0")]
    boxes = {}
    for hi, lo, v in pieces:
        px, pw = ix + (12 - hi) * iw, (hi - lo + 1) * iw
        f.rect(px, 198, pw, 36, "f-io" if hi == lo == 0 else "f-gold", 4, 'stroke-width="1.4"')
        f.text(px + pw / 2, 216, v, 14, "f-ink", mono=True, weight=700)
        f.text(px + pw / 2, 247, f"[{hi}]" if hi == lo else f"[{hi}:{lo}]", 11, "f-dim", mono=True)
        boxes[hi] = (px + pw / 2, 198)
    f.text(ix - 12, 216, "立即数", 13, "f-ink", weight=650, anchor="end")
    f.text(ix + 13 * iw + 12, 216, "= −8", 15, "f-ink", weight=700, anchor="start")
    f.text(boxes[0][0], 265, "恒为 0", 11.5, "f-ink2")
    for src, hi, role in ((top[0], 12, "gold"), (top[6], 11, "hot"), (top[1], 10, "gold"), (top[5], 4, "gold")):
        tx, ty = boxes[hi]
        mid = {12: 148, 10: 136, 11: 164, 4: 150}[hi]
        f.wire((src.cx, src.y2), "v", mid, "h", tx, "v", ty, role=role, width=1.7 if hi != 11 else 2.2, radius=5)
    f.text(700, 130, "第 7 位绕到了第 11 位", 12, "t-hot", weight=650)
    f.text(420, 294, "分支在地址 0x14，加上 −8 就是 0x0c，正是 loop 的地址", 13, "f-ink2")
    return f


@fig("isa_li")
def li():
    f = Fig(840, 244)
    f.text(420, 18, "li a2, 0xDEADBEEF：一条指令装不下 32 位，拆成 lui + addi", 14, "f-ink", weight=700)

    def row(y, label, hi, lo, role_hi, role_lo, note=""):
        f.text(208, y + 16, label, 13, "f-ink", anchor="end", mono=label.isascii(), weight=600)
        f.rect(222, y, 156, 32, f"f-{role_hi}", 4, 'stroke-width="1.4"')
        f.text(300, y + 16, hi, 15, "f-ink", mono=True, weight=700)
        f.rect(380, y, 94, 32, f"f-{role_lo}", 4, 'stroke-width="1.4"')
        f.text(427, y + 16, lo, 15, "f-ink", mono=True, weight=700)
        if note:
            f.text(488, y + 16, note, 12.5, "f-ink2", anchor="start")

    f.text(300, 46, "高 20 位", 11.5, "f-dim")
    f.text(427, 46, "低 12 位", 11.5, "f-dim")
    row(58, "想要的数", "DEADB", "EEF", "gold", "gold", "低 12 位的最高位是 1")
    row(108, "lui a2, 0xDEADC", "DEADC", "000", "seq", "io", "高 20 位预先多加 1")
    row(146, "addi a2, a2, -273", "FFFFF", "EEF", "hot", "seq", "0xEEF 符号扩展后是 −273，高位全是 1")
    f.line(216, 186, 474, 186, role="ink", width=1.4)
    row(194, "相加", "DEADB", "EEF", "gold", "gold", "DEADC + FFFFF = DEADB（进位丢掉）")
    return f


@fig("isa_endian")
def endian():
    f = Fig(840, 266)
    f.text(420, 16, "bytes.s 的数据：8 个字节，地址从左到右递增", 14, "f-ink", weight=700)
    data = ["78", "56", "34", "12", "80", "00", "00", "80"]
    cw, x0, y0 = 64, 164, 64
    bs = f.cells(x0, y0, data, cw=cw, h=40, role="mem", size=16)
    for i, b in enumerate(bs):
        f.text(b.cx, y0 - 13, f"+{i}", 11.5, "f-dim", mono=True)
    f.text(x0 - 14, y0 + 20, "val:", 13.5, "f-ink", mono=True, weight=700, anchor="end")
    mid = (bs[0].x + bs[3].x2) / 2
    f.brace(bs[0].x + 3, bs[3].x2 - 3, y0 + 48, up=False, role="data")
    f.text(mid, y0 + 76, "lw a3, 0(t0)", 13, "f-ink", mono=True, weight=700)
    f.text(mid, y0 + 98, "0x12345678", 14, "t-data", mono=True, weight=700)
    f.text(mid, y0 + 120, "最低的地址放最低的那个字节 78", 12, "f-ink2")
    f.brace(bs[4].x + 3, bs[4].x2 - 3, y0 + 48, up=False, role="hot")
    f.text(bs[4].cx + 14, y0 + 76, "lb / lbu 4(t0)", 12.5, "f-ink", mono=True, weight=700)
    f.text(bs[4].cx + 14, y0 + 98, "lb  0xffffff80", 12.5, "t-hot", mono=True, weight=700)
    f.text(bs[4].cx + 14, y0 + 118, "lbu 0x00000080", 12.5, "t-hot", mono=True, weight=700)
    f.brace(bs[6].x + 3, bs[7].x2 - 3, y0 + 48, up=False, role="seq")
    f.text(bs[7].cx + 14, y0 + 76, "lh a2, 6(t0)", 13, "f-ink", mono=True, weight=700)
    f.text(bs[7].cx + 14, y0 + 98, "0xffff8000", 14, "t-seq", mono=True, weight=700)
    f.text(420, 224, "名字带 u 的在高位补 0；不带 u 的把读到的最高位往上复制。存储器里的内容是同一个", 13, "f-ink2")
    f.text(420, 248, "写成 0x12345678 时，左边是高位；在存储器里，左边（低地址）是低位。两种画法方向相反，别被绕进去", 12, "f-ink2")
    return f


@fig("isa_align")
def align():
    f = Fig(840, 236)
    f.text(420, 18, "存储器一次送出一整行，也就是地址从 4 的倍数开始的 4 个字节", 14, "f-ink", weight=700)
    for k, (title, start, role) in enumerate((("lw a0, 0(t0)", 0, "mem"), ("lw a1, 1(t0)", 1, "hot"))):
        x = 60 + k * 410
        f.text(x + 150, 52, title, 14, "f-ink", mono=True, weight=700)
        for r in range(2):
            y = 74 + r * 44
            f.text(x + 30, y + 18, f"+{4 * r}", 12, "f-dim", mono=True, anchor="end")
            for c in range(4):
                i = 4 * r + c
                hit = start <= i < start + 4
                f.rect(x + 40 + c * 58, y, 55, 36, f"f-{role}" if hit else "f-io", 4, 'stroke-width="1.3"')
                f.text(x + 67 + c * 58, y + 18, f"{0x11 * (i + 1):02x}", 14, "f-ink" if hit else "f-dim", mono=True, weight=700 if hit else 500)
    f.text(210, 184, "正好一行：读一次就够", 13, "t-mem", weight=650)
    f.text(620, 184, "跨在两行上：要读两次，再拼起来", 13, "t-hot", weight=650)
    f.text(420, 216, "地址能被访问的字节数整除，就叫对齐：lw 要 4 的倍数，lh 要 2 的倍数，lb 哪里都行", 13, "f-ink2")
    return f


@fig("isa_stack")
def stack():
    f = Fig(840, 268)
    panels = [("调用 quad 之前", 0x1000, None), ("quad 运行期间", 0xFF0, "ra = 0000000c"), ("quad 返回之后", 0x1000, None)]
    rows = [0xFFC, 0xFF8, 0xFF4, 0xFF0]
    for k, (title, sp, saved) in enumerate(panels):
        x = 26 + k * 272
        f.text(x + 122, 20, title, 14, "f-ink", weight=700)
        f.line(x + 56, 54, x + 188, 54, role="ink", width=1.6)
        f.text(x + 50, 54, "0x1000", 11.5, "f-dim", anchor="end", mono=True)
        for i, addr in enumerate(rows):
            y = 57 + i * 36
            live = sp <= addr
            txt = "ra = 0000000c" if addr == 0xFFC and (saved or k == 2) else ""
            f.rect(x + 56, y, 132, 34, "f-data" if live else "f-io", 4, 'stroke-width="1.3"' + ("" if live else ' stroke-dasharray="4 4" opacity=".75"'))
            f.text(x + 122, y + 17, txt or ("没有用到" if live else ""), 12, "f-ink" if live and txt else "f-dim", mono=bool(txt), weight=700 if txt and live else 400)
            f.text(x + 50, y + 22, f"0x{addr:03x}", 11.5, "f-dim", anchor="end", mono=True)
        ysp = 54 if sp == 0x1000 else 57 + 4 * 36
        f.wire((x + 226, ysp), "h", x + 192, role="hot", width=2)
        f.text(x + 231, ysp, "sp", 13.5, "t-hot", mono=True, weight=700, anchor="start")
    f.text(420, 224, "栈向低地址生长：进入函数时 sp 减小，腾出自己的一块；返回之前加回去", 13, "f-ink2")
    f.text(420, 248, "归还不等于擦除：第三张图里旧的内容还在，只是不再归任何人，下一次调用会把它盖掉", 13, "f-ink2")
    return f


REGMAP = ["zero ra sp gp tp t0 t1 t2".split(), "s0 s1 a0 a1 a2 a3 a4 a5".split(), "a6 a7 s2 s3 s4 s5 s6 s7".split(), "s8 s9 s10 s11 t3 t4 t5 t6".split()]


@fig("isa_regs")
def regs():
    f = Fig(840, 300)
    f.text(420, 18, "32 个寄存器和它们的别名", 14, "f-ink", weight=700)
    cw, x0 = 92, 52
    for r, row in enumerate(REGMAP):
        for c, name in enumerate(row):
            role = "io" if name in ("zero", "gp", "tp") else "hot" if name == "sp" else "seq" if name == "ra" else {"a": "data", "t": "comb", "s": "mem"}[name[0]]
            x, y = x0 + c * cw, 38 + r * 44
            f.rect(x, y, cw - 5, 38, f"f-{role}", 6, 'stroke-width="1.3"')
            f.text(x + 8, y + 19, f"x{8 * r + c}", 11, "f-dim", anchor="start", mono=True)
            f.text(x + cw / 2 + 12, y + 19, name, 14, "f-ink", mono=True, weight=700)
    legend = [("data", "a0 – a7", "参数，a0 也放返回值"), ("comb", "t0 – t6", "临时值，调用之后就不能指望"), ("mem", "s0 – s11", "谁要用，谁先存、后还原"),
              ("seq", "ra", "返回地址"), ("hot", "sp", "栈指针，进来多少出去多少"), ("io", "zero  gp  tp", "恒为 0；另两个以后再用")]
    for i, (role, name, what) in enumerate(legend):
        x, y = 52 + (i % 3) * 262, 236 + (i // 3) * 36
        f.rect(x, y - 8, 16, 16, f"f-{role}", 4, 'stroke-width="1.3"')
        f.text(x + 24, y, name, 13, "f-ink", anchor="start", mono=True, weight=700)
        f.text(x + 24 + tw(name, 13, True) + 8, y, what, 11.5, "f-ink2", anchor="start")
    return f


@fig("isa_mmio")
def mmio():
    f = Fig(840, 250)
    f.text(420, 18, "同一条 sb，地址不同，去的地方就不同", 14, "f-ink", weight=700)
    cpu = f.box(40, 84, 130, 84, "处理器", "sb t2, 0(t0)", role="comb", size=15)
    dec = f.box(268, 84, 120, 84, "看地址", "决定交给谁", role="ctl", size=15)
    f.wire(cpu.r, "h", dec.x, role="data", bus=True)
    f.text(219, 112, "地址", 12, "t-data", weight=650)
    f.text(219, 142, "数据", 12, "t-data", weight=650)
    ram = f.box(500, 44, 180, 62, "RAM", "0x0000_0000 起 64 KiB", role="mem", size=14.5)
    uart = f.box(500, 146, 180, 62, "串口", "0x1000_0000", role="seq", size=14.5)
    f.wire((388, 126), "h", 444, "v", ram.cy, "h", ram.x, role="ctl")
    f.wire((388, 126), "h", 444, "v", uart.cy, "h", uart.x, role="ctl")
    f.text(692, 75, "记住这个字节", 12.5, "f-ink2", anchor="start")
    f.text(692, 168, "把这个字节", 12.5, "f-ink2", anchor="start")
    f.text(692, 187, "发到屏幕上", 12.5, "f-ink2", anchor="start")
    f.text(420, 234, "处理器分不出两者，它只管往地址上写。外面的电路给地址赋予了含义", 13, "f-ink2")
    return f


@fig("isa_name")
def name():
    f = Fig(840, 224)
    f.text(420, 20, "指令集的名字怎么读", 14, "f-ink", weight=700)
    parts = [("RV", "io", "RISC-V", ""), ("32", "seq", "寄存器 32 位", "也有 64"), ("I", "comb", "整数基础", "这一章"), ("M", "ctl", "乘除法", ""), ("A", "ctl", "原子操作", ""), ("C", "ctl", "16 位指令", ""),
             ("_Zicsr", "gold", "控制寄存器", ""), ("_Zifencei", "gold", "取指同步", "")]
    widths = [66, 66, 44, 44, 44, 44, 118, 160]
    x = (840 - sum(widths) - 7 * 8) / 2
    for (s, role, a, b), w in zip(parts, widths):
        f.rect(x, 48, w, 46, f"f-{role}", 7, 'stroke-width="1.4"')
        f.text(x + w / 2, 71, s, 20, "f-ink", mono=True, weight=700)
        x += w + 8
    xs, x = [], (840 - sum(widths) - 7 * 8) / 2
    for w in widths:
        xs.append(x + w / 2)
        x += w + 8
    for i, (s, role, a, b) in enumerate(parts):
        low = i in (2, 4)
        y = 118 if not low else 142
        f.wire((xs[i], 96), "v", y - 11, role=role, arrow=False, width=1.3)
        f.text(xs[i], y, a, 12, f"t-{role}", weight=650)
    f.brace(xs[2] - 22, xs[5] + 22, 160, "单个字母：常见的大扩展", up=False, role="ctl", size=12.5)
    f.brace(xs[6] - 59, xs[7] + 80, 160, "Z 开头的长名字，用下划线隔开", up=False, role="gold", size=12.5)
    f.text(420, 212, "读到不认识的字母，去手册的目录里找同名的那一章", 12.5, "f-ink2")
    return f
