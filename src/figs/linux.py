"""“启动 Linux”那一章（linux）的手绘图。
颜色：内核 comb，硬件 seq，内存和 cache mem，用户程序 ctl，新写的指令 data，过期的内容 hot。"""
from figlib import Fig, tw
from reg import fig

THIN = 'stroke-width="1.3"'
FREE = 'stroke-width="1.1" stroke-dasharray="4 4"'


@fig("linux_contract")
def linux_contract():
    f = Fig(860, 262)
    cols = [("锁、计数器", "几万次", "A 扩展", "amo、lr、sc"), ("用户程序", "ecall 进内核", "U 模式", "M 模式管着它"), ("时间片、sleep", "一秒 100 次", "定时器中断", "CLINT"),
            ("终端", "收发每个字符", "串口中断", "16550 和 PLIC"), ("一切", "代码和数据", "内存", "16 MiB 以上"), ("刚写进内存的代码", "装完一个程序", "fence.i", "写回并作废 cache")]
    w, gap, x0 = 132, 11, 6
    f.group(2, 26, 856, 92, "Linux 内核里谁要用", "comb")
    f.group(2, 158, 856, 92, "", "seq")
    for i, (a, a2, b, b2) in enumerate(cols):
        x = x0 + 4 + i * (w + gap - 1.6)
        up = f.box(x, 46, w, 56, a, a2, role="comb", size=13.5)
        dn = f.box(x, 178, w, 56, b, b2, role="seq", size=13.5)
        f.wire(up.b, "v", dn.y - 2, role="ink", width=1.8)
    f.raw('<rect x="83" y="148" width="118" height="20" rx="6" class="b-paper"/>')
    f.text(142, 158, "处理器和平台要给的", 12, "t-seq", weight=650)
    return f


@fig("linux_image")
def linux_image():
    f = Fig(860, 268)
    y, h = 118, 58
    parts = [("两条\n指令", 52, "hot", "8000_0000"), ("内核，带着根文件系统", 262, "comb", ""), ("固件", 66, "seq", "8038_0000"), ("设备树", 74, "gold", "8038_0040"),
             ("resume", 74, "io", "8038_8000"), ("你的程序包", 104, "ctl", "8039_0000"), ("空闲内存，到 83ff_ffff 为止", 212, "paper", "")]
    x, box = 8, {}
    for name, w, role, at in parts:
        f.rect(x, y, w, h, f"f-{role}", 3, THIN if role != "paper" else FREE)
        f.text(x + w / 2, y + h / 2, name, 12.5, "f-ink", weight=650)
        if at:
            f.text(x + 1, y + h + 14, at, 10.5, "f-ink2", anchor="start", mono=True)
        box[name] = (x, w)
        x += w
    head, fw, tree = 8 + 26, box["固件"][0] + 33, box["设备树"][0] + 37
    f.wire((head, 40), "v", y - 3, role="hot", width=2)
    f.text(head - 24, 26, "① 复位以后从这里取第一条指令", 12.5, "t-hot", anchor="start", weight=650)
    f.wire((head + 12, y - 2), "v", 84, "h", fw - 10, "v", y - 3, role="ink", width=1.8)
    f.text((head + fw) / 2, 72, "② 跳到固件", 12.5, "f-ink", weight=650)
    f.wire((fw, y + h + 24), "v", 218, "h", head, "v", y + h + 26, role="data", width=2)
    f.text((head + fw) / 2, 232, "③ 把内核开头的 8 个字节放回去，fence.i，然后跳进内核", 12.5, "t-data", weight=650)
    f.wire((fw + 14, y - 2), "v", 84, "h", tree, "v", y - 3, role="gold", width=1.8)
    f.text(tree + 8, 72, "a1 指着它", 12.5, "t-gold", anchor="start", weight=650)
    f.text(box["resume"][0] + 37, 208, "checkpoint 才用", 11.5, "f-ink2")
    return f


