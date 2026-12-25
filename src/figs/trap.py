"""《异常、中断与特权级》（trap）的手绘图。"""
from figlib import Fig
from reg import fig


def strip(f, x, y, lines, w, hot=None, good=None, rh=25):
    """一段代码，每行一格；返回 {行号: (左, 中线, 右)}。hot 是出事的那一行，good 是回来以后的那一行。"""
    pos = {}
    for k, t in enumerate(lines):
        yy = y + k * rh
        cls = "f-hot" if k == hot else "f-mem" if k == good else "f-paper"
        f.rect(x, yy, w, rh - 3, cls, 4, 'stroke-width="1.1"')
        f.text(x + 10, yy + (rh - 3) / 2, t, 11.8, "f-ink", anchor="start", mono=True, weight=700 if k in (hot, good) else None)
        pos[k] = (x, yy + (rh - 3) / 2, x + w)
    return pos


@fig("trap_flow")
def flow():
    f = Fig(860, 300)
    for x0, title, main, hand, hot, good, note in (
            (8, "异常：这条指令自己的事", ["li   a0, 1", "ecall", "addi a0, a0, 100", "…"], ["csrr s0, mcause", "…", "csrw mepc, t1", "mret"], 1, 2,
             "mepc 记下 ecall 的地址，\nhandler 把它加 4 再返回"),
            (442, "中断：和正在执行谁无关", ["addi a0, a0, 1", "blt  s1, t2, loop", "…", ""], ["sb   t4, 0(t3)", "…", "addi s1, s1, 1", "mret"], 1, 1,
             "mepc 记下被顶掉的那条，\n回来以后从它重新开始")):
        f.text(x0 + 205, 14, title, 14, "f-ink", weight=700)
        f.text(x0 + 80, 42, "主程序", 12.5, "f-ink2", weight=650)
        f.text(x0 + 330, 42, "handler（地址在 mtvec 里）", 12.5, "f-ink2", weight=650)
        a = strip(f, x0, 58, [t for t in main if t], 160, hot=hot, good=good if good != hot else None)
        b = strip(f, x0 + 250, 58, hand, 160)
        f.wire((a[hot][2], a[hot][1] - 4), "h", x0 + 205, "v", b[0][1], "h", b[0][0], role="hot", width=2.2)
        f.text(x0 + 205, 66 - 12, "进 trap", 12, "t-hot", weight=700)
        back = a[good][1] + (5 if good == hot else 0)
        f.wire((b[3][0], b[3][1]), "h", x0 + 222, "v", back, "h", a[good][2], role="mem", width=2.2)
        f.text(x0 + 232, b[3][1] + 20, "mret", 12, "t-mem", weight=700, mono=True)
        f.note(x0 + 98, 186, note, role="gold", size=12, w=196)
    f.line(430, 6, 430, 208, width=0.8, cls="f-dash")
    f.text(12, 232, "进 trap 的那个周期，硬件一次写完这几个寄存器：", 12.5, "f-ink", anchor="start", weight=700)
    x = 12
    for name, what, role in (("mepc", "从哪里来", "comb"), ("mcause", "为什么来", "comb"), ("mtval", "附带的信息", "comb"),
                             ("mstatus", "关中断，记下原样", "ctl"), ("pc", "换成 mtvec", "seq")):
        f.rect(x, 246, 160, 46, f"f-{role}", 7, 'stroke-width="1.3"')
        f.text(x + 80, 260, name, 13, f"t-{role}", mono=True, weight=700)
        f.text(x + 80, 279, what, 11.8, "f-ink")
        x += 169
    return f


