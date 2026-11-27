"""第 12 章的手绘图：为什么要流水、五段怎么切、读得太早。"""
from figlib import Fig
from reg import fig

STAGES = [("IF", "io"), ("ID", "ctl"), ("EX", "comb"), ("MEM", "mem"), ("WB", "seq")]


def stage_cells(f, x, y, cw, h, size=11, upto=5, opacity=None):
    """Five (or fewer) stage cells in a row starting at x."""
    for k, (name, role) in enumerate(STAGES[:upto]):
        extra = 'stroke-width="1.3"' + (f' opacity="{opacity}"' if opacity else "")
        f.rect(x + k * cw + 1.5, y, cw - 3, h, f"f-{role}", 5, extra)
        f.text(x + k * cw + cw / 2, y + h / 2, name, size, f"t-{role}", mono=True, weight=700)


@fig("c12_why")
def why():
    f = Fig(800, 380)
    # ── 单周期 ──
    f.text(40, 20, "单周期：一条指令从头走到尾，下一条才开始", 13, "f-ink", anchor="start", weight=700)
    cw = 48
    for n in range(3):
        x = 40 + n * 5 * cw
        stage_cells(f, x, 40, cw, 32)
        f.text(x + 2.5 * cw, 86, f"第 {n + 1} 条指令", 11.5, "f-ink2")
    for n in range(4):
        x = 40 + n * 5 * cw
        f.line(x, 34, x, 100, role="hot", width=1.6, dash=True)
    f.brace(40, 40 + 5 * cw, 112, "一个时钟周期：要容得下五步全部做完", up=False, role="hot")
    # ── 流水线 ──
    f.text(40, 170, "流水线：每个周期启动一条，五条指令同时在路上", 13, "f-ink", anchor="start", weight=700)
    for n in range(6):
        stage_cells(f, 40 + n * cw, 190 + n * 23, cw, 20, size=10)
    for n in range(11):
        x = 40 + n * cw
        f.line(x, 184, x, 190 + 6 * 23 + 2, role="hot", width=1.1, dash=True)
    f.brace(40, 40 + cw, 190 + 6 * 23 + 8, "", up=False, role="hot")
    f.text(40 + cw / 2, 190 + 6 * 23 + 30, "一个时钟周期：只要容得下最慢的一步", 12, "t-hot", anchor="start", weight=600)
    f.note(660, 262, "从第 5 个周期起\n每个周期完成一条", role="gold", size=12)
    return f


