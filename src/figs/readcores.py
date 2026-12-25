"""《读懂工业级的开源处理器》（readcores）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("readcores_steps")
def steps():
    """六个步骤，标在一颗“随便什么处理器”上"""
    f = Fig(860, 330)
    f.group(136, 40, 566, 250, "一颗陌生的核", role="io", size=12.5)
    # 主干：下一条 pc → pc → 取指 → 级间寄存器 → 执行 → 提交
    m = f.mux(172, 142, 84, 38, n=3, labels=["+4", "跳", "trap"])
    pc = f.reg(228, 160, 48, 48, "pc", size=13, mono=True)
    f.wire(m["o"], "h", pc.x)
    fet = f.box(302, 156, 76, 56, "取指", role="mem", size=13.5)
    f.wire(pc.r, "h", fet.x)
    r1 = f.reg(402, 146, 34, 76, "", role="seq")
    f.wire(fet.r, "h", r1.x)
    exe = f.box(462, 146, 96, 76, "译码\n执行", role="comb", size=13.5)
    f.wire(r1.r, "h", exe.x)
    r2 = f.reg(584, 146, 34, 76, "", role="seq")
    f.wire(exe.r, "h", r2.x)
    com = f.box(640, 156, 50, 56, "写回", role="data", size=13)
    f.wire(r2.r, "h", com.x)
    # 改方向的线绕回去
    f.wire((exe.cx, exe.y2), "v", 262, "h", 160, "v", m["i"][1][1], "h", m["i"][1][0], role="data")
    f.text(330, 252, "跳到哪里", 11.5, "t-data")
    # 停和冲
    ctl = f.box(390, 62, 160, 38, "停多久？作废谁？", role="ctl", size=12.5)
    f.wire((419, 100), "v", 146, role="ctl")
    f.wire((520, 100), "v", 120, "h", 601, "v", 146, role="ctl")
    # 外面
    bus = f.box(18, 156, 92, 56, "总线", "时钟、复位", role="mem", size=13.5)
    f.wire(bus.r, "h", 136, both=True)
    ref = f.box(746, 156, 100, 56, "标准答案", "逐条核对", role="gold", size=13.5)
    f.wire(com.r, "h", ref.x, role="data")
    for x, y, n in ((123, 140, "1"), (189, 128, "2"), (419, 238, "3"), (568, 74, "4"), (665, 140, "5"), (718, 204, "6")):
        f.badge(x, y, n, role="hot")
    f.text(430, 312, "① 端口和参数　② 下一条 pc 从哪来　③ 指令走到了哪几个寄存器　④ 停和冲　⑤ 提交点　⑥ 跑起来看", 12.5, "f-ink2")
    return f


@fig("readcores_socket")
def socket():
    """转接头的位置"""
    f = Fig(860, 300)
    cores = [("PicoRV32", "mem_valid / ready"), ("SERV", "Wishbone"), ("Hazard3", "AHB"), ("Ibex", "req / gnt")]
    for i, (n, bus) in enumerate(cores):
        y = 34 + i * 58
        b = f.box(20, y, 150, 44, n, bus, role="comb", size=13.5)
        a = f.box(212, y, 104, 44, "转接头", role="ctl", size=13)
        f.wire(b.r, "h", a.x, both=True)
        f.wire(a.r, "h", 352, both=True, role="data")
    f.text(264, 278, "每颗核一个，二三十行", 11.5, "f-ink2")
    f.group(352, 26, 488, 236, "测试台 tb/sim.cpp：对谁都一样", role="io", size=12.5)
    mem = f.box(384, 60, 170, 62, "存储器和串口", "latency 可以调", role="mem", size=13.5)
    ret = f.box(384, 172, 170, 62, "退休口", "pc、机器码、写了什么", role="data", size=13.5)
    iss = f.box(630, 60, 180, 62, "ISS", "同一个程序，算出标准答案", role="gold", size=14)
    cmp_ = f.box(630, 172, 180, 62, "逐条核对", "不一致，当场停下", role="hot", size=13.5)
    f.wire(ret.r, "h", cmp_.x, role="data")
    f.wire(iss.b, "v", cmp_.y, role="gold")
    f.wire((554, 91), "h", 592, "v", 190, "h", 630, role="mem")
    f.text(608, 142, "读写\n过什么", 11, "t-mem", lh=1.25)
    return f


@fig("readcores_pico")
def pico():
    """PicoRV32 的主状态机"""
    f = Fig(860, 340)
    fetch = f.state(110, 150, "fetch", "写回上一条", r=44, role="seq", start=True)
    ld1 = f.state(330, 150, "ld_rs1", "读寄存器", r=42, role="data")
    trap = f.state(330, 276, "trap", "停机", r=32, role="hot")
    f.arc(fetch, ld1, "译码好了", bend=0)
    f.arc(ld1, trap, "", bend=0)
    f.text(276, 226, "不认识的指令", 11.5, "f-ink2", anchor="end")
    f.text(276, 243, "ebreak", 11.5, "f-ink2", anchor="end", mono=True)
    col = [("exec", "运算、分支、jalr", "一次加法", 46, "comb"), ("shift", "移位", "每次 1 位或 4 位", 122, "comb"),
           ("ldmem", "取数", "发地址，等数据", 198, "mem"), ("stmem", "存数", "发数据，等应答", 274, "mem")]
    for name, why, sub, y, role in col:
        bx = f.box(560, y - 26, 150, 52, name, sub, role=role, size=13.5, mono=True)
        f.wire((372, 150), "h", 420, "v", y, "h", 560)
        f.text(490, y - 11, why, 11.5, "f-ink2")
        f.wire(bx.r, "h", 780, role="seq", arrow=False)
    f.wire((780, 46), "v", 322, "h", 110, "v", 194, role="seq")
    f.text(600, 334, "做完：回到 fetch，写回和下一条的译码挤在同一个周期里", 11.5, "t-seq")
    f.text(110, 76, "jal 在这里就跳走了", 11.5, "t-seq")
    return f


@fig("readcores_serv")
def serv():
    """SERV：所有的数都排着队，从一个 1 位的加法器前面走过"""
    f = Fig(860, 330)

    def shifter(x, y, name, hot, role):
        cs = f.cells(x, y, [("31", role), ("30", role), "…", "…", ("2", role), ("1", role), (hot, "hot")], cw=30, h=30, role="io", size=11.5)
        f.text(x, y - 14, name, 12.5, "f-ink", anchor="start", weight=650)
        return cs
    a = shifter(40, 60, "寄存器堆（一片 RAM）送出 rs1", "0", "mem")
    b = shifter(40, 140, "rs2，或者移位寄存器里的立即数", "0", "data")
    pc = shifter(40, 246, "pc：o_ibus_adr，也是一个移位寄存器", "0", "seq")
    add = f.box(380, 78, 128, 92, "1 位全加器", "和、进位", role="comb", size=14)
    f.wire(a[-1].r, "h", 330, "v", 104, "h", add.x, role="mem")
    f.wire(b[-1].r, "h", 330, "v", 144, "h", add.x, role="data")
    cy = f.reg(424, 26, 42, 36, "进位", size=11.5)
    f.wire((508, 100), "h", 530, "v", 44, "h", 466, role="comb")
    f.wire((424, 44), "h", 400, "v", 78, role="comb")
    rd = f.cells(600, 109, [("新", "hot"), "…", "…", ("2", "mem"), ("1", "mem"), ("0", "mem")], cw=32, h=30, role="io", size=11.5)
    f.text(600, 95, "结果从高位端进，32 个周期排满", 12.5, "f-ink", anchor="start", weight=650)
    f.wire((508, 124), "h", 600, role="comb")
    add2 = f.box(380, 238, 128, 46, "pc + 4", "又一个 1 位加法器", role="comb", size=13)
    f.wire(pc[-1].r, "h", add2.x, role="seq")
    f.wire((444, 284), "v", 306, "h", 24, "v", 261, "h", 40, role="seq")
    cnt = f.box(600, 226, 192, 62, "计数器", "现在做到第几位", role="ctl", size=14)
    f.wire((696, 226), "v", 196, "h", 444, "v", 170, role="ctl", dash=True)
    f.text(574, 186, "第 0 位进位清零，第 31 位收工", 11.5, "t-ctl")
    f.text(236, 318, "每个周期往右移一位：最低位出去，算好的新 pc 从最高位进来", 11.5, "t-seq")
    return f


@fig("readcores_hazard3")
def hazard3():
    """Hazard3 的三级流水和两条总线的两拍"""
    f = Fig(860, 340)
    for x, w, t, sub in ((20, 230, "F：取指", "地址跑在 pc 前面"), (262, 330, "X：译码 + 执行", "访存地址也在这里给出"), (604, 236, "M：访存 + 写回", "读数据在这里收下")):
        f.group(x, 34, w, 200, t, role="io", size=12.5)
        f.text(x + w / 2, 222, sub, 11.5, "f-ink2")
    fa = f.reg(40, 92, 86, 52, "fetch_addr", size=11.5, mono=True)
    fifo = f.box(150, 92, 80, 52, "两个字的\n队列", role="mem", size=12)
    f.wire(fa.r, "h", fifo.x)
    cir = f.reg(284, 92, 52, 52, "fd_cir", size=11.5, mono=True)
    f.wire(fifo.r, "h", cir.x)
    sel = f.mux(386, 86, 66, 28, n=3, labels=["堆", "M", "回"])
    f.wire(cir.r, "h", 362, "v", sel["i"][0][1], "h", 386)
    alu = f.alu(446, 74, w=58, h=92)
    f.wire(sel["o"], "h", 432, "v", alu["a"][1], "h", 446)
    f.text(400, 168, "forwarding", 11, "t-ctl", weight=650)
    xm = f.reg(536, 92, 44, 52, "xm_*", size=11.5, mono=True)
    f.wire((504, 120), "h", xm.x)
    al = f.box(640, 92, 84, 52, "对齐\n符号扩展", role="comb", size=12)
    f.wire(xm.r, "h", al.x)
    mw = f.reg(772, 92, 48, 52, "mw_*", size=11.5, mono=True)
    f.wire(al.r, "h", mw.x)
    f.wire((558, 92), "v", 60, "h", 376, "v", sel["i"][1][1], "h", 386, role="hot")
    f.wire((796, 92), "v", 50, "h", 368, "v", sel["i"][2][1], "h", 386, role="hot")
    f.wire((475, 156), "v", 186, "h", 83, "v", 144, role="data")
    f.text(180, 178, "跳转目标，当拍就去取", 11.5, "t-data")
    # 两拍
    f.text(24, 262, "AHB", 12.5, "f-ink", anchor="start", weight=700)
    for x, w, t, r in ((262, 330, "地址拍：地址、读还是写、多大", "data"), (604, 236, "数据拍：写数据、读数据", "mem")):
        f.rect(x, 252, w, 30, f"f-{r}", 6)
        f.text(x + w / 2, 267, t, 12.5)
    f.text(440, 310, "一次访存分两拍，正好压在两级流水上：地址拍在 X，数据拍在 M，中间不用再加寄存器", 12, "f-ink2")
    return f


@fig("readcores_ibex")
def ibex():
    """Ibex：两级，或者三级"""
    f = Fig(860, 330)
    f.group(20, 34, 262, 220, "IF", role="io", size=12.5)
    f.group(296, 34, 330, 220, "ID / EX", role="io", size=12.5)
    f.group(640, 34, 200, 220, "WB（可选）", role="io", size=12.5)
    m = f.mux(42, 92, 84, 38, n=3, labels=["顺", "跳", "trap"])
    f.text(40, 194, "fetch_addr_n", 11, "t-ctl", mono=True, weight=650, anchor="start")
    q = f.box(98, 104, 92, 60, "预取队列", "几个字", role="mem", size=13)
    f.wire(m["o"], "h", q.x)
    ex = f.box(206, 112, 62, 44, "16 → 32", role="comb", size=11.5, mono=True)
    f.wire(q.r, "h", ex.x)
    ir = f.reg(310, 96, 62, 76, "instr\npc_id_o", size=11, mono=True)
    f.wire(ex.r, "h", ir.x)
    dec = f.box(392, 62, 86, 40, "译码器", role="ctl", size=13)
    rf = f.box(392, 122, 86, 50, "寄存器堆", role="seq", size=13)
    f.wire((372, 122), "h", 382, "v", 82, "h", 392, arrow=True)
    f.wire((372, 147), "h", 392)
    alu = f.alu(504, 96, w=54, h=84)
    f.wire(rf.r, "h", 492, "v", alu["a"][1], "h", 504)
    f.wire(dec.r, "h", 531, "v", 105, role="ctl")
    lsu = f.box(504, 200, 104, 38, "LSU", role="mem", size=13)
    f.wire((531, 171), "v", 200)
    f.wire((558, 138), "h", 592, "v", 22, "h", 30, "v", m["i"][1][1], "h", 42, role="data")
    f.text(330, 14, "跳转目标", 11.5, "t-data")
    wb = f.reg(664, 104, 62, 60, "rf_wdata", size=11, mono=True)
    f.wire((592, 138), "h", 664)
    f.wire((726, 134), "h", 800, "v", 290, "h", 435, "v", 172, role="seq")
    f.text(640, 304, "写回；没有第三级的时候，从 ALU 直接写", 11.5, "t-seq")
    f.wire(lsu.r, "h", 760, "v", 134, role="mem", arrow=True)
    f.text(690, 208, "读数据", 11.5, "t-mem")
    return f


@fig("readcores_big")
def big():
    """同一把尺子上的流水级"""
    rows = [
        ("Hazard3", "顺序，3 级", [("取指", 0, 2, "seq"), ("译码 / 执行", 2, 6, "comb"), ("访存 / 写回", 8, 3, "mem")]),
        ("core_sys", "顺序，5 级", [("取指", 0, 2, "seq"), ("译码", 2, 1, "ctl"), ("执行", 7, 1, "comb"), ("访存", 8, 1, "mem"), ("写回", 9, 2, "data")]),
        ("CVA6", "顺序发射，6 级", [("算 pc", 0, 1, "seq"), ("取指", 1, 1, "seq"), ("译码", 2, 1, "ctl"), ("发射，记分板", 5, 2, "gold"), ("执行", 7, 2, "comb"), ("提交", 9, 2, "data")]),
        ("BOOM", "乱序，10 步并成 7 级", [("取指", 0, 2, "seq"), ("译码", 2, 1, "ctl"), ("改名", 3, 1, "hot"), ("分派", 4, 1, "hot"), ("发射", 5, 1, "gold"), ("读寄存器", 6, 1, "gold"), ("执行", 7, 1, "comb"),
                                   ("访存", 8, 1, "mem"), ("写回", 9, 1, "data"), ("提交", 10, 1, "data")]),
    ]
    f = Fig(860, 320)
    x0, cw, rh = 178, 60.5, 44
    for i, (name, sub, cells) in enumerate(rows):
        y = 30 + i * 62
        f.text(20, y + 14, name, 14, "f-ink", anchor="start", weight=700)
        f.text(20, y + 33, sub, 11.5, "f-ink2", anchor="start")
        for t, at, n, role in cells:
            f.rect(x0 + at * cw + 2, y, n * cw - 4, rh, f"f-{role}", 6)
            f.text(x0 + at * cw + n * cw / 2, y + rh / 2, t, 12)
    f.brace(x0 + 3 * cw + 2, x0 + 7 * cw - 2, 282, "乱序的核多出来的部分", up=False, role="hot")
    return f