@fig("trap_csrbits")
def csrbits():
    """四个带位段的 CSR。低 13 位逐位画，高位并成一格，好让编号相同的位上下对齐。"""
    f = Fig(860, 330)
    x0, wide, w = 104, 138, 46
    X = lambda b: x0 + wide + (12 - b) * w                                  # noqa: E731
    for b in range(13):
        f.text(X(b) + w / 2, 12, str(b), 11, "f-dim", mono=True)
    f.text(x0 + wide / 2, 12, "31 – 13", 11, "f-dim", mono=True)

    def row(y, name, sub, named, high="0", hrole="io"):
        f.text(x0 - 12, y + 10, name, 13.5, "f-ink", anchor="end", mono=True, weight=700)
        f.text(x0 - 12, y + 27, sub, 11.2, "f-ink2", anchor="end")
        f.rect(x0, y, wide, 36, f"f-{hrole}", 4, 'stroke-width="1.2"' + ('' if hrole != "io" else ' opacity=".7"'))
        f.text(x0 + wide / 2, y + 18, high, 12, "f-ink2", mono=high.isascii())
        done = set()
        for (hi, lo), (lab, role) in named.items():
            f.rect(X(hi), y, (hi - lo + 1) * w, 36, f"f-{role}", 4, 'stroke-width="1.5"')
            f.text(X(hi) + (hi - lo + 1) * w / 2, y + 18, lab, 12, f"t-{role}", mono=lab.isascii(), weight=700)
            done |= set(range(lo, hi + 1))
        for b in range(13):
            if b not in done:
                f.rect(X(b), y, w, 36, "f-io", 4, 'stroke-width="1" opacity=".55"')
                f.text(X(b) + w / 2, y + 18, "0", 12, "f-dim", mono=True)
    row(26, "mstatus", "总开关在这里", {(12, 11): ("MPP = 11", "io"), (7, 7): ("MPIE", "ctl"), (3, 3): ("MIE", "ctl")})
    row(78, "mie", "每种一个开关", {(11, 11): ("MEIE", "comb"), (7, 7): ("MTIE", "comb"), (3, 3): ("MSIE", "comb")})
    row(130, "mip", "谁在请求", {(11, 11): ("MEIP", "hot"), (7, 7): ("MTIP", "hot"), (3, 3): ("MSIP", "hot")})
    for b, t in ((11, "外部"), (7, "定时器"), (3, "软件")):
        f.text(X(b) + w / 2, 182, t, 12, "f-ink", weight=650)
    y = 214
    f.text(x0 - 12, y + 10, "mcause", 13.5, "f-ink", anchor="end", mono=True, weight=700)
    f.text(x0 - 12, y + 27, "为什么来", 11.2, "f-ink2", anchor="end")
    f.rect(x0, y, 64, 36, "f-hot", 4, 'stroke-width="1.5"')
    f.text(x0 + 32, y + 18, "31", 12, "t-hot", mono=True, weight=700)
    f.rect(x0 + 64, y, 13 * w + wide - 64, 36, "f-comb", 4, 'stroke-width="1.4"')
    f.text(x0 + 64 + (13 * w + wide - 64) / 2, y + 18, "编号：第 31 位是 1 时是中断的编号（3、7、11），是 0 时是异常的编号", 12.5, "f-ink")
    y = 272
    f.text(x0 - 12, y + 10, "mtvec", 13.5, "f-ink", anchor="end", mono=True, weight=700)
    f.text(x0 - 12, y + 27, "去哪里", 11.2, "f-ink2", anchor="end")
    f.rect(x0, y, wide + 11 * w, 36, "f-seq", 4, 'stroke-width="1.4"')
    f.text(x0 + (wide + 11 * w) / 2, y + 18, "handler 的地址，第 31 – 2 位（地址是 4 的倍数，最低两位总是 0，省下来另作他用）", 12.5, "f-ink")
    f.rect(X(1), y, 2 * w, 36, "f-ctl", 4, 'stroke-width="1.5"')
    f.text(X(1) + w, y + 18, "模式", 12, "t-ctl", weight=700)
    f.text(X(0) + w, 321, "00 直接，01 向量", 11.2, "f-ink2", anchor="end")
    return f