@fig("c12_stages")
def stages():
    f = Fig(820, 410)
    names = [("IF 取指", 97), ("ID 译码", 273), ("EX 执行", 448), ("MEM 访存", 613), ("WB 写回", 752)]
    for s, cx in names:
        f.text(cx, 22, s, 13, "f-ink", weight=700)
    regs = [(176, "IF/ID"), (356, "ID/EX"), (526, "EX/MEM"), (686, "MEM/WB")]
    for x, name in regs:
        f.rect(x, 50, 14, 262, "f-seq", 4, 'stroke-width="1.5"')
        f.raw(f'<path d="M{x},{312} L{x + 7},{303} L{x + 14},{312}" class="b-none s-seq" stroke-width="1.5"/>')
        f.text(x + 7, 326, name, 10.5, "t-seq", mono=True, weight=700)
    # IF
    pc = f.box(30, 176, 44, 56, "PC", role="seq", rx=5)
    imem = f.box(94, 156, 70, 96, "指令", "存储器", role="mem", size=13.5)
    f.wire(pc.r, "h", imem.x, role="ink")
    f.wire(imem.r, "h", 176, role="ink")
    add = f.adder(52, 128, r=13, sym="+")
    f.text(82, 128, "4", 11.5, "f-ink2", mono=True)
    f.wire((52, 176), "v", 141, role="ink")
    f.wire((52, 115), "v", 98, "h", 14, "v", 204, "h", 30, role="ink")
    # ID
    dec = f.box(206, 72, 108, 44, "译码器", role="ctl", size=13.5)
    rf = f.box(206, 160, 136, 112, "寄存器堆", "读出 rs1、rs2", role="seq", size=13.5)
    f.dot(196, 204, "ink")
    f.wire((190, 204), "h", rf.x, role="ink")
    f.wire((196, 204), "v", 94, "h", dec.x, role="ink")
    f.wire((rf.x2, 190), "h", 356, role="ink")
    f.wire((rf.x2, 244), "h", 356, role="ink")
    # 控制信号一路跟着走
    f.wire(dec.r, "h", 356, role="ctl", width=3)
    f.wire((370, 94), "h", 526, role="ctl", width=2.6)
    f.wire((540, 94), "h", 686, role="ctl", width=2.2)
    f.wire((700, 94), "h", 729, "v", 172, role="ctl", width=1.8)
    f.text(448, 74, "控制信号跟着指令往后传", 11.5, "t-ctl", weight=650)
    # EX
    alu = f.alu(412, 150, w=70, h=110)
    f.wire((370, 190), "h", 396, "v", alu["a"][1], "h", alu["a"][0], role="ink")
    f.wire((370, 244), "h", 396, "v", alu["b"][1], "h", alu["b"][0], role="ink")
    f.wire(alu["o"], "h", 526, role="ink")
    br = f.box(392, 274, 112, 30, "分支成立？", role="ctl", size=12)
    # MEM
    dm = f.box(550, 156, 124, 98, "数据存储器", "取数 / 存数", role="mem", size=13.5)
    f.wire((540, 205), "h", dm.x, role="ink")
    f.wire(dm.r, "h", 686, role="ink")
    # WB
    mx = f.mux(716, 170, h=70, n=2, labels=["", ""])
    f.wire((700, 193), "h", mx["i"][0][0], role="ink")
    f.wire((700, 217), "h", mx["i"][1][0], role="ink")
    f.wire(mx["o"], "h", 776, "v", 386, "h", 274, "v", rf.y2, role="seq", width=2.2)
    f.text(540, 398, "写回：结果在第五步才写进寄存器堆", 11.5, "t-seq", weight=650)
    # 改向
    f.wire((448, 304), "v", 352, "h", 40, "v", pc.y2, role="hot", width=2.2)
    f.text(160, 364, "改向：分支成立时把 PC 改成目标地址", 11.5, "t-hot", weight=650)
    _ = add, br
    return f


@fig("c12_early")
def early():
    f = Fig(830, 262)
    lab, cw, rh, top = 190, 62, 32, 44
    rows = [("li   t0, 5", 0, None), ("addi t1, t0, 1", 1, False), ("addi t2, t0, 2", 2, False), ("addi t3, t0, 3", 3, False), ("addi t4, t0, 4", 4, True)]
    f.text(lab - 12, 20, "时钟周期 →", 11, "f-ink2", anchor="end")
    for t in range(9):
        f.text(lab + t * cw + cw / 2, 20, str(t + 1), 11.5, "f-ink2", mono=True)
    for k, (text, start, ok) in enumerate(rows):
        y = top + k * rh
        f.text(16, y + rh / 2, text, 12, "f-ink", anchor="start", mono=True)
        stage_cells(f, lab + start * cw, y + 4, cw, rh - 8, upto=min(5, 9 - start))
        if ok is not None:
            f.raw(f'<rect x="{lab + (start + 1) * cw + 1.5:g}" y="{y + 4:g}" width="{cw - 3:g}" height="{rh - 8:g}" rx="5" class="b-none s-{"mem" if ok else "hot"}" stroke-width="2.6"/>')
            f.text(lab + min(start + 5, 9) * cw + 10, y + rh / 2, "✓ 读到 5" if ok else "✕ 读到旧值", 11.5, "t-mem" if ok else "t-hot", anchor="start", weight=700)
    xw = lab + 5 * cw
    f.line(xw, 30, xw, top + 5 * rh + 6, role="seq", width=2, dash=True)
    f.text(xw + 8, top + 5 * rh + 24, "这个时钟沿，5 才写进寄存器堆的 t0", 12, "t-seq", anchor="start", weight=650)
    f.text(xw - 8, top + 5 * rh + 24, "在这之前读 t0（ID 级）：拿到的是旧值", 12, "t-hot", anchor="end", weight=650)
    return f
