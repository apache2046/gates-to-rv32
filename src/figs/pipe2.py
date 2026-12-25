"""《五级流水（下）》（pipe2）的手绘图。时空图、快照、错误表和数据图按实测画，在 gens/pipe2.py。"""
from figlib import Fig
from figs.pipe1 import vreg
from reg import fig


@fig("pipe2_forward")
def forward():
    """两条 forwarding 的路：ALU 的每个操作数前面多了一个三选一。"""
    f = Fig(860, 392)
    y0, h = 74, 216
    for x, name in ((84, "ID/EX"), (508, "EX/MEM"), (712, "MEM/WB")):
        vreg(f, x, y0, h, name)
    for x, st, insn, role in ((296, "EX 段", "addi t1, t0, 1", "comb"), (618, "MEM 段", "li t0, 5", "mem"), (794, "WB 段", "更早的一条", "seq")):
        f.text(x, 14, st, 13.5, weight=700)
        f.text(x, 34, insn, 12, f"t-{role}", mono=insn.isascii(), weight=650)
    a = f.mux(214, 84, h=78, w=28, n=3, labels=["", "", ""])
    b = f.mux(214, 184, h=78, w=28, n=3, labels=["", "", ""])
    al = f.alu(396, 96, w=66, h=142)
    imm = f.mux(306, 206, h=52, w=22, n=2, labels=["", ""])
    # 平时的路：从 ID/EX 来
    f.wire((102, a["i"][0][1]), "h", 213, role="data")
    f.wire((102, b["i"][0][1]), "h", 213, role="data")
    f.text(136, a["i"][0][1] - 11, "rs1_data", 11, "f-dim", mono=True)
    f.text(136, b["i"][0][1] - 11, "rs2_data", 11, "f-dim", mono=True)
    f.wire(a["o"], "h", 372, "v", al["a"][1], "h", 395, role="data", width=2.2)
    f.wire(b["o"], "h", 284, "v", imm["i"][0][1], "h", 305, role="data")
    f.wire((102, 276), "h", 284, "v", imm["i"][1][1], "h", 305, role="data")
    f.text(120, 265, "imm", 11, "f-dim", mono=True)
    f.wire(imm["o"], "h", 372, "v", al["b"][1], "h", 395, role="data")
    f.wire(al["o"], "h", 507, role="data", width=2.2)
    f.text(296, 112, "真正用的 rs1", 11, "f-ink2")
    # MEM → EX
    y = al["o"][1]
    f.wire((526, y), "h", 711, role="data")
    f.box(584, 176, 76, 44, "数据存储器", role="mem", size=12)
    f.dot(552, y, "gold")
    f.wire((552, y), "v", 324, "h", 192, "v", a["i"][1][1], "h", 213, role="gold", width=2.6)
    f.dot(192, b["i"][1][1], "gold")
    f.wire((192, b["i"][1][1]), "h", 213, role="gold", width=2.6)
    f.text(370, 313, "MEM → EX：ex_mem.result", 12.5, "t-gold", weight=700)
    # WB → EX
    f.wire((730, y), "h", 768, "v", 358, "h", 174, "v", a["i"][2][1], "h", 213, role="seq", width=2.6)
    f.dot(174, b["i"][2][1], "seq")
    f.wire((174, b["i"][2][1]), "h", 213, role="seq", width=2.6)
    f.text(370, 347, "WB → EX：mem_wb.wb_data", 12.5, "t-seq", weight=700)
    f.text(806, y - 12, "要写回", 11.5, "f-ink2", anchor="middle")
    f.text(806, y + 4, "的结果", 11.5, "f-ink2", anchor="middle")
    f.text(430, 381, "寄存器堆里还是旧值，可是新值已经在后面的级间寄存器里了", 12, "f-ink2")
    return f


@fig("pipe2_bypass")
def bypass():
    """寄存器堆内部的先写后读。"""
    f = Fig(800, 214)
    f.group(212, 22, 366, 174, "寄存器堆", role="seq")
    st = f.box(246, 108, 116, 62, "32 个寄存器", "时钟沿才更新", role="seq", size=13)
    m = f.mux(486, 78, h=86, w=30, n=2, labels=["", ""])
    f.text(501, m["i"][0][1], "1", 11, "t-ctl", weight=700, mono=True)
    f.text(501, m["i"][1][1], "0", 11, "t-ctl", weight=700, mono=True)
    f.text(24, 62, "WB 段那条", 12.5, "t-seq", anchor="start", weight=650)
    f.text(24, 80, "wdata = 5，waddr = t0", 12, "f-ink2", anchor="start")
    f.wire((166, 70), "h", 466, "v", m["i"][0][1], "h", 485, role="seq", width=2.4)
    f.dot(232, 70, "seq")
    f.wire((232, 70), "v", 126, "h", 245, role="seq")
    f.text(350, 58, "正在写的值，直接绕过去", 12, "t-seq", weight=650)
    f.wire((362, 135), "h", 485, role="data")
    f.text(424, 122, "存着的旧值", 11.5, "f-ink2")
    f.wire((501, 186), "v", 160, role="ctl", dash=True)
    f.text(400, 186, "写的和读的是同一个寄存器？", 11.5, "t-ctl", weight=600)
    f.wire(m["o"], "h", 640, role="data", width=2.4)
    f.text(650, 112, "ID 段那条", 12.5, "t-ctl", anchor="start", weight=650)
    f.text(650, 130, "读 t0，得到 5", 12, "f-ink2", anchor="start")
    return f


