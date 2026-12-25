"""《五级流水（上）》（pipe1）的手绘图。按实测数据画的几张（时空图、每段的深度、一条指令的旅程、陪跑的信号）在 gens/pipe1.py。"""
from figlib import Fig
from reg import fig

STEPS = [("取指", "io"), ("译码", "ctl"), ("执行", "comb"), ("访存", "mem"), ("写回", "seq")]


@fig("pipe1_idea")
def idea():
    """同样长的时间：单周期做完 3 条，流水线做完 11 条。画的是五段一样长的理想情形。"""
    f = Fig(860, 392)
    x0, w = 92, 50
    f.text(x0 - 12, 56, "单周期", 13.5, weight=650, anchor="end")
    for k in range(3):
        bx = x0 + k * 5 * w
        f.rect(bx + 2, 34, 5 * w - 4, 44, "f-io", 7, 'stroke-width="1.5"')
        for j, (name, role) in enumerate(STEPS):
            f.text(bx + (j + .5) * w, 56, name, 12, f"t-{role}", weight=650)
            if j:
                f.line(bx + j * w, 42, bx + j * w, 70, role="io", width=1, dash=True)
        f.text(bx + 2.5 * w, 20, f"第 {k + 1} 条：一个长周期", 12, "f-ink2")
    f.text(x0 - 12, 142, "流水线", 13.5, weight=650, anchor="end")
    rows, rh, y0 = 6, 31, 126
    f.rect(x0 + 4 * w - 1, y0 - 7, w + 2, 5 * rh + 6, "f-gold", 6, 'stroke-width="1.6" stroke-dasharray="5 4"')
    for i in range(rows):
        for j, (name, role) in enumerate(STEPS):
            f.box(x0 + (i + j) * w + 2, y0 + i * rh, w - 4, rh - 7, name, role=role, size=12, rx=5)
        f.text(x0 + (i + 5) * w + 8, y0 + i * rh + 12, f"第 {i + 1} 条", 12, "f-ink2", anchor="start")
    f.text(x0 + 6 * w + 60, y0 + rows * rh + 8, "……每个短周期都有一条走完", 12.5, "f-ink2", anchor="start")
    f.text(x0 + 4.5 * w, y0 + rows * rh + 12, "这个短周期里，五段各做着一条不同的指令", 12, "t-gold", weight=600)
    y = y0 + rows * rh + 40
    f.line(x0, y, x0 + 15 * w + 8, y, role="io", arrow=True, width=1.3)
    f.text(x0 + 15 * w, y + 16, "时间", 12, "f-dim", anchor="end")
    f.text(x0, y + 16, "同样长的时间：单周期做完 3 条，流水线做完 11 条", 13, weight=650, anchor="start")
    return f


def vreg(f, x, y, h, name, role="gold"):
    """竖着的级间寄存器：细长的一条，名字写在上面，底边带时钟三角。"""
    b = f.rect(x, y, 18, h, f"f-{role}", 4, 'stroke-width="1.8"')
    cx = x + 9
    f.raw(f'<path d="M{cx - 6:g},{y + h:g} L{cx:g},{y + h - 8:g} L{cx + 6:g},{y + h:g}" class="b-none s-{role}" stroke-width="1.5"/>')
    f.text(cx, y - 12, name, 12, f"t-{role}", weight=700)
    return b