@fig("linux_resv")
def linux_resv():
    f = Fig(860, 236)
    x0, cw = 92, 63
    steps = [("A", "lr.w", "seq", "读到 7"), ("A", "addi", "io", "7 + 1"), ("!", "中断", "hot", ""), ("B", "lr.w", "seq", "读到 7"), ("B", "addi", "io", "7 + 1"), ("B", "sc.w", "mem", "写 8"),
             ("!", "中断", "hot", ""), ("A", "sc.w", "hot", "不写"), ("A", "lr.w", "seq", "读到 8"), ("A", "addi", "io", "8 + 1"), ("A", "sc.w", "mem", "写 9")]
    for who, y in (("A", 52), ("B", 112)):
        f.text(74, y + 16, f"线程 {who}", 13.5, "f-ink", anchor="end", weight=700)
        f.line(x0 - 6, y + 50, x0 + cw * len(steps), y + 50, width=0.6, cls="f-dash")
    spans, start = [], None
    for i, (who, op, role, sub) in enumerate(steps):
        x = x0 + i * cw
        if who == "!":
            f.rect(x + 14, 40, cw - 34, 122, "f-hot", 4, FREE)
            f.text(x + cw / 2 - 3, 26, "中断", 12, "t-hot", weight=650)
            f.text(x + cw / 2 - 3, 101, "换\n人", 12.5, "t-hot", weight=650)
        else:
            y = 46 if who == "A" else 106
            f.box(x, y, cw - 6, 28, op, role=role, size=12.5, mono=True, rx=5)
            f.text(x + (cw - 6) / 2, y + 40, sub, 11.5, "t-hot" if sub == "不写" else "f-ink2")
        if op == "lr.w":
            start = x + cw - 6
        elif start and (op == "sc.w" or who == "!"):
            spans.append((start, x + (14 if who == "!" else 6), who == "!"))
            start = None
    f.text(74, 194, "预约", 13.5, "f-ink", anchor="end", weight=700)
    f.line(x0 - 6, 202, x0 + cw * len(steps), 202, width=0.6)
    for a, b, cut in spans:
        f.rect(a, 186, b - a, 16, "f-seq", 3, THIN)
        if cut:
            f.text(b + 9, 194, "✕", 13, "t-hot", weight=700, anchor="start")
    f.text(x0 + cw * 7 + 28, 222, "预约没了，sc.w 返回 1，从 lr.w 重来", 12, "t-hot", weight=650)
    return f


@fig("linux_tree")
def linux_tree():
    f = Fig(860, 408)
    f.group(4, 18, 420, 380, "设备树", "gold")
    f.group(486, 18, 370, 380, "soc_top", "seq")
    rows = [(0, "/", "", None), (1, "chosen", "留给内核的话", None), (1, "memory@80000000", "", ("RAM，64 MiB", "mem")), (1, "cpus", "", None), (2, "cpu@0", "", ("core_sys，RV32IMAC", "seq")),
            (3, "cpu_intc: interrupt-controller", "", ("mip 的第 3、7、11 位", "seq")), (1, "soc", "simple-bus：一条总线", None), (2, "syscon@100000", "", ("关机口", "io")), (2, "clint@2000000", "", ("CLINT", "io")),
            (2, "interrupt-controller@c000000", "", ("PLIC", "io")), (2, "serial@10000000", "", ("串口 16550", "io")), (1, "poweroff", "往 syscon 写 0x5555", None)]
    box = {}
    for i, (d, name, sub, hw) in enumerate(rows):
        x, y = 22 + d * 24, 46 + i * 30
        if d:
            f.line(x - 14, y, x - 4, y, width=1, cls="f-dash")
        f.text(x, y, name, 13, "f-ink", anchor="start", mono=True, weight=650 if hw else None)
        end = x + tw(name, 13, True) * (1.03 if hw else 1) + 10
        if sub:
            f.text(end, y, sub, 11.5, "f-ink2", anchor="start")
        if hw:
            box[hw[0][:4]] = f.box(528, y - 13, 190, 26, hw[0], role=hw[1], size=12.8, rx=5)
            f.wire((end, y), "h", 525, role="gold", width=1.4)
    irq, clint, plic, uart = box["mip "], box["CLIN"], box["PLIC"], box["串口 1"]
    f.wire(clint.r, "h", 750, "v", irq.cy + 6, "h", 721, role="hot", width=1.6)
    f.wire((718, plic.cy - 5), "h", 792, "v", irq.cy - 6, "h", 721, role="hot", width=1.6)
    f.wire(uart.r, "h", 750, "v", plic.cy + 6, "h", 721, role="hot", width=1.6)
    f.text(756, (clint.cy + irq.cy) / 2, "3、7", 11.5, "t-hot", anchor="start", weight=650)
    f.text(798, (plic.cy + irq.cy) / 2, "11", 11.5, "t-hot", anchor="start", weight=650)
    f.text(756, (plic.cy + uart.cy) / 2 + 4, "10 号", 11.5, "t-hot", anchor="start", weight=650)
    return f


