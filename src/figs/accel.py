"""“自定义指令与矩阵加速器”那一章（accel）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("accel_net")
def accel_net():
    f = Fig(840, 300)
    x = f.box(20, 48, 92, 120, "64 个像素", "8 × 8 的图", role="data", size=13.5)
    l1 = f.box(158, 62, 170, 92, "第一层", "32 行权重，每行 64 个", role="comb", size=14)
    h = f.box(374, 62, 96, 92, "32 个数", "隐藏单元", role="data", size=13.5)
    l2 = f.box(506, 62, 170, 92, "第二层", "10 行权重，每行 32 个", role="comb", size=14)
    s = f.box(712, 62, 108, 92, "10 个分数", "最高的是答案", role="data", size=13.5)
    for a, b in ((x, l1), (l1, h), (h, l2), (l2, s)):
        f.wire(a.r, "h", b.x, role="data")
    f.text(243, 32, "64 × 32 = 2048 个乘加", 12.5, "t-comb", weight=650)
    f.text(591, 32, "32 × 10 = 320 个乘加", 12.5, "t-comb", weight=650)
    f.text(422, 32, "负数变成 0", 12, "f-ink2")
    # 放大一个隐藏单元
    f.text(20, 214, "一个隐藏单元：一行权重和输入逐个相乘，加起来，再加一个偏置", 12.5, "f-ink", anchor="start", weight=650)
    y, px = 244, 20
    for i, (w, v) in enumerate((("w₀", "x₀"), ("w₁", "x₁"), ("w₂", "x₂"), ("w₆₃", "x₆₃"))):
        if i == 3:
            f.text(px + 12, y + 16, "…", 15, "f-ink2")
            px += 34
        f.rect(px, y, 38, 32, "f-comb", 5, 'stroke-width="1.3"')
        f.text(px + 19, y + 16, w, 14, "f-ink", mono=True)
        f.text(px + 49, y + 16, "×", 14, "f-ink2")
        f.rect(px + 60, y, 38, 32, "f-data", 5, 'stroke-width="1.3"')
        f.text(px + 79, y + 16, v, 14, "f-ink", mono=True)
        f.text(px + 112, y + 16, "+", 15, "f-ink2")
        px += 128
    f.rect(px, y, 70, 32, "f-gold", 5, 'stroke-width="1.3"')
    f.text(px + 35, y + 16, "偏置", 13, "f-ink")
    f.text(px + 86, y + 16, "=", 15, "f-ink2")
    f.rect(px + 102, y, 70, 32, "f-seq", 5, 'stroke-width="1.3"')
    f.text(px + 137, y + 16, "和", 13, "f-ink")
    return f


@fig("accel_order")
def accel_order():
    f = Fig(840, 270)
    cw, ch, n = 30, 30, 8

    def panel(x, title, order, sub1, sub2):
        f.text(x + n * cw / 2, 22, title, 13.5, "f-ink", weight=650)
        for r in range(5):
            for c in range(n):
                k = order.get((r, c))
                f.rect(x + c * cw, 42 + r * ch, cw - 3, ch - 3, "f-mem" if k else "f-io", 4, 'stroke-width="1.1"')
                if k:
                    f.text(x + c * cw + (cw - 3) / 2, 42 + r * ch + (ch - 3) / 2, k, 13, "f-ink", mono=True, weight=700)
        f.text(x + n * cw / 2, 216, sub1, 12.5, "f-ink")
        f.text(x + n * cw / 2, 238, sub2, 12.5, "f-ink2")
    panel(120, "竖着走一列", {(r, 0): str(r + 1) for r in range(5)}, "相邻两次隔着一整行，128 个字节", "每次都落在新的 cache line 上")
    panel(520, "横着走一行", {(0, c): str(c + 1) for c in range(n)}, "相邻两次只隔 1 个字节", "16 次才换一个 cache line")
    f.text(56, 56, "内存里的", 12, "f-ink2")
    f.text(56, 74, "第一行", 12, "f-ink2")
    f.text(56, 176, "第五行", 12, "f-ink2")
    f.text(420, 118, "数字是", 12, "f-ink2")
    f.text(420, 136, "访问的次序", 12, "f-ink2")
    return f


@fig("accel_insn")
def accel_insn():
    f = Fig(840, 372)
    f.bits(116, 44, [(31, 25, "funct7 = 0", "io"), (24, 20, "rs2", "data"), (19, 15, "rs1", "data"), (14, 12, "funct3", "ctl"), (11, 7, "rd", "seq"), (6, 0, "0001011", "gold")])
    f.text(784, 62, "custom-0", 13, "t-gold", weight=650, mono=True)
    # 两个寄存器，各四个字节
    x0, w = 250, 84
    for r, (name, y, role) in enumerate((("rs1", 122, "data"), ("rs2", 170, "data"))):
        f.text(x0 - 34, y + 15, name, 13, "f-ink", mono=True, weight=650)
        for i in range(4):
            f.rect(x0 + (3 - i) * w, y, w - 5, 30, f"f-{role}", 4, 'stroke-width="1.2"')
            f.text(x0 + (3 - i) * w + (w - 5) / 2, y + 15, f"{'ab'[r]}{i}", 13.5, "f-ink", mono=True)
    for i in range(4):
        cx = x0 + (3 - i) * w + (w - 5) / 2
        f.line(cx, 200, cx, 226, role="data", arrow=True)
        f.adder(cx, 242, 15, "×")
        f.wire((cx, 257), "v", 284, role="comb")
    s = f.box(x0, 284, 4 * w - 5, 32, "四个积加起来", role="comb", size=13.5)
    acc = f.reg(x0 + 392, 268, 118, 62, "累加器", "32 位", role="seq", size=13.5)
    f.wire(s.r, "h", acc.x, role="comb")
    f.wire(s.b, "v", 350, "h", 180, role="data")
    f.text(100, 350, "dot4：直接写进 rd", 12.5, "f-ink")
    f.text(acc.cx, 350, "dot4a：加进这里", 12.5, "f-ink")
    return f


@fig("accel_reuse")
def accel_reuse():
    f = Fig(840, 346)
    n, c, g, x0, y0 = 4, 50, 14, 330, 92
    for i in range(n):
        for j in range(n):
            f.box(x0 + j * (c + g), y0 + i * (c + g), c, c, "×+", role="comb", size=14)
            if j < n - 1:
                f.line(x0 + j * (c + g) + c, y0 + i * (c + g) + c / 2, x0 + (j + 1) * (c + g) - 1, y0 + i * (c + g) + c / 2, role="ctl", arrow=True, width=1.3)
            if i < n - 1:
                f.line(x0 + j * (c + g) + c / 2, y0 + i * (c + g) + c, x0 + j * (c + g) + c / 2, y0 + (i + 1) * (c + g) - 1, role="data", arrow=True, width=1.3)
        # 左边：第 i 行权重，晚 i 个周期
        for k in range(4):
            x = x0 - 40 - (k + i) * 34
            f.rect(x, y0 + i * (c + g) + 11, 30, 28, "f-ctl", 4, 'stroke-width="1.1"')
            f.text(x + 15, y0 + i * (c + g) + 25, f"w{k}", 12, "f-ink", mono=True)
    for j in range(n):                                              # 上面只画最靠近的两个，其余写在旁边
        for k in range(2):
            y = y0 - 34 - (k + 0) * 31
            f.rect(x0 + j * (c + g) + 9, y, 32, 27, "f-data", 4, 'stroke-width="1.1"')
            f.text(x0 + j * (c + g) + 25, y + 13.5, f"x{k}", 12, "f-ink", mono=True)
    f.text(612, 44, "上面：4 个输入，一列一个", 12.5, "t-data", anchor="start", weight=650)
    f.text(612, 64, "（也要错开，这里没有画）", 12, "f-ink2", anchor="start")
    f.text(16, 62, "左边：4 行权重", 12.5, "t-ctl", anchor="start", weight=650)
    f.text(16, 82, "一行比一行晚", 12, "f-ink2", anchor="start")
    f.text(612, 150, "每个周期进来 4 + 4 = 8 个字节，", 12.5, "f-ink", anchor="start")
    f.text(612, 172, "16 个单元都在做乘加：", 12.5, "f-ink", anchor="start")
    f.text(612, 194, "一个字节被用了 4 次。", 12.5, "f-ink", anchor="start", weight=650)
    f.text(612, 232, "换成 8 × 8：进来 16 个字节，", 12.5, "f-ink", anchor="start")
    f.text(612, 254, "64 个乘加，每个字节用 8 次。", 12.5, "f-ink", anchor="start", weight=650)
    return f


@fig("accel_blocks")
def accel_blocks():
    f = Fig(840, 344)
    f.group(150, 18, 674, 262, "accel", role="io")
    regs = f.box(176, 44, 128, 54, "寄存器", "APB 从设备", role="seq", size=14)
    load = f.box(176, 126, 128, 54, "accel_load", "装载", role="ctl", size=13.5, mono=True)
    wb = f.box(362, 104, 112, 42, "权重缓冲", "N 条块 RAM", role="mem", size=13)
    xb = f.box(362, 160, 112, 42, "输入缓冲", "N 条块 RAM", role="mem", size=13)
    arr = f.box(532, 104, 112, 98, "accel_array", "N × N 个单元", role="comb", size=13, mono=True)
    feed = f.box(420, 40, 128, 40, "accel_feed", "喂数", role="ctl", size=13.5, mono=True)
    out = f.box(694, 104, 112, 98, "accel_out", "舍入、写回", role="seq", size=13, mono=True)
    port = f.box(176, 222, 630, 34, "总线口：读和写轮着用", role="ctl", size=13)
    f.wire(load.p("r", .3), "h", 334, "v", wb.cy, "h", wb.x, role="data")
    f.wire(load.p("r", .3), "h", 334, "v", xb.cy, "h", xb.x, role="data")
    f.wire(wb.r, "h", arr.x, role="data")
    f.wire(xb.r, "h", arr.x, role="data")
    f.wire(arr.r, "h", out.x, role="data")
    f.wire((484, 80), "v", 92, "h", 418, "v", wb.y, role="ctl", dash=True)
    f.wire((516, 80), "v", 92, "h", 588, "v", arr.y, role="ctl", dash=True)
    f.wire((load.cx, port.y), "v", load.y2, role="data")
    f.wire((out.cx, out.y2), "v", port.y, role="data")
    cpu = f.box(16, 44, 104, 54, "处理器", "填好就不管了", role="io", size=13.5)
    f.wire(cpu.r, "h", regs.x, role="ctl")
    ram = f.box(400, 296, 180, 36, "RAM", role="mem", size=14)
    f.wire((490, port.y2), "v", ram.y, role="data", both=True)
    f.wire((206, 98), "v", 112, "h", 68, "v", 98, role="hot", dash=True)
    f.text(70, 130, "做完了：中断", 12, "t-hot", weight=650)
    return f


@fig("accel_ruler")
def accel_ruler():
    f = Fig(840, 296)

    def ruler(y, lo, hi, qlo, qhi, role, title, reals, quants, mark=None):
        x0, x1 = 160, 800
        f.text(16, y, title, 13, "f-ink", anchor="start", weight=650)
        f.line(x0, y - 16, x1, y - 16, role="io", width=1.6)
        f.line(x0, y + 16, x1, y + 16, role=role, width=1.6)
        for v, t in reals:
            x = x0 + (x1 - x0) * (v - lo) / (hi - lo)
            f.line(x, y - 21, x, y - 11, role="io", width=1.6)
            f.text(x, y - 33, t, 12, "f-ink2", mono=True)
        for q, t in quants:
            x = x0 + (x1 - x0) * (q - qlo) / (qhi - qlo)
            f.line(x, y + 11, x, y + 21, role=role, width=1.6)
            f.text(x, y + 34, t, 12, f"t-{role}", mono=True, weight=650)
        if mark:
            x = x0 + (x1 - x0) * (mark[0] - lo) / (hi - lo)
            f.line(x, y - 16, x, y + 16, role="hot", width=2, arrow=True)
            f.text(x, y - 33, mark[1], 12, "t-hot", mono=True, weight=650)
            f.text(x, y + 34, mark[2], 12, "t-hot", mono=True, weight=650)
    ruler(66, -1.885, 1.885, -127, 127, "ctl", "第一层的权重", [(-1.885, "−1.88"), (0, "0"), (1.885, "1.88")], [(-127, "−127"), (0, "0"), (127, "127")], (0.3565, "0.3565", "24"))
    ruler(200, 0, 6.516, -128, 127, "data", "隐藏单元", [(0, "0"), (6.516, "6.52")], [(-128, "−128"), (127, "127")], (1.42377, "1.424", "−72"))
    f.text(160, 128, "零点是 0：实数 0 对着整数 0，两边一样长", 12, "f-ink2", anchor="start")
    f.text(160, 262, "零点是 −128：ReLU 之后没有负数，把 256 个格子全铺在 0 以上。比 0 小的夹在 −128，比 6.52 大的夹在 127", 12, "f-ink2", anchor="start")
    return f
