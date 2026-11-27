"""第 9 章的手绘图：程序员眼里的处理器、六种指令格式、立即数的拼法、小端序、栈、工具流程。"""
from figlib import Fig
from reg import fig

# 字段的配色在全书保持一致
OPC, RD, F3, RS1, RS2, F7, IMM = "io", "seq", "ctl", "comb", "data", "ctl", "gold"


@fig("c09_model")
def model():
    f = Fig(800, 312)
    f.text(250, 20, "程序看得见的全部状态", 13.5, "f-ink", weight=700)
    # PC
    f.reg(40, 60, 120, 40, "PC", role="seq", size=14, mono=True)
    f.text(100, 118, "下一条指令的地址", 11.5, "f-ink2")
    # 寄存器
    names = [("x0", "zero", "恒为 0"), ("x1", "ra", "返回地址"), ("x2", "sp", "栈指针"), ("x3 – x9", "…", ""), ("x10", "a0", "参数 / 返回值"),
             ("x11 – x30", "…", ""), ("x31", "t6", "临时")]
    for i, (num, abi, what) in enumerate(names):
        y = 150 + i * 21
        f.rect(40, y, 120, 19, "f-io" if i == 0 else "f-seq", 3, 'stroke-width="1.2"')
        f.text(48, y + 10, num, 10.5, "f-ink", anchor="start", mono=True, weight=600)
        f.text(152, y + 10, abi, 10.5, "f-ink", anchor="end", mono=True, weight=700)
        if what:
            f.text(168, y + 10, what, 10.5, "f-ink2", anchor="start")
    f.text(100, 138, "32 个 32 位寄存器", 11.5, "f-ink2")
    # 存储器
    f.text(360, 52, "存储器：按字节编址", 11.5, "f-ink2")
    rows = [("0x0000_0000", "指令", "comb"), ("0x0000_0004", "指令", "comb"), ("0x0000_0008", "指令", "comb"), ("…", "⋮", "io"),
            ("0x0000_0100", "数据", "mem"), ("…", "⋮", "io"), ("0x0000_0FFC", "栈", "data")]
    for i, (addr, what, role) in enumerate(rows):
        y = 64 + i * 31
        f.rect(360, y, 110, 28, f"f-{role}", 4, 'stroke-width="1.3"')
        f.text(415, y + 14, what, 12, "f-ink", weight=600)
        f.text(352, y + 14, addr, 10.5, "f-dim", anchor="end", mono=True)
    f.text(415, 292, "指令和数据都是 32 位的字，住在同一个存储器里", 11.5, "f-ink2")
    # 循环
    cx, cy = 660, 168
    steps = [("取指", "按 PC 读出一条指令", cx, cy - 92, "comb"), ("译码", "它要做什么、用哪些寄存器", cx + 0, cy - 30, "ctl"),
             ("执行", "算出结果，读写存储器", cx, cy + 32, "data"), ("写回", "更新寄存器和 PC", cx, cy + 94, "seq")]
    for (name, sub, x, y, role), nxt in zip(steps, steps[1:] + [None]):
        f.box(x - 96, y - 22, 192, 44, name, sub, role=role, size=13.5)
        if nxt:
            f.wire((x, y + 22), "v", nxt[3] - 22, role="ink")
    f.wire((cx + 96, cy + 94), "h", cx + 122, "v", cy - 92, "h", cx + 96, role="ink")
    f.text(cx, 20, "处理器永远在重复这四步", 13.5, "f-ink", weight=700)
    f.line(520, 40, 520, 296, role="line", width=1.2, dash=True)
    return f