@fig("trap_mstatus")
def mstatus():
    f = Fig(840, 176)

    def state(x, title, mpie, mie, what):
        f.text(x + 66, 14, title, 13, "f-ink", weight=700)
        for k, (n, v) in enumerate((("MPIE", mpie), ("MIE", mie))):
            on = n == "MIE" and v == "1"
            f.rect(x + 66 * k, 32, 66, 52, "f-mem" if on else "f-ctl", 6, 'stroke-width="1.5"')
            f.text(x + 66 * k + 33, 46, n, 11.2, "t-mem" if on else "t-ctl", mono=True, weight=700)
            f.text(x + 66 * k + 33, 68, v, 16, "f-ink", mono=True, weight=700)
        f.text(x + 66, 100, what, 12, "f-ink2")
    state(16, "主程序", "—", "1", "可以被打断")
    state(354, "handler", "1", "0", "不会再被打断")
    state(692, "回到主程序", "1", "1", "又可以被打断")
    for x1, x2, name, words, role in ((148, 354, "进 trap", "MPIE ← MIE\nMIE ← 0", "hot"), (486, 692, "mret", "MIE ← MPIE\nMPIE ← 1", "mem")):
        f.wire((x1 + 6, 58), "h", x2 - 6, role=role, width=2.2)
        f.text((x1 + x2) / 2, 42, name, 13, f"t-{role}", weight=700, mono=name.isascii())
        f.text((x1 + x2) / 2, 84, words, 12, "f-ink2", mono=True)
    f.text(420, 146, "MPIE 的 P 是 previous：它记着“进来之前开关是什么样”。只有一格，所以只记得住一层；\n要在 handler 里再允许中断，得先把它存到别处去。", 12.5, "f-ink")
    return f


@fig("trap_precise")
def precise():
    f = Fig(840, 236)
    names = [("IF", "第 n + 3 条", "io"), ("ID", "第 n + 2 条", "ctl"), ("EX", "第 n + 1 条", "comb"), ("MEM", "第 n 条", "hot"), ("WB", "第 n − 1 条", "mem")]
    x0, w, gap = 40, 134, 22
    X = lambda k: x0 + k * (w + gap)                                        # noqa: E731
    for k, (st, who, role) in enumerate(names):
        dead = k < 3
        f.rect(X(k), 62, w, 62, f"f-{role}", 8, 'stroke-width="1.6"' + (' opacity=".5" stroke-dasharray="5 4"' if dead else ""))
        f.text(X(k) + w / 2, 82, st, 13.5, f"t-{role}", mono=True, weight=700)
        f.text(X(k) + w / 2, 105, who, 12.5, "f-ink")
        if dead:
            f.text(X(k) + w - 15, 76, "✕", 15, "t-hot", weight=700)
        if k < 4:
            f.wire((X(k) + w, 93), "h", X(k + 1), role="ink")
    f.text(X(3) + w / 2, 42, "它出了异常", 13, "t-hot", weight=700)
    f.brace(X(0), X(2) + w, 134, "比它年轻：寄存器堆和存储器都还没碰过，作废就行", up=False, role="hot", size=12.5)
    f.brace(X(4), X(4) + w, 134, "比它老：照常写回", up=False, role="mem", size=12.5)
    f.wire((X(3) + w / 2, 124), "v", 204, "h", 16, "v", 93, "h", X(0), role="hot", width=2.2)
    f.text(300, 219, "下一个周期从 mtvec 取指", 12.5, "t-hot", weight=650)
    f.text(420, 14, "第 n 条指令走到 MEM 段的那个周期。流水线里从右到左，越往左越年轻", 12.5, "f-ink2")
    return f


@fig("trap_carry")
def carry():
    f = Fig(860, 268)
    w, gap, x0 = 148, 22, 14
    X = lambda k: x0 + k * (w + gap)                                        # noqa: E731
    heads = [("IF", "io"), ("ID", "ctl"), ("EX", "comb"), ("MEM", "hot"), ("WB", "mem")]
    finds = {1: [("2", "不认识的机器码"), ("11", "ecall"), ("3", "ebreak")], 2: [("0", "跳转目标没对齐")], 3: [("4", "取数地址没对齐"), ("6", "存数地址没对齐"), ("2", "没有这个 CSR")]}
    for k, (st, role) in enumerate(heads):
        f.rect(X(k), 24, w, 30, f"f-{role}", 7, 'stroke-width="1.5"')
        f.text(X(k) + w / 2, 39, st, 13.5, f"t-{role}", mono=True, weight=700)
        for i, (n, t) in enumerate(finds.get(k, [])):
            y = 80 + i * 26
            f.badge(X(k) + 14, y, n, role="hot", r=10.5)
            f.text(X(k) + 32, y, t, 12.2, "f-ink", anchor="start", mono=t.isascii())
    f.text(X(0) + w / 2, 80, "指令刚取进来，\n还不知道是什么", 12, "f-ink2")
    f.text(X(4) + w / 2, 80, "走到这里的\n都不会再出事", 12, "f-ink2")
    for k in range(4):
        f.wire((X(k) + w, 39), "h", X(k + 1), role="ink")
    y = 172
    f.wire((X(1) + w / 2, 146), "v", y, "h", X(3) + 14, role="hot", width=2.2)
    f.wire((X(2) + w / 2, 98), "v", y, role="hot", width=2.2, arrow=False)
    f.dot(X(2) + w / 2, y, "hot")
    f.text(X(1) + w / 2 + 132, y + 16, "exc、cause、tval 跟着指令走", 12.2, "t-hot", weight=650)
    b = f.box(X(3) + 14, 158, 120, 40, "决定", role="hot", size=14)
    f.wire((X(3) + w / 2, 144), "v", 158, role="hot", width=2.2)
    f.wire((X(3) + w / 2, 236), "v", b.y2, role="gold", width=2.2)
    f.text(X(3) + w / 2, 250, "中断请求", 12.5, "t-gold", weight=700)
    f.wire(b.r, "h", X(4) + 22, role="hot", width=2.2)
    f.text(X(4) + 28, 178, "改 PC、写 CSR、\n作废后三条", 12.2, "f-ink", anchor="start")
    return f


