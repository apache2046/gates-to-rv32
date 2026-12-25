"""“外设、DMA 与中断”那一章（periph）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("periph_chip")
def periph_chip():
    f = Fig(840, 392)
    f.group(16, 16, 664, 360, "芯片", role="io")
    cpu = f.box(48, 40, 190, 46, "处理器", "取指令一个口，读写数据一个口", role="io", size=14)
    dma = f.box(300, 40, 130, 46, "DMA", "自己读写内存", role="gold", size=14)
    vid = f.box(504, 40, 150, 46, "显示控制器", "自己读内存", role="gold", size=14)
    x = f.box(40, 124, 616, 34, "crossbar", role="ctl", size=14)
    f.wire((110, cpu.y2), "v", x.y, role="data", both=True)
    f.wire((176, cpu.y2), "v", x.y, role="data", both=True)
    f.wire(dma.b, "v", x.y, role="data", both=True)
    f.wire(vid.b, "v", x.y, role="data", both=True)
    ram = f.box(60, 196, 140, 42, "RAM", role="mem", size=14)
    br = f.box(270, 196, 150, 42, "APB 桥", role="ctl", size=14)
    win = f.box(504, 196, 150, 42, "flash 窗口", "SPI 的另一个口", role="gold", size=13.5)
    for b in (ram, br, win):
        f.wire((b.cx, x.y2), "v", b.y, role="data", both=True)
    f.rect(48, 272, 606, 6, "b-io", 3)
    f.wire(br.b, "v", 272, role="io", both=True)
    names = [("启动 ROM", "gold"), ("UART", "io"), ("PLIC", "io"), ("GPIO", "io"), ("PWM", "gold"), ("SPI", "gold"), ("DMA、显示", "gold")]
    w = [82, 74, 74, 74, 74, 74, 92]
    px = 50
    for (n, r), ww in zip(names, w):
        b = f.box(px, 302, ww, 36, n, role=r, size=12.5)
        f.wire((b.cx, 278), "v", b.y, role="io", both=True)
        px += ww + 9
    f.text(350, 356, "这一排是它们的寄存器", 11.5, "f-ink2")
    scr = f.box(716, 40, 108, 46, "显示器", role="io", size=13.5)
    f.wire(vid.r, "h", scr.x, role="ink")
    fl = f.box(716, 196, 108, 42, "flash 芯片", role="io", size=13.5)
    f.wire(win.r, "h", fl.x, role="ink", both=True)
    f.text(770, 306, "黄色的是", 12, "f-ink2")
    f.text(770, 324, "这一章新加的", 12, "f-ink2")
    return f


@fig("periph_layers")
def periph_layers():
    f = Fig(840, 236)
    f.group(14, 24, 356, 128, "硬件", role="io")
    f.group(390, 24, 436, 128, "软件", role="io")
    f.text(34, 88, "引脚", 12.5, "f-ink", weight=650)
    sh = f.reg(82, 62, 96, 52, "移位寄存器", "1 个字节", role="seq", size=12.5)
    fi = f.box(226, 62, 120, 52, "FIFO", "16 个字节", role="mem", size=14)
    isr = f.box(414, 62, 116, 52, "中断处理函数", "插空跑一下", role="hot", size=13)
    ring = f.box(566, 62, 118, 52, "环形缓冲", "128 个字节", role="mem", size=14)
    main = f.box(720, 62, 90, 52, "主程序", "有空才来", role="comb", size=13.5)
    f.wire((52, 88), "h", sh.x, role="data")
    f.wire(sh.r, "h", fi.x, role="data")
    f.wire(fi.r, "h", isr.x, role="data")
    f.wire(isr.r, "h", ring.x, role="data")
    f.wire(ring.r, "h", main.x, role="data")
    f.wire((286, 62), "v", 44, "h", 472, "v", 62, role="hot", dash=True)
    f.text(378, 36, "中断", 11.5, "t-hot", weight=650, over=True)
    f.text(420, 176, "对方一直打字，这一层最多能等多久（每个字 160 个周期）", 12.5, "f-ink", weight=650)
    for b, s, r in ((sh, "160 个周期", "seq"), (fi, "2,560 个周期", "mem"), (ring, "20,480 个周期", "mem")):
        f.pill(b.cx, 206, s, role=r)
        f.line(b.cx, b.y2 + 4, b.cx, 194, role="line", width=1, dash=True)
    return f


@fig("periph_ring")
def periph_ring():
    f = Fig(840, 212)
    x0, cw = 156, 66
    vals = ["", "", "k", "n", "o", "", "", ""]
    for i, v in enumerate(vals):
        f.rect(x0 + i * cw, 74, cw - 4, 44, "f-mem" if v else "f-paper", 5, 'stroke-width="1.3"')
        f.text(x0 + i * cw + (cw - 4) / 2, 96, v, 16, "f-ink", mono=True, weight=700)
        f.text(x0 + i * cw + (cw - 4) / 2, 130, str(i), 11, "f-dim", mono=True)
    t, h = x0 + 2 * cw + 31, x0 + 5 * cw + 31
    f.wire((t, 40), "v", 72, role="comb", width=2)
    f.text(t, 28, "tail = 10", 13, "t-comb", mono=True, weight=700)
    f.wire((h, 40), "v", 72, role="hot", width=2)
    f.text(h, 28, "head = 13", 13, "t-hot", mono=True, weight=700)
    f.text(t - 44, 56, "从这里取", 11.5, "f-ink2", anchor="end")
    f.text(h + 12, 56, "下一个放在这里", 11.5, "f-ink2", anchor="start")
    f.wire((x0 + 8 * cw - 2, 96), "h", 716, "v", 156, "h", 130, "v", 96, "h", x0 - 3, role="ink", dash=True)
    f.text(420, 170, "走到头，再从 0 号位置开始：位置 = 下标 % 8", 12.5, "f-ink")
    f.text(420, 196, "里面有 head − tail = 3 个。两个下标只加不减，也从来不用清零", 12.5, "f-ink2")
    return f


@fig("periph_plic")
def periph_plic():
    f = Fig(840, 304)
    f.text(214, 20, "每个中断源都有这三个状态", 13.5, "f-ink", weight=700)
    a = f.state(74, 152, "空闲", r=36, role="io")
    b = f.state(214, 78, "等着", "pending", r=36, role="gold")
    c = f.state(354, 152, "处理中", "busy", r=36, role="comb")
    f.arc(a, b, "", bend=0.12)
    f.text(98, 84, "外设的线举着", 11.5, "f-ink2")
    f.arc(b, c, "", bend=0.12)
    f.text(330, 84, "读 claim", 12, "t-comb", weight=700)
    f.arc(c, a, "", bend=0.22)
    f.text(214, 246, "写回编号：complete", 12, "t-comb", weight=700)
    f.text(214, 268, "处理中的时候，线再怎么举也不算新的一次", 11.5, "f-ink2")
    f.line(428, 14, 428, 290, role="line", width=1.2, dash=True)
    f.text(630, 20, "从“等着”的里面挑一个", 13.5, "f-ink", weight=700)
    rows = [("UART", "10 号", "优先级 2", 60, False), ("PWM", "6 号", "优先级 5", 112, True), ("GPIO", "1 号", "优先级 0", 164, False)]
    for n, i, p, y, win in rows:
        f.box(446, y, 78, 38, n, role="gold" if win else "io", size=13)
        f.text(536, y + 12, i, 11.5, "f-ink2", anchor="start")
        f.text(536, y + 28, p, 11.5, "f-ink", anchor="start", weight=650)
        f.wire((604, y + 19), "h", 636, role="gold" if win else "line")
    m = f.box(638, 60, 82, 142, "", role="ctl")
    f.text(679, 108, "谁最大？", 13, "f-ink", weight=650)
    f.text(679, 148, "一样大时\n编号小的赢", 11.5, "f-ink2")
    t = f.box(638, 238, 82, 40, "threshold", "比它大吗", role="ctl", size=11.5, mono=True)
    f.wire(m.b, "v", t.y, role="gold")
    f.text(690, 220, "5", 13, "t-gold", mono=True, weight=700, anchor="start")
    f.wire(t.r, "h", 762, role="hot", width=2.2)
    f.text(768, 250, "处理器的", 11.5, "f-ink2", anchor="start")
    f.text(768, 267, "外部中断", 11.5, "f-ink2", anchor="start")
    f.text(536, 226, "0 = 永远不参加", 11.5, "f-ink2")
    return f


@fig("periph_swap")
def periph_swap():
    f = Fig(840, 246)
    f.group(24, 30, 330, 176, "SPI 主设备（我们）", role="gold")
    f.group(486, 30, 330, 176, "从设备（flash）", role="mem")
    for x0, vals, r in ((50, "1001 1111", "gold"), (512, "1110 1111", "mem")):
        bits = vals.replace(" ", "")
        for i, b in enumerate(bits):
            f.rect(x0 + i * 34, 72, 31, 36, f"f-{r}", 4, 'stroke-width="1.3"')
            f.text(x0 + i * 34 + 15, 90, b, 14, "f-ink", mono=True, weight=700)
    f.text(186, 58, "移位寄存器，高位在左", 11.5, "f-ink2")
    f.text(648, 58, "移位寄存器", 11.5, "f-ink2")
    f.wire((50, 90), "h", 38, "v", 138, "h", 800, "v", 90, "h", 784, role="data", width=2)
    f.text(420, 126, "MOSI：主设备送出", 12, "t-data", weight=650)
    f.wire((512, 90), "h", 498, "v", 170, "h", 336, "v", 90, "h", 322, role="mem", width=2)
    f.text(420, 184, "MISO：从设备送回", 12, "t-mem", weight=650)
    f.text(420, 60, "SCK", 12.5, "t-ctl", mono=True, weight=700)
    f.wire((362, 74), "h", 478, role="ctl", width=1.8)
    f.text(420, 230, "SCK 每来一下，两边各移一位。八下之后，两个寄存器的内容正好对调", 12.5, "f-ink")
    return f


@fig("periph_flashcmd")
def periph_flashcmd():
    f = Fig(840, 268)
    x0, w = 206, 56
    rows = [("读 ID", [("9f", "gold")], [("ef", "mem"), ("40", "mem"), ("18", "mem")], ""),
            ("读数据", [("03", "gold")] + [("地址", "ctl")] * 3, [("D0", "mem"), ("D1", "mem"), ("D2", "mem"), ("…", "mem")], "想读多少读多少"),
            ("快速读", [("0b", "gold")] + [("地址", "ctl")] * 3 + [("空", "io")], [("D0", "mem"), ("D1", "mem"), ("…", "mem")], "多空一个字节，时钟可以更快"),
            ("擦一个扇区", [("20", "gold")] + [("地址", "ctl")] * 3, [], "4 KiB 全变成 ff"),
            ("写", [("02", "gold")] + [("地址", "ctl")] * 3 + [("D0", "data"), ("D1", "data"), ("…", "data")], [], "一次最多 256 个字节")]
    for k, (name, out, back, note) in enumerate(rows):
        y = 20 + k * 46
        f.text(x0 - 14, y + 15, name, 13, "f-ink", anchor="end", weight=650)
        x = x0
        for s, r in out + back:
            f.rect(x, y, w - 3, 30, f"f-{r}", 4, 'stroke-width="1.3"')
            f.text(x + (w - 3) / 2, y + 15, s, 12.5, "f-ink", mono=s.isascii(), weight=650)
            x += w
        f.text(x + 10, y + 15, note, 11.8, "f-ink2", anchor="start")
    f.text(420, 254, "绿色的是 flash 送回来的，其余是我们送出去的。每条命令都从拉低片选开始，到放开片选结束", 12.5, "f-ink")
    return f


@fig("periph_boot")
def periph_boot():
    f = Fig(840, 300)
    st = f.stack(40, 30, 150, [("启动 ROM", 40, "gold"), ("外设", 34, "io"), ("flash 窗口", 74, "mem"), ("RAM", 92, "comb")])
    for n, a in (("启动 ROM", "0x0000_1000"), ("flash 窗口", "0x2000_0000"), ("RAM", "0x8000_0000")):
        f.text(200, st[n].y + 11, a, 11.5, "f-ink2", mono=True, anchor="start")
    f.text(115, 290, "地址从上往下增加", 11.5, "f-ink2")
    steps = [("复位，从 ROM 里开始执行", "gold"), ("串口上有人要送程序吗？听一小会儿", "ctl"), ("读 flash 里 0x10_0000 处的头：魔数对吗？", "ctl"), ("把程序抄进 RAM，边抄边算校验和", "comb"),
             ("fence.i，跳到程序的入口", "gold")]
    y, prev = 24, None
    for k, (s, r) in enumerate(steps):
        b = f.box(330, y, 316, 36, s, role=r, size=12.8)
        if prev:
            f.wire(prev.b, "v", b.y, role="ink")
        prev = b
        steps[k] = b
        y += 54
    ser = f.box(700, 98, 122, 84, "", role="hot")
    f.text(761, 116, "串口模式", 13, "f-ink", weight=650)
    f.text(761, 152, "等着收程序，\n收完也算校验和", 11.5, "f-ink2")
    f.wire(steps[1].r, "h", 761, "v", ser.y, role="hot")
    f.text(690, 86, "有", 12, "t-hot", weight=650)
    f.wire(steps[2].r, "h", ser.x, role="hot")
    f.text(672, 138, "不对", 12, "t-hot", weight=650)
    f.wire(steps[3].r, "h", 730, "v", ser.y2, role="hot")
    f.text(690, 194, "校验和不对", 12, "t-hot", weight=650, anchor="middle", over=True)
    f.wire((790, ser.y2), "v", steps[4].cy, "h", steps[4].x2, role="ink")
    return f


@fig("periph_desc")
def periph_desc():
    f = Fig(840, 250)
    d = f.box(24, 70, 128, 96, "", role="gold")
    f.text(88, 92, "DMA", 15, "f-ink", weight=650)
    f.text(88, 132, "只记得现在\n这一段的四个字", 11.5, "f-ink2")
    xs = (236, 440, 644)
    vals = [("图的第 0 行", "屏幕第 40 行", "80"), ("图的第 1 行", "屏幕第 41 行", "80"), ("图的第 2 行", "屏幕第 42 行", "80")]
    for k, x in enumerate(xs):
        f.text(x + 80, 40, f"描述符 {k}", 13, "f-ink", weight=700)
        for i, (n, v) in enumerate(zip(("src", "dst", "len", "next"), (*vals[k], "" if k < 2 else "0"))):
            y = 56 + i * 32
            f.rect(x, y, 160, 29, "f-ctl" if n == "next" else "f-mem", 4, 'stroke-width="1.2"')
            f.text(x + 10, y + 15, n, 12.5, "f-ink", mono=True, weight=700, anchor="start")
            f.text(x + 58, y + 15, v, 12, "f-ink2", anchor="start")
        if k < 2:
            f.dot(x + 72, 56 + 96 + 15, "ctl", r=4)
            f.wire((x + 72, 167), "h", x + 182, "v", 70, "h", xs[k + 1], role="ctl", width=2)
    f.wire(d.r, "h", 190, "v", 70, "h", xs[0], role="ctl", width=2)
    f.text(420, 212, "处理器把三个描述符写在内存里，只告诉 DMA 第一个在哪里。每做完一段，DMA 自己去取下一个，", 12.5, "f-ink")
    f.text(420, 232, "直到 next = 0", 12.5, "f-ink")
    return f


@fig("periph_cohere")
def periph_cohere():
    f = Fig(840, 330)
    cols = [("① 源还在 cache 里", ("2", "hot", "脏"), ("1", "mem", ""), "读", "DMA 搬走的是 1", "处理器刚写的 2 还没有写回"),
            ("② cache 里有目的的旧值", ("0", "hot", "旧"), ("3", "mem", ""), "写", "处理器读到的是 0", "命中了，根本没有去看内存"),
            ("③ 目的在 cache 里是脏的", ("0", "hot", "脏"), ("4", "mem", ""), "写", "过一会儿内存又变回 0", "脏的一行被换出来，盖住了 4")]
    for k, (title, ca, me, act, res, why) in enumerate(cols):
        x = 16 + k * 276
        f.rect(x, 12, 256, 306, "f-paper", 10, 'stroke-width="1"')
        f.text(x + 128, 32, title, 13.5, "f-ink", weight=700)
        cpu = f.box(x + 18, 54, 96, 36, "处理器", role="io", size=13)
        cac = f.box(x + 18, 124, 96, 46, "", role="hot")
        f.text(x + 44, 147, ca[0], 19, "f-ink", mono=True, weight=700)
        f.text(x + 84, 147, ca[2], 13, "t-hot", weight=700)
        f.text(x + 18, 114, "D-cache", 11, "f-ink2", anchor="start")
        mem = f.box(x + 18, 206, 222, 42, "", role="mem")
        f.text(x + 44, 227, me[0], 19, "f-ink", mono=True, weight=700)
        f.text(x + 128, 227, "内存", 13, "f-ink", weight=650)
        d = f.box(x + 146, 124, 94, 46, "DMA", role="gold", size=14)
        f.wire(cpu.b, "v", cac.y, role="ink", both=True)
        if act == "读":
            f.wire((d.cx, mem.y), "v", d.y2, role="data", width=2.2)
        else:
            f.wire((d.cx, d.y2), "v", mem.y, role="data", width=2.2)
        f.text(d.cx + 9, 189, act, 12, "t-data", weight=700, anchor="start")
        if k == 2:
            f.wire((x + 66, cac.y2), "v", mem.y, role="hot", width=2.2)
            f.text(x + 74, 189, "换出", 12, "t-hot", weight=700, anchor="start")
        f.text(x + 128, 272, res, 13, "t-hot", weight=700)
        f.text(x + 128, 296, why, 11.6, "f-ink2")
    return f


@fig("periph_vga")
def periph_vga():
    f = Fig(840, 372)
    x0, y0, s = 60, 44, 0.62
    W, H = 800 * s, 525 * s * 0.86
    vw, vh = 640 * s, 480 * s * 0.86
    f.rect(x0, y0, W, H, "f-io", 6, 'stroke-width="1.2"')
    f.rect(x0, y0, vw, vh, "f-mem", 4, 'stroke-width="1.6"')
    f.text(x0 + vw / 2, y0 + vh / 2 - 10, "看得见的 640 × 480", 15, "f-ink", weight=700)
    f.text(x0 + vw / 2, y0 + vh / 2 + 14, "从左到右、从上到下，一个时钟一个像素", 12, "f-ink2")
    sx0, sx1 = x0 + 656 * s, x0 + 752 * s
    f.rect(sx0, y0, sx1 - sx0, H, "f-hot", 0, 'stroke-width="1" opacity=".75"')
    sy0, sy1 = y0 + 490 * s * 0.86, y0 + 492 * s * 0.86 + 3
    f.rect(x0, sy0, W, sy1 - sy0, "f-hot", 0, 'stroke-width="1" opacity=".75"')
    f.text((sx0 + sx1) / 2, y0 + vh / 2, "行\n同\n步", 12.5, "f-ink", weight=650)
    f.text(x0 + vw / 2, y0 + H + 14, "帧同步在这两行", 11.5, "t-hot", weight=650)
    f.text(x0 + vw / 2, 28, "640", 12, "f-ink2", mono=True)
    f.brace(x0 + vw + 1, x0 + W, 38, "160 个像素看不见", up=True, role="hot", size=11.8)
    x1 = 600
    rows = [("", "一行（像素）", "一帧（行）"), ("看得见", "640", "480"), ("前肩", "16", "10"), ("同步", "96", "2"), ("后肩", "48", "33"), (("合计", "gold"), ("800", "gold"), ("525", "gold"))]
    f.grid(x1, 52, rows, [64, 88, 78], rh=30, size=12.5)
    f.text(x1 + 115, 256, "800 × 525 = 420,000 个像素时间", 12.3, "f-ink", weight=650)
    f.text(x1 + 115, 278, "25 MHz ÷ 420,000 = 每秒 59.5 帧", 12.3, "f-ink", weight=650)
    f.text(x1 + 115, 304, "看不见的部分要送黑色，", 11.8, "f-ink2")
    f.text(x1 + 115, 322, "同步信号平时是 1，同步时是 0", 11.8, "f-ink2")
    return f


@fig("periph_double")
def periph_double():
    f = Fig(840, 250)
    x0, fw = 128, 226
    f.text(420, 16, "两块画面轮流用：显示的永远是画完了的那一块", 13.5, "f-ink", weight=700)
    for k in range(3):
        x = x0 + k * fw
        f.rect(x, 44, 26, 176, "f-hot", 2, 'stroke-width="0" opacity=".55"')
        f.text(x + 13, 34, "消隐", 11.5, "t-hot", weight=650)
    for y, n in ((70, "在显示"), (122, "在画"), (174, "写 FRAME")):
        f.text(x0 - 14, y, n, 13, "f-ink", anchor="end", weight=650)
    names = [("A", "gold"), ("B", "comb")]
    for k in range(3):
        x = x0 + 26 + k * fw
        n, r = names[k % 2]
        f.rect(x, 54, fw - 28, 32, f"f-{r}", 5, 'stroke-width="1.3"')
        f.text(x + (fw - 28) / 2, 70, f"画面 {n}", 13, "f-ink", weight=650)
        n2, r2 = names[(k + 1) % 2]
        ww = (120, 150, 96)[k]
        f.rect(x + 4, 106, ww, 32, f"f-{r2}", 5, 'stroke-width="1.3"')
        f.text(x + 4 + ww / 2, 122, f"画到 {n2} 上", 12.5, "f-ink")
        px = x + 4 + ww + 8
        f.dot(px, 174, "ctl", r=5)
        f.text(px + 10, 174, f"登记 {n2}", 11.8, "t-ctl", weight=650, anchor="start")
        f.wire((px, 180), "v", 204, "h", x0 + (k + 1) * fw + 13, "v", 90, role="ctl", dash=True) if k < 2 else None
    f.text(420, 238, "登记之后，要等到下一次消隐才真的换过去，所以一帧里不会半新半旧", 12.5, "f-ink2")
    return f
