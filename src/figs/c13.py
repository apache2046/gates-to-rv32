"""第 13 章的手绘图：转发的通路、取数后使用为什么要等一拍。"""
from figlib import Fig
from reg import fig

STAGES = [("IF", "io"), ("ID", "ctl"), ("EX", "comb"), ("MEM", "mem"), ("WB", "seq")]


def stage_cells(f, x, y, cw, h, size=11, upto=5):
    for k, (name, role) in enumerate(STAGES[:upto]):
        f.rect(x + k * cw + 1.5, y, cw - 3, h, f"f-{role}", 5, 'stroke-width="1.3"')
        f.text(x + k * cw + cw / 2, y + h / 2, name, size, f"t-{role}", mono=True, weight=700)


def bar(f, x, y, h, name):
    f.rect(x, y, 14, h, "f-seq", 4, 'stroke-width="1.5"')
    f.raw(f'<path d="M{x},{y + h} L{x + 7},{y + h - 9} L{x + 14},{y + h}" class="b-none s-seq" stroke-width="1.5"/>')
    f.text(x + 7, y + h + 14, name, 10.5, "t-seq", mono=True, weight=700)


@fig("c13_forward")
def forward():
    f = Fig(800, 372)
    f.text(330, 16, "EX 执行", 13, "f-ink", weight=700)
    f.text(560, 16, "MEM 访存", 13, "f-ink", weight=700)
    f.text(720, 16, "WB 写回", 13, "f-ink", weight=700)
    bar(f, 60, 44, 230, "ID/EX")
    bar(f, 470, 44, 230, "EX/MEM")
    bar(f, 640, 44, 230, "MEM/WB")
    ma = f.mux(210, 66, h=84, n=3, labels=["", "", ""])
    mb = f.mux(210, 176, h=84, n=3, labels=["", "", ""])
    alu = f.alu(310, 104, w=74, h=120)
    # 寄存器堆读出的值
    f.wire((74, ma["i"][0][1]), "h", 210, role="ink")
    f.wire((74, mb["i"][0][1]), "h", 210, role="ink")
    f.text(126, ma["i"][0][1] - 11, "rs1_data", 11, "f-ink2", mono=True)
    f.text(126, mb["i"][0][1] - 11, "rs2_data", 11, "f-ink2", mono=True)
    f.text(126, 140, "寄存器堆读出的值\n可能已经过时", 11, "f-ink2")
    f.wire(ma["o"], "h", 270, "v", alu["a"][1], "h", alu["a"][0], role="ink")
    f.wire(mb["o"], "h", 270, "v", alu["b"][1], "h", alu["b"][0], role="ink")
    f.wire(alu["o"], "h", 470, role="ink")
    # 来自 MEM 级：前 1 条指令的结果
    f.dot(504, 164, "mem")
    f.wire((484, 164), "h", 640, role="mem", width=2.2)
    f.wire((504, 164), "v", 300, "h", 186, "v", ma["i"][1][1], "h", 210, role="mem", width=2.2)
    f.dot(186, mb["i"][1][1], "mem")
    f.wire((186, mb["i"][1][1]), "h", 210, role="mem", width=2.2)
    f.text(560, 150, "result", 11, "t-mem", mono=True, weight=700)
    f.text(345, 288, "前 1 条指令刚算出的结果", 11.5, "t-mem", weight=650)
    # 来自 WB 级：前 2 条指令的结果
    f.dot(674, 164, "seq")
    f.wire((654, 164), "h", 760, role="seq", width=2.2)
    f.wire((674, 164), "v", 330, "h", 198, "v", ma["i"][2][1], "h", 210, role="seq", width=2.2)
    f.dot(198, mb["i"][2][1], "seq")
    f.wire((198, mb["i"][2][1]), "h", 210, role="seq", width=2.2)
    f.text(716, 150, "wb_data", 11, "t-seq", mono=True, weight=700)
    f.text(436, 344, "前 2 条指令的结果（正要写回）", 11.5, "t-seq", weight=650)
    f.text(778, 178, "去寄存器堆", 10.5, "f-ink2", anchor="end")
    # 选择信号
    sel = f.box(92, 28, 78, 26, "转发判断", role="ctl", size=11.5)
    f.wire(sel.r, "h", 223, "v", ma["box"].y + 6, role="ctl", width=1.5)
    f.text(232, 41, "它的 rd == 我的 rs1？", 11, "t-ctl", anchor="start", weight=650)
    return f


@fig("c13_loaduse")
def loaduse():
    f = Fig(800, 196)
    cw, rh = 44, 30

    def panel(x0, title, held):
        f.text(x0, 18, title, 12.5, "f-ink", anchor="start", weight=700)
        lab = x0 + 112
        for t in range(6):
            f.text(lab + t * cw + cw / 2, 44, str(t + 1), 11, "f-ink2", mono=True)
        y1, y2 = 62, 62 + rh * 2
        f.text(x0, y1 + rh / 2, "lw   t1, 0(t0)", 11, "f-ink", anchor="start", mono=True)
        stage_cells(f, lab, y1 + 4, cw, rh - 8, size=10.5)
        f.text(x0, y2 + rh / 2, "addi t2, t1, 2", 11, "f-ink", anchor="start", mono=True)
        if held:
            stage_cells(f, lab + cw, y2 + 4, cw, rh - 8, size=10.5, upto=2)
            f.rect(lab + 3 * cw + 1.5, y2 + 4, cw - 3, rh - 8, "f-ctl", 5, 'stroke-width="1.3" stroke-dasharray="4 3"')
            f.text(lab + 3 * cw + cw / 2, y2 + rh / 2, "ID", 10.5, "t-ctl", mono=True, weight=700)
            for k, (name, role) in enumerate((("EX", "comb"), ("MEM", "mem"))):
                f.rect(lab + (4 + k) * cw + 1.5, y2 + 4, cw - 3, rh - 8, f"f-{role}", 5, 'stroke-width="1.3"')
                f.text(lab + (4 + k) * cw + cw / 2, y2 + rh / 2, name, 10.5, f"t-{role}", mono=True, weight=700)
        else:
            stage_cells(f, lab + cw, y2 + 4, cw, rh - 8, size=10.5)
        have = lab + 4 * cw            # end of cycle 4: the load data leaves the memory
        f.line(have, 54, have, y2 + rh + 8, role="mem", width=1.8, dash=True)
        f.text(have, y2 + rh + 22, "数据这时才从存储器出来", 11, "t-mem", weight=650)
        if held:
            x = lab + 4 * cw + cw / 2
            f.wire((x, y1 + rh - 4), "v", y2 + 4, role="mem", width=2)
            f.text(x - 30, y1 + rh + 14, "从 WB 段转发", 10.5, "t-mem", anchor="end", weight=650)
        else:
            need = lab + 3 * cw
            f.wire((have - 3, y1 + rh - 2), "to", need + 4, y2 + 2, role="hot", width=2)
            f.text(need - 8, y1 + rh + 14, "要它的时刻\n比它出来还早", 10.5, "t-hot", anchor="end", weight=650)

    panel(14, "只靠转发：来不及", held=False)
    panel(414, "让后一条在 ID 多等一拍", held=True)
    f.line(400, 8, 400, 188, role="line", width=1)
    return f