@fig("trap_clint")
def clint():
    f = Fig(860, 300)
    f.group(12, 26, 330, 214, "CLINT：处理器外面的一个外设", role="io")
    mt = f.reg(30, 50, 120, 46, "mtime", "每个周期加 1", size=13, mono=True)
    mc = f.reg(30, 110, 120, 46, "mtimecmp", "程序写", size=13, mono=True)
    ms = f.reg(30, 178, 120, 46, "msip", "程序写，1 位", size=13, mono=True)
    ge = f.box(206, 82, 70, 44, "≥ ?", role="comb", size=16)
    f.wire(mt.r, "h", 180, "v", 94, "h", ge.x)
    f.wire(mc.r, "h", 180, "v", 114, "h", ge.x)
    f.group(446, 26, 402, 214, "处理器", role="io")
    lines = [("irq_timer", 104, "mie.MTIE", ge.r), ("irq_software", 164, "mie.MSIE", (150, 201)), ("irq_external", 216, "mie.MEIE", (380, 216))]
    ands = {}
    for name, y, en, src in lines:
        g = f.gate("and", 590, y - 14, s=0.86, role="ctl")
        ands[name] = g
        ay, by = g["a"][1], g["b"][1]
        if name == "irq_software":
            f.wire(ms.r, "h", 366, "v", ay, "h", g["a"][0], role="hot", width=2, arrow=False)
        elif name == "irq_timer":
            f.wire(ge.r, "h", 366, "v", ay, "h", g["a"][0], role="hot", width=2, arrow=False)
        else:
            f.wire((366, ay), "h", g["a"][0], role="hot", width=2, arrow=False)
        f.text(374, ay - 10, name, 11.5, "t-hot", mono=True, weight=700, anchor="start")
        f.text(520, by + 5, en, 11.5, "t-ctl", mono=True, weight=700)
        f.wire((556, by), "h", g["b"][0], role="ctl", arrow=False)
    f.text(354, 278, "从别的外设来，见《外设、DMA 与中断控制器》", 11.5, "f-ink2", anchor="start")
    f.wire((366, 268), "v", ands["irq_external"]["a"][1], role="hot", width=2, arrow=False)
    o = f.gate("or", 676, 146, s=0.9, role="ctl")
    for name, frac in (("irq_timer", 0), ("irq_software", None), ("irq_external", 1)):
        ox, oy = ands[name]["o"]
        ty = o["a"][1] if frac == 0 else o["b"][1] if frac == 1 else 161
        f.wire((ox, oy), "h", 652 if frac is not None else 664, "v", ty, "h", o["a"][0] + 2, role="hot", width=2, arrow=False)
    last = f.gate("and", 752, 142, s=0.95, role="ctl")
    f.wire(o["o"], "h", 734, "v", last["a"][1], "h", last["a"][0], role="hot", width=2, arrow=False)
    f.text(770, 206, "mstatus.MIE", 11.5, "t-ctl", mono=True, weight=700)
    f.wire((742, 196), "v", last["b"][1], "h", last["b"][0], role="ctl", arrow=False)
    f.wire(last["o"], "h", 840, role="hot", width=2.4)
    f.text(800, 128, "响应", 13, "t-hot", weight=700)
    f.text(430, 8, "三个条件同时成立才响应：有人在请求，这一种被允许，总开关开着", 12.5, "f-ink2")
    return f