@fig("pipe2_loaduse")
def loaduse():
    """取数后马上用：数什么时候有，什么时候要。"""
    f = Fig(860, 260)
    role = {"IF": "io", "ID": "ctl", "EX": "comb", "MEM": "mem", "WB": "seq"}
    cw, rh = 62, 34

    def row(x0, y, name, stages, start):
        f.text(x0 + start * cw - 10, y + rh / 2 - 3, name, 12, "f-ink", mono=True, weight=650, anchor="end")
        out = {}
        for k, s in enumerate(stages):
            x = x0 + (start + k) * cw
            nm = s.strip("*")
            f.rect(x + 2, y, cw - 4, rh - 6, f"f-{role[nm]}", 5, 'stroke-width="1.5"' + (' stroke-dasharray="4 3"' if s.endswith("*") else ""))
            f.text(x + cw / 2, y + rh / 2 - 3, nm, 12, f"t-{role[nm]}", mono=True, weight=700)
            out[s] = (x + 2, y)
        return out

    f.text(200, 16, "不等：来不及", 14, weight=700)
    f.text(640, 16, "等一个周期：刚好", 14, weight=700)
    a = row(76, 58, "lw t1", ["IF", "ID", "EX", "MEM", "WB"], 0)
    b = row(76, 112, "addi t2, t1", ["IF", "ID", "EX", "MEM"], 1)
    f.dot(a["MEM"][0] + cw - 4, 86 + 6, "hot", r=4.5)
    f.wire((a["MEM"][0] + cw - 4, 92), "to", b["EX"][0] + 2, 110, role="hot", width=2.4)
    f.text(76 + 3 * cw, 164, "数到这个周期的末尾才读出来，", 12, "t-hot", weight=600)
    f.text(76 + 3 * cw, 182, "而 addi 在它的开头就要用", 12, "t-hot", weight=600)
    f.line(430, 10, 430, 206, role="io", width=1, dash=True)
    c = row(500, 58, "lw t1", ["IF", "ID", "EX", "MEM", "WB"], 0)
    d = row(500, 112, "addi", ["IF", "ID", "ID*", "EX"], 1)
    f.wire((c["WB"][0] + 24, 86), "v", 110, role="gold", width=2.4)
    f.dot(c["MEM"][0] + cw - 4, 72, "mem", r=4.5)
    f.text(500 + 2.9 * cw, 164, "ID 里多待一个周期，数已经在 MEM/WB 里，", 12, "t-gold", weight=600)
    f.text(500 + 2.9 * cw, 182, "forwarding 就送得到了", 12, "t-gold", weight=600)
    f.text(430, 232, "forwarding 只能把已经有的值往前送，不能把以后才有的值送回来", 13, weight=650)
    return f


@fig("pipe2_undo")
def undo():
    """改变状态的动作都在流水线的后半段。"""
    f = Fig(860, 236)
    xs = [24, 190, 356, 522, 688]
    names = [("IF", "取指", "io"), ("ID", "译码", "ctl"), ("EX", "执行", "comb"), ("MEM", "访存", "mem"), ("WB", "写回", "seq")]
    f.rect(14, 24, 316, 118, "f-paper", 12, 'stroke-width="1.6" stroke-dasharray="6 5"')
    for x, (s, zh, role) in zip(xs, names):
        f.box(x, 50, 148, 62, s, zh, role=role, size=16)
    for x in xs[:4]:
        f.wire((x + 148, 81), "h", x + 165, role="data")
    f.text(172, 38, "还没有做过任何改变得了状态的事", 12, "f-ink2")
    f.text(172, 128, "随时可以作废", 12.5, "t-hot", weight=700)
    for x, what, role in ((430, "改 PC", "hot"), (596, "写存储器", "mem"), (762, "写寄存器", "seq")):
        f.wire((x, 112), "v", 158, role=role, width=2.4)
        f.text(x, 174, what, 13, f"t-{role}", weight=700)
    f.text(596, 200, "只有这三件事会留下痕迹", 12.5, "f-ink2")
    f.text(172, 174, "被作废的两条就在这里", 12.5, "f-ink2")
    return f
