"""《双发射》（dual）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("dual-dag")
def dag():
    """vadd.s 一圈的相关图：按最早能开始的周期分列。"""
    f = Fig(860, 262)
    X = [18, 238, 458, 678]
    for k, x in enumerate(X):
        f.rect(x - 8, 30, 180, 222, "f-paper", 10, 'stroke-width="1" stroke-dasharray="4 4"')
        f.text(x + 82, 14, f"第 {k + 1} 个周期", 13, "f-ink2", weight=650)
    first = [("lw t0, 0(a1)", "mem"), ("lw t1, 0(a2)", "mem"), ("addi a1, a1, 4", "comb"), ("addi a2, a2, 4", "comb"), ("addi a3, a3, 4", "comb"), ("addi a0, a0, -1", "comb")]
    b = {s: f.box(X[0], 40 + i * 35, 164, 28, s, role=r, size=12, mono=True) for i, (s, r) in enumerate(first)}
    add = f.box(X[2], 57, 164, 28, "add t2, t0, t1", role="comb", size=12, mono=True)
    sw = f.box(X[3], 57, 164, 28, "sw t2, 0(a3)", role="mem", size=12, mono=True)
    bn = f.box(X[1], 215, 164, 28, "bnez a0, loop", role="ctl", size=12, mono=True)
    f.wire(b["lw t0, 0(a1)"].r, "h", 436, "v", 66, "h", X[2] - 1, role="data")
    f.wire(b["lw t1, 0(a2)"].r, "h", 436, "v", 76, "h", X[2] - 1, role="data")
    f.wire(add.r, "h", X[3] - 1, role="data")
    f.wire(b["addi a0, a0, -1"].r, "h", X[1] - 1, role="data")
    f.text(X[1] + 82, 112, "取数的结果要两个周期", 12, "f-ink2")
    return f


@fig("dual-path")
def path():
    """五段流水线并排放两条：哪些零件要两份，哪些还是一份。"""
    f = Fig(862, 372)
    ya, yb, hh = 92, 236, 56                                              # 0 号槽、1 号槽两行的位置
    mid = (ya + yb + hh) / 2
    for x, w, name in ((8, 190, "IF"), (214, 172, "ID"), (408, 142, "EX"), (572, 128, "MEM"), (722, 130, "WB")):
        f.rect(x, 40, w, 300, "f-paper", 10, 'stroke-width="1" stroke-dasharray="4 4"')
        f.text(x + w / 2, 24, name, 14, "f-ink", weight=700)
    f.text(8, 358, "蓝：每个槽一份　　绿：只有一份，两个槽商量着用　　橙：存东西的，寄存器堆的口多了一倍", 12, "f-ink2", anchor="start")
    # IF
    pc = f.reg(20, mid - 24, 54, 48, "PC")
    im = f.box(90, ya, 96, yb + hh - ya, "指令\n存储器", role="mem", size=13)
    f.wire(pc.r, "h", 89, role="data")
    f.text(138, ya + 24, "64 位", 11.5, "f-ink2")
    f.text(138, yb + 34, "一次两条", 11.5, "f-ink2")
    # 队列 → 译码 → 配对规则
    q = [f.cells(222, y, [("", "seq")], cw=30, h=26)[0] for y in (ya + 15, ya + 53, yb - 23, yb + 15)]
    f.text(237, ya - 14, "队列", 12, "t-seq", weight=650)
    f.wire((186, ya + 28), "h", 221, role="data", bus=True)
    f.wire((186, yb + 28), "h", 221, role="data", bus=True)
    d0 = f.box(278, ya, 96, hh, "译码器", "0 号槽，老的", role="comb", size=13)
    d1 = f.box(278, yb, 96, hh, "译码器", "1 号槽，新的", role="comb", size=13)
    ru = f.box(286, mid - 19, 80, 38, "配对规则", role="ctl", size=12.5)
    f.wire(q[0].r, "h", 277, role="data")
    f.wire((252, yb + 28), "h", 277, role="data")
    f.wire(d0.b, "v", ru.y - 1, role="ctl")
    f.wire(d1.t, "v", ru.y2 + 1, role="ctl")
    # EX
    a0 = f.box(432, ya, 94, hh, "ALU、分支", role="comb", size=13)
    a1 = f.box(432, yb, 94, hh, "ALU、分支", role="comb", size=13)
    md = f.box(432, mid - 19, 94, 38, "乘除部件", role="mem", size=12.5)
    for d, a in ((d0, a0), (d1, a1)):
        f.wire(d.r, "h", a.x - 1, role="data", bus=True)
    # MEM
    me = f.box(588, mid - 44, 98, 44, "访存口", role="mem", size=13)
    cs = f.box(588, mid + 8, 98, 36, "CSR、trap", role="mem", size=12.5)
    f.wire(a0.r, "h", 637, "v", me.y - 1, role="data")
    f.wire(a1.r, "h", 637, "v", cs.y2 + 1, role="data")
    # WB
    rf = f.box(738, ya + 4, 100, yb + hh - ya - 8, "寄存器堆\n4 读 2 写", role="seq", size=13)
    f.wire((660, me.y - 1), "v", ya + 28, "h", rf.x - 1, role="seq")
    f.wire((660, cs.y2 + 1), "v", yb + 28, "h", rf.x - 1, role="seq")
    # forwarding
    f.wire((700, ya + 28), "v", 62, "h", 479, "v", ya - 1, role="gold", width=2)
    f.wire((700, yb + 28), "v", 322, "h", 479, "v", yb + hh + 1, role="gold", width=2)
    f.text(590, 54, "forwarding：4 个操作数，各有 4 个来源", 12, "t-gold", weight=650)
    del md, im
    return f


@fig("dual-fetch")
def fetch():
    """有没有队列：同样五条指令，取一对走一对要 4 个周期，重新配对只要 3 个。"""
    f = Fig(860, 300)
    f.text(6, 18, "五条指令。A 和 B 不能一起走，其余相邻的都可以", 13, "f-ink", weight=650, anchor="start")
    x = 392
    for k, (a, b) in enumerate((("A", "B"), ("C", "D"), ("E", ""))):
        f.cells(x + k * 104, 4, [(a, "hot" if a == "A" else "data"), (b, "hot" if b == "B" else "data" if b else "io")], cw=44, h=28)
        f.text(x + k * 104 + 44, 46, f"第 {k + 1} 块", 11.5, "f-ink2")

    def table(x0, title, sub, rows, role):
        f.text(x0, 80, title, 13.5, f"t-{role}", weight=700, anchor="start")
        f.text(x0, 100, sub, 12, "f-ink2", anchor="start")
        for j, h in enumerate(("周期", "队列里", "送走")):
            f.text(x0 + (24, 160, 330)[j], 126, h, 12, "f-dim", weight=650)
        for i, (inside, go) in enumerate(rows):
            y = 142 + i * 36
            f.text(x0 + 24, y + 14, str(i + 1), 12.5, "f-ink2", mono=True, weight=650)
            for k in range(4):
                has = k < len(inside)
                gone = has and k < len(go)
                f.rect(x0 + 72 + k * 46, y, 42, 28, "f-" + (("gold" if gone else "data") if has else "paper"), 5, 'stroke-width="1.3"' + ("" if has else ' stroke-dasharray="3 3"'))
                if has:
                    f.text(x0 + 93 + k * 46, y + 14, inside[k], 13, "f-ink", mono=True, weight=700)
            f.text(x0 + 330, y + 14, " ".join(go), 13.5, "t-gold", mono=True, weight=700)
    table(6, "取一对走一对", "这一块走完了，才取下一块", [("AB", "A"), ("B", "B"), ("CD", "CD"), ("E", "E")], "hot")
    table(446, "队列有 4 格，随时重新配对", "B 留在队头，和后面取来的 C 配成一对", [("AB", "A"), ("BCD", "BC"), ("DE", "DE")], "mem")
    f.line(428, 70, 428, 290, role="io", width=1, dash=True)
    return f


@fig("dual-fwd")
def fwd():
    """forwarding 网络：操作数的个数 × 来源的个数。"""
    f = Fig(860, 318)

    def net(x0, y0, ops, srcs, title):
        cw, rh = 62, 40
        f.text(x0 + len(srcs) * cw / 2, y0 - 62, title, 13.5, "f-ink", weight=700)
        for j, (s, seg) in enumerate(srcs):
            cx = x0 + j * cw + cw / 2
            f.text(cx, y0 - 36, seg, 11, "f-ink2")
            f.text(cx, y0 - 19, s, 11.5, "t-seq", weight=650)
            f.line(cx, y0 - 8, cx, y0 + (len(ops) - 1) * rh + 20, role="seq", width=1.6)
        for i, o in enumerate(ops):
            y = y0 + i * rh + 12
            f.text(x0 - 10, y, o, 11.5, "f-ink", anchor="end")
            f.line(x0, y, x0 + len(srcs) * cw + 14, y, role="data", width=1.6, arrow=True)
            for j in range(len(srcs)):
                f.rect(x0 + j * cw + cw / 2 - 11, y - 9, 22, 18, "f-comb", 4, 'stroke-width="1.4"')
                f.text(x0 + j * cw + cw / 2, y, "=?", 10.5, "t-comb", mono=True, weight=700)
    net(100, 88, ["rs1", "rs2"], [("新", "MEM 段"), ("旧", "WB 段")], "单发射：2 × 2 = 4 个比较器")
    net(476, 88, ["0 号槽 rs1", "0 号槽 rs2", "1 号槽 rs1", "1 号槽 rs2"], [("1 号槽", "MEM 段"), ("0 号槽", "MEM 段"), ("1 号槽", "WB 段"), ("0 号槽", "WB 段")], "双发射：4 × 4 = 16 个比较器")
    f.wire((500, 262), "h", 724, role="gold", width=1.8)
    f.text(612, 278, "从左往右，结果从新到旧；对上几个，用最左边的", 12, "t-gold", weight=600)
    f.text(6, 304, "每个交点：比较两个 5 位的寄存器编号，再加上选择器的一路 32 位输入", 12, "f-ink2", anchor="start")
    return f


@fig("dual-older")
def older():
    """一对里有一条出了事，另一条怎么办。"""
    f = Fig(860, 236)
    cases = [("0 号槽猜错了方向", ("做完", "mem"), ("作废：走错了路", "hot")),
             ("0 号槽引发异常", ("不做，记下异常", "gold"), ("作废：当作没来过", "hot")),
             ("1 号槽引发异常", ("做完", "mem"), ("不做，记下异常", "gold")),
             ("来了中断", ("作废：回来再做", "hot"), ("作废：回来再做", "hot"))]
    for k, (title, a, b) in enumerate(cases):
        x = 6 + k * 215
        f.rect(x, 34, 202, 150, "f-paper", 10, 'stroke-width="1.2"')
        f.text(x + 101, 18, title, 13.5, "f-ink", weight=700)
        for j, (what, role) in enumerate((a, b)):
            y = 50 + j * 64
            f.text(x + 14, y + 26, f"{j}", 15, "f-ink2", mono=True, weight=700, anchor="start")
            f.box(x + 34, y, 154, 52, what, role=role, size=12.5)
    f.text(430, 210, "记住一句话就够了：程序里靠前的先算数。它没事，才轮到后面那条", 13, "t-gold", weight=650)
    return f