@fig("pipe1_stages")
def stages():
    """五级流水的数据通路：四组级间寄存器把单周期的那张图切成五段。往回走的线只有两条。"""
    f = Fig(860, 452)
    y0, h = 72, 290
    regs = {"IF/ID": 208, "ID/EX": 412, "EX/MEM": 612, "MEM/WB": 772}
    for name, a, b in (("IF 取指", 0, 208), ("ID 译码", 226, 412), ("EX 执行", 430, 612), ("MEM 访存", 630, 772), ("WB 写回", 786, 860)):
        f.text((a + b) / 2, 14, name, 13.5, weight=700)
    for name, x in regs.items():
        vreg(f, x, y0, h, name)
    X = {k: (v, v + 18) for k, v in regs.items()}
    # ── IF ──
    pm = f.mux(8, 184, h=64, w=22, n=2, labels=["", ""], sel_top=False)
    f.text(19, pm["i"][0][1], "+4", 9.5, "t-ctl", weight=700)
    f.text(19, pm["i"][1][1], "跳", 9.5, "t-ctl", weight=700)
    pc = f.reg(44, 190, 42, 52, "PC", size=12.5, mono=True)
    im = f.box(112, 174, 80, 84, "指令", "存储器", role="mem", size=12.5)
    f.wire(pm["o"], "h", 43)
    f.wire(pc.r, "h", 111, role="data")
    ad = f.adder(116, 128, 13)
    f.dot(98, 216, "data")
    f.wire((98, 216), "v", 128, "h", 102, role="data")
    f.wire(ad["r"], "h", 146, "v", 100, "h", 2, "v", pm["i"][0][1], "h", 7, role="data")
    f.text(116, 154, "4", 11, mono=True, weight=700)
    f.wire(im.r, "h", X["IF/ID"][0], role="data")
    f.wire((98, 216), "v", 300, "h", X["IF/ID"][0], role="data")
    f.text(150, 290, "pc", 11, "f-dim", mono=True)
    # ── ID ──
    x = X["IF/ID"][1]
    dec = f.box(262, 82, 112, 36, "译码器", role="ctl", size=12.5)
    rf = f.box(262, 158, 112, 96, "寄存器堆", "两个读口，一个写口", role="seq", size=12.5)
    ig = f.box(306, 274, 68, 34, "立即数", role="comb", size=12)
    f.wire((x, 216), "h", 242, arrow=False, role="data")
    f.dot(242, 216, "data")
    f.wire((242, 216), "v", 100, "h", 261, role="data")
    f.wire((242, 216), "h", 261, role="data")
    f.wire((242, 216), "v", 291, "h", 305, role="data")
    f.wire((x, 330), "h", X["ID/EX"][0], role="data")
    f.text(350, 344, "pc、rd、funct3", 11, "f-dim")
    f.wire(dec.r, "h", X["ID/EX"][0], role="ctl")
    f.wire((374, 184), "h", X["ID/EX"][0], role="data")
    f.wire((374, 230), "h", X["ID/EX"][0], role="data")
    f.wire(ig.r, "h", X["ID/EX"][0], role="data")
    # ── EX ──
    x = X["ID/EX"][1]
    am = f.mux(466, 166, h=48, w=20, n=2, labels=["", ""])
    bm = f.mux(466, 226, h=48, w=20, n=2, labels=["", ""])
    al = f.alu(516, 160, w=56, h=118)
    cp = f.box(494, 114, 80, 30, "比较器", role="comb", size=12)
    f.wire((x, 184), "h", 465, role="data")
    f.wire((x, 198), "h", 465, role="data", width=1.2)
    f.text(437, 206, "pc", 11, "f-dim", mono=True)
    f.wire((x, 242), "h", 465, role="data")
    f.wire((x, 291), "h", 452, "v", 258, "h", 465, role="data")
    f.dot(444, 184, "data")
    f.wire((444, 184), "v", 123, "h", 493, role="data")
    f.dot(452, 242, "data")
    f.wire((452, 242), "v", 135, "h", 493, role="data")
    f.wire(am["o"], "h", 500, "v", al["a"][1], "h", 515, role="data")
    f.wire(bm["o"], "h", 500, "v", al["b"][1], "h", 515, role="data")
    f.wire(al["o"], "h", X["EX/MEM"][0], role="data")
    f.wire((452, 242), "v", 312, "h", X["EX/MEM"][0], role="data")
    f.text(540, 301, "要存的数", 11, "f-dim")
    f.wire((x, 100), "h", X["EX/MEM"][0], role="ctl")
    f.wire((x, 344), "h", X["EX/MEM"][0], role="data")
    f.text(520, 334, "rd、funct3", 11, "f-dim")
    # ── MEM ──
    x = X["EX/MEM"][1]
    dm = f.box(652, 206, 70, 124, "数据", "存储器", role="mem", size=12.5)
    f.wire((x, al["o"][1]), "h", 651, role="data")
    f.wire((x, 312), "h", 651, role="data")
    wm = f.mux(738, 180, h=74, w=20, n=2, labels=["", ""])
    f.dot(640, al["o"][1], "data")
    f.wire((640, al["o"][1]), "v", wm["i"][0][1], "h", 737, role="data")
    f.wire((722, wm["i"][1][1]), "h", 737, role="data")
    f.wire(wm["o"], "h", X["MEM/WB"][0], role="data")
    f.wire((x, 100), "h", X["MEM/WB"][0], role="ctl")
    f.wire((x, 344), "h", X["MEM/WB"][0], role="data")
    f.text(700, 354, "rd", 11, "f-dim", mono=True)
    f.text(521, 90, "控制信号也跟着走", 11.5, "t-ctl", weight=600)
    # ── 两条往回走的线 ──
    x = X["MEM/WB"][1]
    f.wire((x, wm["o"][1]), "h", 822, "v", 396, "h", 272, "v", 256, role="seq", width=2.6)
    f.wire((x, 344), "h", 806, "v", 384, "h", 290, "v", 256, role="seq", width=1.6)
    f.text(560, 412, "写回：wb_data 和 rd，送回 ID 段的寄存器堆", 12.5, "t-seq", weight=650)
    f.wire((574, 129), "h", 592, "v", 42, "h", 36, "v", 166, "h", 19, "v", 185, role="hot", width=2.6)
    f.text(300, 32, "改向：分支成立或跳转时，让 PC 改去目标地址", 12.5, "t-hot", weight=650)
    f.text(430, 438, "其余的线全部从左往右，每过一条竖条要等一个时钟沿", 12, "f-ink2")
    return f


