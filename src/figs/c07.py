"""第 7 章的手绘图：存储器结构、寄存器堆、参数化、握手时序、FIFO 指针。"""
from figlib import Fig
from reg import fig

from figs.c05 import _wave


@fig("c07_mem")
def mem():
    f = Fig(800, 300)
    rows = 6
    dec = f.box(150, 60, 92, 192, "写地址\n译码", role="comb", size=13.5)
    f.text(40, 156, "waddr", 13.5, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((92, 156), "h", dec.x, role="ctl", bus=True)
    f.text(40, 196, "we", 13.5, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((66, 196), "h", dec.x, role="ctl")
    m = f.mux(588, 52, h=208, w=34, n=rows, labels=[""] * rows)
    for i in range(rows):
        y = 66 + i * 32
        label = f"mem[{i}]" if i < rows - 1 else "…"
        if i < rows - 1:
            f.box(330, y, 170, 24, label, role="seq", size=12, mono=True)
        else:
            f.box(330, y, 170, 24, "⋮", role="io", size=13)
        f.wire((242, y + 12), "h", 330, role="ctl", width=1.3)
        f.wire((500, y + 12), "h", 540, "v", m["i"][i][1], "h", 588, role="data", width=1.3, radius=4)
    f.text(286, 54, "每行的写使能", 11, "t-ctl", weight=650)
    f.text(415, 28, "wdata：同时送到每一行，只有被选中的那一行在时钟沿写入", 12, "f-ink2")
    f.wire((415, 36), "v", 62, role="data", bus=True)
    f.wire(m["o"], "h", 700, role="data", bus=True)
    f.text(712, m["o"][1], "rdata", 13.5, "f-ink", mono=True, weight=700, anchor="start")
    f.text(605, 284, "raddr", 13.5, "f-ink", mono=True, weight=700)
    f.wire((605, 274), "v", m["s"][1], role="ctl", bus=True)
    f.note(690, 60, "读：一个大选择器\n按 raddr 挑一行", role="gold", size=11.5)
    f.note(88, 60, "写：译码器\n按 waddr 挑一行", role="gold", size=11.5)
    return f


@fig("c07_regfile")
def regfile():
    f = Fig(800, 300)
    f.box(300, 30, 200, 26, "x0：恒为 0，写不进去", role="io", size=12, dash=True)
    names = ["x1", "x2", "x3", "…", "x31"]
    for i, n in enumerate(names):
        y = 62 + i * 32
        if n == "…":
            f.text(400, y + 12, "⋮", 16, "f-ink2")
        else:
            f.box(300, y, 200, 24, n, role="seq", size=12.5, mono=True)
    f.group(280, 16, 240, 214, "32 个 32 位寄存器", role="seq")
    # 写口
    f.text(34, 96, "waddr", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.text(34, 126, "wdata", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.text(34, 156, "we", 13, "f-ink", mono=True, weight=700, anchor="start")
    for y in (96, 126, 156):
        f.wire((86, y), "h", 280, role="ctl" if y != 126 else "data", bus=(y != 156))
    f.text(182, 78, "一个写口", 12, "f-ink2")
    # 两个读口
    for k, (y, name) in enumerate(((70, "1"), (172, "2"))):
        m = f.mux(590, y, h=64, w=28, n=2, labels=["", ""])
        f.wire((520, m["i"][0][1]), "h", 590, role="data", bus=True)
        f.wire(m["o"], "h", 700, role="data", bus=True)
        f.text(712, m["o"][1], f"rdata{name}", 13, "f-ink", mono=True, weight=700, anchor="start")
        f.text(604, y + 86, f"raddr{name}", 12.5, "f-ink", mono=True, weight=700)
        f.wire((604, y + 78), "v", m["s"][1], role="ctl", bus=True)
    f.text(640, 52, "两个读口：同时读两个寄存器", 12, "f-ink2")
    # 旁路
    f.wire((150, 126), "v", 268, "h", 560, "v", 214, "h", 590, role="hot", dash=True, width=1.6)
    f.dot(150, 126, "hot")
    f.dot(560, 214, "hot")
    f.wire((560, 214), "v", 112, "h", 590, role="hot", dash=True, width=1.6)
    f.text(356, 284, "旁路（BYPASS = 1）：读的正是这一拍要写的寄存器时，直接把 wdata 送到读口", 12, "t-hot", weight=650)
    return f


@fig("c07_param")
def param():
    f = Fig(800, 210)
    src = f.box(30, 62, 220, 88, "", role="comb")
    f.text(140, 86, "ram.sv", 14, "f-ink", weight=700, mono=True)
    f.text(140, 110, "parameter WIDTH, DEPTH", 11.5, "t-comb", mono=True, weight=600)
    f.text(140, 130, "一份源码，尺寸留作参数", 11.5, "f-ink2")
    insts = [("ram #(.WIDTH(8),  .DEPTH(16))", "8 × 16", 60, 26), ("ram #(.WIDTH(32), .DEPTH(1024))", "32 × 1024", 116, 52),
             ("ram #(.WIDTH(1),  .DEPTH(64))", "1 × 64", 34, 12)]
    for i, (code, dim, w, h) in enumerate(insts):
        y = 34 + i * 62
        f.wire(src.r, "h", 284, "v", y + 10, "h", 320, role="comb")
        f.text(330, y + 10, code, 12.5, "f-ink", anchor="start", mono=True, weight=600)
        f.rect(590, y + 10 - h / 2, w, h, "f-seq", 4, 'stroke-width="1.4"')
        f.text(590 + w + 10, y + 10, dim, 11.5, "f-ink2", anchor="start", mono=True)
    f.text(670, 198, "例化时填入参数：各是各的硬件", 12, "f-ink2")
    return f


@fig("c07_handshake")
def handshake():
    f = Fig(800, 286)
    x0, w = 130, 88
    n = 7
    clk = [(x0 - 20, 0)]
    for i in range(n):
        clk += [(x0 + i * w, 1), (x0 + i * w + w // 2, 0)]
    clk.append((x0 + n * w, 0))
    _wave(f, clk, 48, 70, "seq")
    valid = [1, 1, 1, 1, 0, 1, 0]
    ready = [1, 0, 0, 1, 1, 1, 0]
    data = ["D0", "D1", "D1", "D1", "", "D2", ""]

    def row(vals, y_hi, y_lo, role):
        pts = [(x0 - 20, vals[0])]
        for i, v in enumerate(vals):
            pts.append((x0 + i * w, v))
        pts.append((x0 + n * w, vals[-1]))
        _wave(f, pts, y_hi, y_lo, role)

    row(valid, 104, 126, "ctl")
    row(ready, 150, 172, "mem")
    i = 0
    while i < n:
        j = i
        while j + 1 < n and data[j + 1] == data[i]:
            j += 1
        xa, xb = x0 + i * w, x0 + (j + 1) * w
        if data[i]:
            f.rect(xa + 2, 196, xb - xa - 4, 24, "f-data", 5, 'stroke-width="1.4"')
            f.text((xa + xb) / 2, 208, data[i], 12.5, "f-ink", mono=True, weight=700)
        else:
            f.line(xa + 2, 208, xb - 2, 208, role="io", width=1.2, dash=True)
        i = j + 1
    for name, y in (("clk", 59), ("valid", 115), ("ready", 161), ("data", 208)):
        f.text(x0 - 34, y, name, 13, "f-ink", mono=True, weight=700, anchor="end")
    # 握手成功的那几个沿：周期 i 结束处的上升沿 = 下一个周期的开头
    for i in range(n):
        xe = x0 + (i + 1) * w
        ok = valid[i] and ready[i]
        f.line(xe, 36, xe, 224, role="mem" if ok else "line", width=1.6 if ok else 1, dash=not ok)
        if ok:
            f.badge(xe, 26, "✓", role="mem", r=10)
    notes = [(0, "两边都好了\n当拍传走"), (1.5, "上游举着 valid\n下游还没准备好\n数据保持不变"), (3, "下游终于 ready\nD1 传走"), (4, "下游在等\n但上游没数据"), (5, "又传一个")]
    for pos, txt in notes:
        f.text(x0 + (pos + 0.5) * w, 256, txt, 11, "f-ink2")
    return f


@fig("c07_fifo")
def fifo():
    f = Fig(800, 262)
    snaps = [
        ("写入 A1 A2 A3", ["A1", "A2", "A3", ""], 0, 3, "000", "011", "不空也不满"),
        ("再写 A4：满", ["A1", "A2", "A3", "A4"], 0, 0, "000", "100", "低位相同，最高位不同：满"),
        ("取走两个，再写 B1 B2", ["B1", "B2", "A3", "A4"], 2, 2, "010", "110", "写指针绕了一圈回来，又满了"),
    ]
    cw = 52
    for k, (title, cells, rd, wr, rdb, wrb, verdict) in enumerate(snaps):
        x = 34 + k * 262
        f.text(x + 2 * cw, 16, title, 13.5, "f-ink", weight=700)
        bs = f.cells(x, 88, [(c, "data" if c else "io") for c in cells], cw=cw, h=38, size=13)
        for i, b in enumerate(bs):
            f.text(b.cx, 136, str(i), 10.5, "f-dim", mono=True)
        # 读指针在上，写指针在下
        f.wire((bs[rd].cx, 58), "v", 86, role="mem", width=1.8)
        f.text(bs[rd].cx, 48, "rd", 11.5, "t-mem", mono=True, weight=700)
        f.wire((bs[wr].cx, 178), "v", 146, role="hot", width=1.8)
        f.text(bs[wr].cx, 188, "wr", 11.5, "t-hot", mono=True, weight=700)
        f.text(x + 2 * cw, 216, f"rd_ptr = {rdb}    wr_ptr = {wrb}", 11.5, "f-ink", mono=True, weight=600)
        f.text(x + 2 * cw, 238, verdict, 11.5, "f-ink2")
    for xd in (286, 548):
        f.line(xd, 10, xd, 248, role="line", width=1.2, dash=True)
    return f