@fig("linux_signal")
def linux_signal():
    f = Fig(860, 268)
    a = f.box(10, 96, 128, 62, "用户程序", "正在运行", role="ctl")
    b = f.box(196, 34, 190, 62, "内核：setup_rt_frame", "在用户栈上写一个信号帧", role="comb", size=13)
    c = f.box(444, 96, 142, 62, "处理函数", "也是用户程序里的", role="ctl")
    d = f.box(644, 96, 206, 62, "栈上的两条指令", "li a7, 139；ecall", role="data")
    e = f.box(400, 196, 200, 56, "内核：rt_sigreturn", "从信号帧恢复全部寄存器", role="comb", size=13)
    f.wire(a.p("t", 0.6), "v", 65, "h", 193, role="hot", width=1.8)
    f.text(96, 50, "信号来了", 12, "t-hot", weight=650)
    f.wire(b.r, "h", 515, "v", 93, role="ink", width=1.8)
    f.text(452, 50, "ra 指着栈上那两条", 12, "f-ink2", anchor="start")
    f.wire(c.r, "h", 641, role="ink", width=1.8)
    f.text(615, 116, "ret", 12.5, "f-ink", mono=True, weight=650)
    f.wire(d.b, "v", 224, "h", 603, role="ink", width=1.8)
    f.wire(e.l, "h", 74, "v", 161, role="ink", width=1.8)
    f.text(230, 212, "接着被打断的那一条往下走", 12, "f-ink2")
    f.wire((330, 98), "v", 176, "h", 700, "v", 161, role="data", width=1.6, dash=True)
    f.text(336, 164, "就是这里写进去的", 12, "t-data", anchor="start", weight=650)
    return f


@fig("linux_stale")
def linux_stale():
    f = Fig(860, 344)

    def panel(x, title, d, i, ram, foot, role):
        f.text(x + 134, 16, title, 13.5, "f-ink", weight=700)
        f.group(x, 40, 268, 254, "", role)
        cpu = f.box(x + 14, 56, 240, 34, "处理器", role="seq", size=13)
        dc = f.box(x + 14, 136, 112, 52, "D-cache", d[0], role=d[1], size=13)
        ic = f.box(x + 142, 136, 112, 52, "I-cache", i[0], role=i[1], size=13)
        mm = f.box(x + 14, 232, 240, 46, "内存", ram[0], role=ram[1], size=13)
        f.text(x + 134, 318, foot, 12.5, f"t-{role}", weight=650)
        return cpu, dc, ic, mm

    cpu, dc, ic, mm = panel(4, "① 内核写栈上的两条指令", ("新的，脏", "data"), ("没有这一行", "io"), ("旧的", "hot"), "新内容只在 D-cache 里", "io")
    f.wire((dc.cx, cpu.y2), "v", dc.y - 2, role="data", width=2.2)
    f.text(dc.cx + 10, 113, "sw", 12.5, "t-data", mono=True, weight=700, anchor="start")
    cpu, dc, ic, mm = panel(296, "② ret 跳到那里去取指", ("新的，脏", "data"), ("旧的", "hot"), ("旧的", "hot"), "取到的是栈上从前的内容", "hot")
    f.wire((ic.cx, mm.y), "v", ic.y2 + 2, role="hot", width=2.2)
    f.wire((ic.cx, ic.y), "v", cpu.y2 + 2, role="hot", width=2.2)
    f.text(ic.cx + 8, 113, "取指", 12, "t-hot", weight=650, anchor="start")
    f.text(ic.cx + 8, 211, "miss", 12, "t-hot", weight=650, anchor="start")
    cpu, dc, ic, mm = panel(588, "③ 中间多一条 fence.i", ("写回，清空", "io"), ("清空，重取", "data"), ("新的", "data"), "两边看到的又一样了", "data")
    f.wire((dc.cx, dc.y2), "v", mm.y - 2, role="data", width=2.2)
    f.wire((ic.cx, mm.y), "v", ic.y2 + 2, role="data", width=2.2)
    f.wire((ic.cx, ic.y), "v", cpu.y2 + 2, role="data", width=2.2)
    return f