FORMATS = [
    ("R", "寄存器 ○ 寄存器", [(31, 25, "funct7", F7), (24, 20, "rs2", RS2), (19, 15, "rs1", RS1), (14, 12, "funct3", F3), (11, 7, "rd", RD), (6, 0, "opcode", OPC)]),
    ("I", "带 12 位立即数", [(31, 20, "imm[11:0]", IMM), (19, 15, "rs1", RS1), (14, 12, "funct3", F3), (11, 7, "rd", RD), (6, 0, "opcode", OPC)]),
    ("S", "存数", [(31, 25, "imm[11:5]", IMM), (24, 20, "rs2", RS2), (19, 15, "rs1", RS1), (14, 12, "funct3", F3), (11, 7, "imm[4:0]", IMM), (6, 0, "opcode", OPC)]),
    ("B", "条件分支", [(31, 31, "12", IMM), (30, 25, "imm[10:5]", IMM), (24, 20, "rs2", RS2), (19, 15, "rs1", RS1), (14, 12, "funct3", F3), (11, 8, "imm[4:1]", IMM),
                    (7, 7, "11", IMM), (6, 0, "opcode", OPC)]),
    ("U", "20 位高位立即数", [(31, 12, "imm[31:12]", IMM), (11, 7, "rd", RD), (6, 0, "opcode", OPC)]),
    ("J", "跳转", [(31, 31, "20", IMM), (30, 21, "imm[10:1]", IMM), (20, 20, "11", IMM), (19, 12, "imm[19:12]", IMM), (11, 7, "rd", RD), (6, 0, "opcode", OPC)]),
]


@fig("c09_formats")
def formats():
    f = Fig(800, 372)
    x0, bw = 112, 21
    for i, (name, what, fields) in enumerate(FORMATS):
        y = 30 + i * 56
        f.text(18, y + 10, f"{name} 型", 14.5, "f-ink", weight=700, anchor="start")
        f.text(18, y + 27, what, 10.5, "f-ink2", anchor="start")
        f.bits(x0, y, fields, bit_w=bw, h=32, size=12)
    # 一眼看出“不动”的字段
    for hi, lo, lab in ((19, 15, "rs1 永远在这里"), (11, 7, "rd 永远在这里"), (6, 0, "opcode")):
        xa, xb = x0 + (31 - hi) * bw, x0 + (32 - lo) * bw
        f.text((xa + xb) / 2, 362, lab, 10.5, "f-ink2")
    return f


@fig("c09_immb")
def immb():
    f = Fig(800, 300)
    x0, bw = 64, 21
    word = 0xFE535CE3

    def val(hi, lo):
        return format((word >> lo) & ((1 << (hi - lo + 1)) - 1), f"0{hi - lo + 1}b")

    f.text(400, 16, "机器码 0xfe535ce3，也就是 sum.s 里的 ble t0, t1, loop", 13, "f-ink", weight=650)
    top = f.bits(x0, 50, [(31, 31, "12", IMM, val(31, 31)), (30, 25, "imm[10:5]", IMM, val(30, 25)), (24, 20, "rs2", RS2, val(24, 20)), (19, 15, "rs1", RS1, val(19, 15)),
                          (14, 12, "funct3", F3, val(14, 12)), (11, 8, "imm[4:1]", IMM, val(11, 8)), (7, 7, "11", IMM, val(7, 7)), (6, 0, "opcode", OPC, val(6, 0))],
                 bit_w=bw, h=42, size=11.5)
    # 下面一行：拼好的 13 位立即数
    iw = 30
    ix = 400 - 13 * iw / 2
    pieces = [(12, 12, "1"), (11, 11, "1"), (10, 5, "111111"), (4, 1, "1100"), (0, 0, "0")]
    boxes = {}
    for hi, lo, v in pieces:
        px, pw = ix + (12 - hi) * iw, (hi - lo + 1) * iw
        f.rect(px, 190, pw, 34, "f-io" if lo == 0 and hi == 0 else "f-gold", 4, 'stroke-width="1.4"')
        f.text(px + pw / 2, 207, v, 13, "f-ink", mono=True, weight=700)
        f.text(px + pw / 2, 236, f"[{hi}]" if hi == lo else f"[{hi}:{lo}]", 10.5, "f-dim", mono=True)
        boxes[hi] = (px + pw / 2, 190)
    f.text(ix - 12, 207, "imm =", 13, "f-ink", weight=650, anchor="end")
    f.text(ix + 13 * iw + 12, 207, "= −8", 14, "f-ink", weight=700, anchor="start")
    f.text(boxes[0][0], 252, "恒为 0", 10.5, "f-ink2")
    # 连线：机器码里的四段 → 立即数里的四段
    for src, hi, role in ((top[0], 12, "gold"), (top[6], 11, "hot"), (top[1], 10, "gold"), (top[5], 4, "gold")):
        tx, ty = boxes[hi]
        mid = {12: 138, 10: 126, 11: 142, 4: 146}[hi]         # one track per wire: no two share a horizontal run
        f.wire((src.cx, src.y2), "v", mid, "h", tx, "v", ty, role=role, width=1.6 if hi != 11 else 2, radius=5)
    f.text(688, 124, "第 7 位绕到了第 11 位", 11, "t-hot", weight=650)
    f.text(400, 280, "符号位总是机器码的第 31 位；rs1、rs2、funct3 的位置和 S 型完全相同。代价是立即数被拆成了四段。", 11.5, "f-ink2")
    return f