@fig("pipe1_struct")
def struct():
    """三种 hazard 各抢的是什么。"""
    f = Fig(860, 214)
    cols = [("结构 hazard", "抢同一个零件", "io", ["两条指令在同一个周期", "要用同一个存储器口、", "同一个加法器"], "这颗处理器没有：", "每个零件只归一段用"),
            ("数据 hazard", "抢在写回之前读", "seq", ["后一条要读的寄存器，", "前一条还没有写回去，", "读到的是旧值"], "来自“写回”那条", "往回走的线"),
            ("控制 hazard", "抢在知道去向之前取", "hot", ["分支走到 EX 才知道", "跳不跳，后面两条", "已经取进来了"], "来自“改向”那条", "往回走的线")]
    for k, (name, sub, role, lines, why1, why2) in enumerate(cols):
        x = 14 + k * 284
        f.rect(x, 10, 264, 194, f"f-{role}", 10, 'stroke-width="1.5"')
        f.text(x + 132, 34, name, 15, weight=700)
        f.text(x + 132, 56, sub, 12, "f-ink2")
        for j, t in enumerate(lines):
            f.text(x + 132, 88 + j * 20, t, 12.5)
        f.line(x + 24, 146, x + 240, 146, role=role, width=1, dash=True)
        f.text(x + 132, 166, why1, 12.5, f"t-{role}" if role != "io" else "f-ink2", weight=650)
        f.text(x + 132, 185, why2, 12.5, f"t-{role}" if role != "io" else "f-ink2", weight=650)
    return f


@fig("pipe1_slot")
def slot():
    """延迟槽：同一段程序，在两种规矩下各执行哪几条。"""
    f = Fig(860, 238)
    prog = ["add  t0, t1, t2", "beq  a0, a1, over", "addi a2, a2, 1", "addi a3, a3, 1", "over: ……"]
    for k, (title, sub, mask) in enumerate((("没有延迟槽（RISC-V）", "分支立刻生效", [1, 1, 0, 0, 1]), ("有一个延迟槽（MIPS、SPARC）", "分支隔一条才生效", [1, 1, 1, 0, 1]))):
        x = 40 + k * 420
        f.text(x + 170, 20, title, 14, weight=700)
        f.text(x + 170, 40, sub + "；beq 成立时，执行打勾的这些", 12, "f-ink2")
        for i, (t, on) in enumerate(zip(prog, mask)):
            y = 58 + i * 34
            role = "hot" if on and i == 2 else "data" if on else "io"
            f.rect(x, y, 300, 28, f"f-{role}", 6, 'stroke-width="1.4"' + ("" if on else ' stroke-dasharray="5 4"'))
            f.text(x + 14, y + 14, t, 12.5, "f-ink" if on else "f-dim", anchor="start", mono=True, weight=600 if on else None)
            f.text(x + 322, y + 14, "✓" if on else "–", 14, f"t-{role}" if on else "f-dim", weight=700)
        if k:
            f.text(x + 292, 58 + 2 * 34 + 14, "延迟槽", 12, "t-hot", weight=700, anchor="end")
    return f