@fig("linux_walk")
def linux_walk():
    f = Fig(860, 292)
    f.text(6, 34, "虚拟地址", 12.5, "f-ink2", anchor="start", weight=650)
    b = f.bits(84, 18, [(31, 22, "VPN[1]", "ctl"), (21, 12, "VPN[0]", "seq"), (11, 0, "页内偏移", "data")], bit_w=17.5, h=32)
    satp = f.box(6, 128, 96, 40, "satp", "根页表在哪一页", role="gold", size=13, mono=True)

    def tbl(x, title, rows):
        f.text(x + 75, 96, title, 12.5, "f-ink", weight=650)
        f.grid(x, 108, [[r] for r in rows], [150], rh=25, head=False, size=12)
        return x

    x1, x2 = 176, 430
    tbl(x1, "第一级页表，1024 项", ["…", ("PPN", "ctl"), "…", "…"])
    tbl(x2, "第二级页表，1024 项", ["…", "…", ("PPN  D A G U X W R V", "seq"), "…"])
    f.wire(satp.r, "h", x1 - 3, role="gold", width=1.8)
    f.wire((b[0].cx, b[0].y2), "v", 68, "h", x1 - 20, "v", 145.5, "h", x1 - 3, role="ctl", width=1.8)
    f.wire((x1 + 150, 145.5), "h", x2 - 46, "v", 120, "h", x2 - 3, role="ctl", width=1.8)
    f.wire((b[1].cx, b[1].y2), "v", 78, "h", x2 - 20, "v", 170.5, "h", x2 - 3, role="seq", width=1.8)
    f.text(6, 250, "物理地址", 12.5, "f-ink2", anchor="start", weight=650)
    p1 = f.box(212, 234, 300, 32, "物理页号 PPN，22 位", role="seq", size=12.5, rx=4)
    p2 = f.box(512, 234, 210, 32, "页内偏移，原样照抄", role="data", size=12.5, rx=4)
    f.wire((x2 + 30, 183), "v", p1.y - 2, role="seq", width=1.8)
    f.wire((b[2].x2 - 30, b[2].y2), "v", 72, "h", 672, "v", p2.y - 2, role="data", width=1.8)
    f.note(780, 152, "每次取指、访存\n都要先走这一趟。\nTLB 记住最近的\n几十个结果，\n命中就不用走。", role="io", size=12)
    return f


@fig("linux_route")
def linux_route():
    f = Fig(860, 232)
    steps = [("S 模式", "sstatus、stvec …\nmedeleg、mideleg", "官方测试 rv32si", "seq"), ("Sv32 和 TLB", "取指、访存各一个\n缺页异常，sfence.vma", "模拟器先做，逐条对照", "seq"),
             ("OpenSBI", "M 态的固件\n内核搬到 S 态", "打出它的横幅", "comb"), ("带 MMU 的内核", "Buildroot 的\nqemu_riscv32_virt", "同一个 lock-step", "comb"), ("磁盘和更多内存", "virtio 或 SD 卡\n128 MiB 以上", "从块设备挂根文件系统", "mem")]
    w, gap, y = 152, 24, 46
    for i, (t, s, v, role) in enumerate(steps):
        x = 2 + i * (w + gap)
        f.badge(x + 14, 24, str(i + 1), role)
        f.text(x + 32, 24, t, 13.5, "f-ink", anchor="start", weight=700)
        f.rect(x, y, w, 72, f"f-{role}", 8, THIN)
        f.text(x + w / 2, y + 36, s, 12.2, "f-ink")
        f.rect(x, 146, w, 34, "f-paper", 6, FREE)
        f.text(x + w / 2, 163, v, 12, "f-ink2")
        f.line(x + w / 2, y + 73, x + w / 2, 144, width=1, cls="f-dash")
        if i < len(steps) - 1:
            f.wire((x + w + 2, y + 36), "h", x + w + gap - 3, role="ink", width=1.8)
    f.text(430, 210, "上一排是要做的事，下一排是怎样知道它做对了", 12.5, "f-ink2")
    return f