@fig("c09_li")
def li():
    f = Fig(800, 236)
    f.text(400, 18, "li a0, 0xDEADBEEF：一条指令装不下 32 位立即数，拆成 lui + addi", 13, "f-ink", weight=650)

    def row(y, label, hi, lo, role_hi, role_lo, note=""):
        f.text(196, y + 15, label, 12.5, "f-ink", anchor="end", mono=True, weight=600)
        f.rect(210, y, 150, 30, f"f-{role_hi}", 4, 'stroke-width="1.4"')
        f.text(285, y + 15, hi, 14, "f-ink", mono=True, weight=700)
        f.rect(362, y, 90, 30, f"f-{role_lo}", 4, 'stroke-width="1.4"')
        f.text(407, y + 15, lo, 14, "f-ink", mono=True, weight=700)
        if note:
            f.text(466, y + 15, note, 11.5, "f-ink2", anchor="start")

    f.text(285, 44, "高 20 位", 10.5, "f-dim")
    f.text(407, 44, "低 12 位", 10.5, "f-dim")
    row(54, "想要的数", "DEADB", "EEF", "gold", "gold", "低 12 位的最高位是 1")
    row(104, "lui a0, 0xDEADC", "DEADC", "000", "seq", "io", "高 20 位要多加 1")
    row(140, "addi a0, a0, -273", "FFFFF", "EEF", "hot", "seq", "0xEEF 符号扩展后是 −273，高位全是 1")
    f.line(204, 178, 452, 178, role="ink", width=1.4)
    row(186, "相加", "DEADB", "EEF", "gold", "gold", "多加的 1 正好被 FFFFF 抵消")
    return f


@fig("c09_endian")
def endian():
    f = Fig(800, 250)
    f.text(400, 16, "bytes.s 的数据段：8 个字节，地址从左到右递增", 13, "f-ink", weight=650)
    data = ["78", "56", "34", "12", "80", "00", "00", "80"]
    cw, x0, y0 = 62, 152, 62
    bs = f.cells(x0, y0, data, cw=cw, h=38, role="mem", size=15)
    for i, b in enumerate(bs):
        f.text(b.cx, y0 - 12, f"+{i}", 11, "f-dim", mono=True)
    f.text(x0 - 12, y0 + 19, "val:", 12.5, "f-ink", mono=True, weight=700, anchor="end")
    # lw
    f.brace(bs[0].x + 3, bs[3].x2 - 3, y0 + 46, up=False, role="data")
    f.text((bs[0].x + bs[3].x2) / 2, y0 + 72, "lw a3, 0(t0)", 12, "f-ink", mono=True, weight=700)
    f.text((bs[0].x + bs[3].x2) / 2, y0 + 92, "0x12345678", 13, "t-data", mono=True, weight=700)
    f.text((bs[0].x + bs[3].x2) / 2, y0 + 112, "低地址放的是最低的那个字节", 11, "f-ink2")
    # lb / lbu
    f.brace(bs[4].x + 3, bs[4].x2 - 3, y0 + 46, up=False, role="hot")
    f.text(bs[4].cx + 6, y0 + 72, "lb / lbu 4(t0)", 12, "f-ink", mono=True, weight=700)
    f.text(bs[4].cx + 6, y0 + 92, "lb：0xFFFFFF80", 12, "t-hot", mono=True, weight=700)
    f.text(bs[4].cx + 6, y0 + 110, "lbu：0x00000080", 12, "t-hot", mono=True, weight=700)
    # lh
    f.brace(bs[6].x + 3, bs[7].x2 - 3, y0 + 46, up=False, role="seq")
    f.text(bs[7].cx + 14, y0 + 72, "lh a2, 6(t0)", 12, "f-ink", mono=True, weight=700)
    f.text(bs[7].cx + 14, y0 + 92, "0xFFFF8000", 13, "t-seq", mono=True, weight=700)
    f.text(400, 226, "带 u 的指令在高位补 0，不带 u 的把读到的最高位复制到高位（符号扩展）。存储器里的内容是同一个。", 11.5, "f-ink2")
    return f