@fig("trap_vector")
def vector():
    f = Fig(840, 262)
    f.text(190, 12, "直接模式（mtvec 最低两位 = 00）", 13.5, "f-ink", weight=700)
    f.text(620, 12, "向量模式（mtvec 最低两位 = 01）", 13.5, "f-ink", weight=700)
    for i, (t, role) in enumerate((("异常", "io"), ("软件中断 3", "comb"), ("定时器中断 7", "comb"))):
        y = 54 + i * 58
        a = f.box(14, y, 116, 34, t, role=role, size=12.5)
        f.wire(a.r, "h", 168, "v", 118 + (i - 1) * 10, "h", 216, role="hot")
        b = f.box(440, y, 116, 34, t, role=role, size=12.5)
        ty = {0: 48, 1: 118, 2: 204}[i]
        f.wire(b.r, "h", 584 + i * 9, "v", ty, "h", 640, role="hot")
    f.box(216, 88, 150, 60, "同一个入口", "先读 mcause 看是谁", role="ctl", size=13)
    f.text(291, 178, "省地方，也简单；\n每次都要花几条指令认人", 12, "f-ink2")
    rows = [("基址 + 0", "j on_exception", "ctl"), ("+ 4、+ 8", "…", "io"), ("+ 12", "j on_soft", "ctl"), ("+ 16 … + 24", "…", "io"), ("+ 28", "j on_timer", "ctl")]
    for i, (addr, ins, role) in enumerate(rows):
        y = 34 + i * 38 + (0 if i < 2 else 0)
        f.rect(710, y, 122, 30, f"f-{role}", 4, 'stroke-width="1.3"')
        f.text(771, y + 15, ins, 12, "f-ink", mono=True, weight=650 if role == "ctl" else None)
        f.text(702, y + 15, addr, 11, "f-dim", anchor="end", mono=addr.isascii())
    f.text(560, 246, "第 n 种中断从 基址 + 4n 进来，每格正好放一条跳转；异常仍然都走第 0 格", 12, "f-ink2")
    return f


@fig("trap_priv")
def priv():
    f = Fig(840, 292)
    f.rect(16, 28, 380, 92, "f-hot", 10, 'stroke-width="1.5"')
    f.text(34, 48, "M 态（机器模式）", 14, "t-hot", anchor="start", weight=700)
    f.text(34, 72, "能执行全部指令，能读写全部 CSR，能碰全部地址", 12.5, "f-ink", anchor="start")
    f.text(34, 97, "住在这里的：启动代码、trap 的 handler、操作系统内核", 12.5, "f-ink2", anchor="start")
    f.rect(16, 176, 380, 92, "f-comb", 10, 'stroke-width="1.5"')
    f.text(34, 196, "U 态（用户模式）", 14, "t-comb", anchor="start", weight=700)
    f.text(34, 220, "碰 M 态的 CSR、执行 mret：一律算非法指令", 12.5, "f-ink", anchor="start")
    f.text(34, 245, "住在这里的：应用程序", 12.5, "f-ink2", anchor="start")
    f.wire((130, 176), "v", 122, role="hot", width=2.4)
    f.text(120, 148, "ecall、异常、中断", 12.5, "t-hot", anchor="end", weight=700)
    f.wire((280, 120), "v", 174, role="mem", width=2.4)
    f.text(292, 148, "mret", 13, "t-mem", anchor="start", weight=700, mono=True)
    f.text(630, 40, "硬件在 mstatus.MPP 里记着“从哪一级来的”", 12.8, "f-ink", weight=700)
    rows = [["", "进 trap", "mret"], ["特权级", ("升到 M", "hot"), ("变成 MPP 记的那一级", "mem")], ["MPP", ("← 原来的特权级", "ctl"), ("← U", "ctl")], ["中断开关", ("MPIE ← MIE，MIE ← 0", "ctl"), ("MIE ← MPIE", "ctl")],
            ["pc", ("mepc ← pc，pc ← mtvec", "seq"), ("pc ← mepc", "seq")]]
    f.grid(424, 62, rows, [70, 186, 150], rh=34, size=12)
    f.text(630, 254, "进门只有一扇：要升到 M 态，只能通过 trap，\n而 trap 之后执行哪段代码由 mtvec 说了算", 12.5, "f-ink2")
    return f