@fig("c09_stack")
def stack():
    f = Fig(800, 250)
    panels = [("调用 quad 之前", 0x1000, None), ("quad 运行期间", 0xFF0, "ra: 0000000c"), ("quad 返回之后", 0x1000, None)]
    rows = [0xFFC, 0xFF8, 0xFF4, 0xFF0]
    for k, (title, sp, saved) in enumerate(panels):
        x = 40 + k * 256
        f.text(x + 105, 18, title, 13.5, "f-ink", weight=700)
        f.line(x + 40, 50, x + 170, 50, role="ink", width=1.6)
        f.text(x + 34, 50, "0x1000", 10.5, "f-dim", anchor="end", mono=True)
        for i, addr in enumerate(rows):
            y = 53 + i * 34
            live = sp <= addr
            txt = saved if (addr == 0xFFC and saved) else ""
            f.rect(x + 40, y, 130, 32, "f-data" if live else "f-io", 4, 'stroke-width="1.3"' + ("" if live else ' stroke-dasharray="4 4"'))
            f.text(x + 105, y + 16, txt or ("（空着）" if live else ""), 12, "f-ink" if txt else "f-dim", mono=bool(txt), weight=700 if txt else 400)
            f.text(x + 34, y + 20, f"0x{addr:03x}", 10, "f-dim", anchor="end", mono=True)
        ysp = 50 + (0x1000 - sp) // 4 * 34 + (2 if sp != 0x1000 else 0)
        f.wire((x + 214, ysp), "h", x + 176, role="hot", width=1.8)
        f.text(x + 219, ysp, "sp", 12.5, "t-hot", mono=True, weight=700, anchor="start")
    f.text(400, 222, "栈向低地址生长：进入函数时 sp 减小，腾出自己的一块；返回前加回去，原样还给调用者。", 11.5, "f-ink2")
    return f


@fig("c09_flow")
def flow():
    f = Fig(800, 200)
    src = f.box(24, 70, 120, 56, "sum.s", "汇编源程序", role="io", size=14, mono=True)
    asm = f.box(196, 70, 124, 56, "rvasm", "随课汇编器", role="ctl", size=14, mono=True)
    hexf = f.box(372, 70, 120, 56, "sum.hex", "机器码，每行一个字", role="mem", size=14, mono=True)
    sim = f.box(560, 24, 214, 56, "rvsim", "指令集模拟器：标准答案", role="comb", size=14, mono=True)
    cpu = f.box(560, 118, 214, 56, "你写的 CPU", "$readmemh 装进存储器", role="seq", size=14)
    f.wire(src.r, "h", asm.x, role="ink")
    f.wire(asm.r, "h", hexf.x, role="ink")
    f.dot(526, 98, "ink")
    f.wire(hexf.r, "h", 526, "v", sim.cy, "h", sim.x, role="ink")
    f.wire((526, 98), "v", cpu.cy, "h", cpu.x, role="ink")
    f.wire((667, 80), "v", 118, role="hot", both=True, width=2)
    f.text(680, 99, "逐条对照（第 11 章）", 11.5, "t-hot", weight=650, anchor="start")
    f.text(258, 150, "本章", 11.5, "f-ink2")
    f.text(667, 190, "第 10 章起", 11.5, "f-ink2")
    return f