@fig("trap_panorama")
def panorama():
    f = Fig(860, 326)
    f.text(140, 12, "只有 M 态", 13.5, "f-ink", weight=700)
    f.text(420, 12, "M + U", 13.5, "f-ink", weight=700)
    f.text(716, 12, "M + S + U", 13.5, "f-ink", weight=700)
    cols = [(18, 244), (298, 244), (578, 274)]
    for x, w in cols:
        f.rect(x, 28, w, 226, "f-paper", 10, 'stroke-width="1" opacity=".8"')
    f.box(34, 190, 212, 48, "一个程序", "自己就是全部", role="hot", size=13.5)
    f.box(314, 190, 212, 48, "内核：M 态", "handler、调度、驱动", role="hot", size=13.5)
    f.box(314, 60, 98, 48, "应用", "U 态", role="comb", size=13)
    f.box(428, 60, 98, 48, "应用", "U 态", role="comb", size=13)
    f.wire((420, 108), "v", 188, role="hot", width=2, both=True)
    f.text(432, 148, "ecall / mret", 12, "t-hot", anchor="start", mono=True, weight=650)
    f.box(594, 196, 242, 42, "固件：M 态", None, role="hot", size=13.5)
    f.box(594, 124, 242, 46, "操作系统内核：S 态", "页表、进程、驱动", role="ctl", size=13.5)
    f.box(594, 48, 114, 46, "应用", "U 态", role="comb", size=13)
    f.box(722, 48, 114, 46, "应用", "U 态", role="comb", size=13)
    f.wire((652, 94), "v", 122, role="hot", width=2, both=True)
    f.wire((652, 170), "v", 194, role="hot", width=2, both=True)
    f.text(664, 109, "委托给 S 态的 trap", 11.8, "t-hot", anchor="start", weight=650)
    f.text(664, 183, "没有委托的才到 M 态", 11.8, "t-hot", anchor="start", weight=650)
    for (x, w), a, b in zip(cols, ("单片机、这一章的 core_trap", "小内核、嵌入式系统", "Linux 发行版、手机、服务器"),
                            ("硬件：几个 m 开头的 CSR", "再加：特权级一位、MPP、PMP", "再加：一套 s 开头的 CSR、虚拟内存")):
        f.text(x + w / 2, 276, a, 12.8, "f-ink", weight=650)
        f.text(x + w / 2, 300, b, 12, "f-ink2")
    f.wire((266, 140), "h", 294, role="io")
    f.wire((546, 140), "h", 574, role="io")
    return f


@fig("trap_lockstep")
def lockstep():
    f = Fig(840, 262)
    f.text(112, 12, "处理器（有周期）", 13.5, "f-ink", weight=700)
    f.text(676, 12, "模拟器（只有指令，没有周期）", 13.5, "f-ink", weight=700)
    rows = ["addi a0, a0, 1", "blt  s1, t2, loop", "lui  t3, 0x10000", "li   t4, '.'"]
    a = strip(f, 20, 34, rows, 184, hot=2, rh=44)
    b = strip(f, 584, 34, rows, 184, hot=2, rh=44)
    f.pill(258, a[2][1], "I7", role="hot", mono=True, solid=True)
    f.wire((276, a[2][1]), "h", 580, role="hot", width=2.4)
    f.text(428, a[2][1] - 12, "这是定时器中断 handler 的第一条，你也在这里进", 12.3, "t-hot", weight=700)
    for k in (0, 1, 3):
        f.wire((a[k][2] + 8, a[k][1]), "h", b[k][0] - 8, both=True, role="mem", width=1.8)
        f.text(394, a[k][1] - 11, "地址、写回的值、写存储器：都要一样" if k == 0 else "照旧逐条比较", 12.3, "t-mem", weight=600)
    f.text(420, 238, "模拟器听处理器的只有一件事：中断在哪条指令之前进来。进来之后 mepc、mcause、mstatus 变成什么，\n由模拟器自己算；等程序去读它们，两边就又比上了。", 12.5, "f-ink")
    return f
