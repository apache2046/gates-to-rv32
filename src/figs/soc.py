"""“SoC 与 C 程序”那一章（soc）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("soc_chip")
def soc_chip():
    f = Fig(840, 436)
    f.group(14, 10, 812, 350, "soc_top：这些都在芯片里面", role="io", size=12.5)
    core = f.box(150, 40, 330, 58, "core_sys", "只有两个口：取指令，读写数据", role="gold", size=15, mono=True)
    for y, s, who in ((54, "irq_timer  irq_software", "CLINT 来的"), (84, "irq_external", "PLIC 来的")):
        f.wire((560, y), "h", core.x2, role="ctl", dash=True)
        f.text(570, y, s, 12, "t-ctl", mono=True, weight=700, anchor="start")
        f.text(806, y, who, 12, "f-ink2", anchor="end")
    x = f.box(90, 136, 450, 38, "mbus crossbar", role="ctl", size=14.5)
    for cx, s in ((230, "ibus"), (400, "dbus")):
        f.wire((cx, core.y2), "v", x.y, role="data", both=True, bus=True)
        f.text(cx + 10, 118, s, 12, "t-data", mono=True, weight=700, anchor="start")
    ram = f.box(110, 210, 150, 42, "RAM", "128 KiB", role="mem", size=14)
    br = f.box(350, 210, 160, 42, "mbus → APB 桥", role="ctl", size=13.5)
    f.wire((185, x.y2), "v", ram.y, role="data", both=True, bus=True)
    f.wire((430, x.y2), "v", br.y, role="data", both=True, bus=True)
    f.text(560, 155, "上一章的部件，一个没改", 12, "f-ink2", anchor="start")
    f.rect(34, 278, 772, 6, "b-io", 3)
    f.wire((430, br.y2), "v", 278, role="io", both=True)
    devs = [("关机口", "", "io"), ("CLINT", "定时器", "io"), ("PLIC", "外部中断", "io"), ("UART", "10 号中断", "comb"), ("GPIO", "1 号中断", "comb")]
    for i, (n, sub, role) in enumerate(devs):
        b = f.box(34 + i * 110, 302, 98, 44, n, sub or None, role=role, size=13)
        f.wire((b.cx, 284), "v", b.y, role="io", both=True)
    e = f.box(588, 302, 218, 44, "留给后面的章节", "SPI  PWM  DMA  显示  加速器", role="io", size=12.5, dash=True)
    f.wire((e.cx, 284), "v", e.y, role="io", both=True, dash=True)
    # 芯片外面
    for i, (n, pin) in {0: ("测试台", "halt"), 3: ("终端", "uart_tx / rx"), 4: ("灯、按键", "gpio")}.items():
        x0 = 34 + i * 110
        f.box(x0, 392, 98, 34, n, role="gold", size=13)
        f.wire((x0 + 49, 346), "v", 392, role="gold", both=i != 0)
        f.text(x0 + 56, 372, pin, 11.2, "f-ink2", mono=True, anchor="start")
    f.text(690, 409, "芯片外面，仿真里由 C++ 扮演", 12, "f-ink2")
    return f


@fig("soc_map")
def soc_map():
    f = Fig(840, 414)
    f.text(132, 18, "全部地址，4 GiB", 13.5, "f-ink", weight=700)
    f.text(446, 18, "外设那一段", 13.5, "f-ink", weight=700)
    f.text(733, 18, "GPIO 的 4 KiB", 13.5, "f-ink", weight=700)
    a = [(40, 96, "外设，在 APB 桥后面", "0x0000_0000", "io", False), (138, 40, "flash 窗口，以后再装", "0x2000_0000", "io", True),
         (180, 62, "什么也没有", "0x3000_0000", None, True), (244, 74, "RAM，128 KiB", "0x8000_0000", "mem", False), (320, 62, "什么也没有", "0x8002_0000", None, True)]
    for y, h, name, addr, role, dash in a:
        if role:
            f.rect(100, y, 150, h, f"f-{role}", 5, 'stroke-width="1.4"' + (' stroke-dasharray="5 4"' if dash else ""))
        else:
            f.rect(100, y, 150, h, "f-paper", 5, 'stroke-width="1.1" stroke-dasharray="4 4"')
        f.text(175, y + h / 2, name, 12.5, "f-ink" if role else "f-dim", weight=650 if role else None)
        f.text(94, y + 9, addr, 11.2, "f-ink2", mono=True, anchor="end")
    f.text(175, 396, "访问空的地方：异常", 12, "t-hot", weight=650)
    b = [("关机口", "0x0010_0000", "4 KiB"), ("CLINT", "0x0200_0000", "64 KiB"), ("PLIC", "0x0c00_0000", "4 MiB"), ("UART", "0x1000_0000", "4 KiB"), ("GPIO", "0x1001_0000", "4 KiB")]
    for i, (n, addr, size) in enumerate(b):
        y = 40 + i * 50
        r = f.rect(336, y, 220, 42, "f-comb" if n == "GPIO" else "f-io", 5, 'stroke-width="1.4"')
        f.text(350, r.cy, n, 13.5, "f-ink", anchor="start", weight=700)
        f.text(544, r.cy - 8, addr, 11.8, "f-ink", mono=True, anchor="end")
        f.text(544, r.cy + 9, size, 11.5, "f-ink2", anchor="end")
    f.rect(336, 290, 220, 62, "f-paper", 5, 'stroke-width="1.1" stroke-dasharray="4 4"')
    f.text(446, 310, "SPI、PWM、DMA……", 12, "f-dim")
    f.text(446, 332, "从 0x1002_0000 起，每个隔 0x1_0000", 11.2, "f-dim")
    f.line(250, 40, 336, 40, role="io", width=1.1, dash=True)
    f.line(250, 136, 336, 352, role="io", width=1.1, dash=True)
    c = [("OUT", "0x00"), ("IN", "0x04"), ("IE_RISE", "0x08"), ("IE_FALL", "0x0c"), ("IP", "0x10")]
    for i, (n, off) in enumerate(c):
        y = 40 + i * 40
        r = f.rect(646, y, 174, 36, "f-comb", 4, 'stroke-width="1.3"')
        f.text(660, r.cy, n, 13, "f-ink", mono=True, weight=700, anchor="start")
        f.text(808, r.cy, off, 11.8, "f-ink2", mono=True, anchor="end")
    f.rect(646, 242, 174, 110, "f-paper", 4, 'stroke-width="1.1" stroke-dasharray="4 4"')
    f.text(733, 297, "没有寄存器，读出 0", 12, "f-dim")
    f.line(556, 240, 646, 40, role="comb", width=1.1, dash=True)
    f.line(556, 282, 646, 352, role="comb", width=1.1, dash=True)
    f.text(588, 386, "最高几位选走哪条路，中间的选外设，低 12 位选寄存器", 12, "f-ink2")
    return f


@fig("soc_uart")
def soc_uart():
    f = Fig(840, 300)
    f.group(122, 12, 596, 274, "uart16550", role="io", size=12.5)
    y1, y2 = 74, 204
    thr = f.box(150, y1 - 22, 90, 44, "THR", "写 +0", role="data", size=13.5, mono=True)
    rbr = f.box(150, y2 - 22, 90, 44, "RBR", "读 +0", role="data", size=13.5, mono=True)
    for y, s in ((y1, "tx"), (y2, "rx")):
        for i in range(8):
            f.rect(290 + i * 15, y - 15, 15, 30, "f-mem", 2, 'stroke-width="1.1"')
        f.text(350, y - 26 if s == "tx" else y + 27, "FIFO，16 个字节", 12, "f-ink2")
    ts = f.reg(480, y1 - 23, 130, 46, "发送移位", "fsm 那一章", role="seq", size=13)
    rs = f.reg(480, y2 - 23, 130, 46, "接收移位", "fsmd 那一章", role="seq", size=13)
    f.wire(thr.r, "h", 288, role="data", bus=True)
    f.wire((411, y1), "h", ts.x, role="data", bus=True)
    f.wire(ts.r, "h", 770, role="data")
    f.wire((770, y2), "h", rs.x2, role="data")
    f.wire(rs.l, "h", 411, role="data", bus=True)
    f.wire((289, y2), "h", rbr.x2, role="data", bus=True)
    f.text(786, y1, "tx", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.text(786, y2, "rx", 13, "f-ink", mono=True, weight=700, anchor="start")
    d = f.box(490, 118, 110, 42, "分频", "每 1/16 位一下", role="ctl", size=13)
    f.wire(d.t, "v", ts.y2, role="ctl")
    f.wire(d.b, "v", rs.y, role="ctl")
    l = f.box(150, 118, 90, 42, "LSR", "读 +5", role="ctl", size=13.5, mono=True)
    f.wire((330, y1 + 15), "v", 130, "h", l.x2, role="ctl")
    f.text(343, 122, "空了：THRE = 1", 11.8, "t-ctl", weight=650, anchor="start")
    f.wire((330, y2 - 15), "v", 149, "h", l.x2, role="ctl")
    f.text(343, 158, "不空：DR = 1", 11.8, "t-ctl", weight=650, anchor="start")
    for y in (y1, 139, y2):
        f.wire((60, y), "h", 150, role="data", both=True, bus=True)
    f.text(52, 139, "APB", 13, "f-ink", weight=700, anchor="end")
    f.text(420, 262, "处理器只碰三个寄存器：先看 LSR，再写 THR 或者读 RBR", 12.5, "f-ink2")
    return f


@fig("soc_trap")
def soc_trap():
    f = Fig(840, 366)
    lanes = [(30, "硬件", "ctl"), (128, "trap.S", "seq"), (226, "C 函数", "comb")]
    for y, n, role in lanes:
        f.rect(14, y, 556, 86, "f-paper", 8, 'stroke-width="1"')
        f.text(28, y + 16, n, 13.5, f"t-{role}", weight=700, anchor="start")

    def step(x, y, w, no, a, b, role):
        r = f.box(x, y, w, 46, a, b, role=role, size=12.5)
        f.badge(x, y, str(no), role=role, r=10)
        return r
    s1 = step(92, 52, 176, 1, "跳进来", "记 mepc、mcause，关中断", "ctl")
    s2 = step(120, 150, 170, 2, "保存 16 个寄存器", "sp 往下挪 64 字节", "seq")
    s3 = step(200, 248, 220, 3, "trap_handler → on_tick", "先问原因，再叫登记过的函数", "comb")
    s4 = step(334, 150, 160, 4, "原样取回来", "sp 挪回去", "seq")
    s5 = step(386, 52, 170, 5, "mret", "pc ← mepc，开中断", "ctl")
    f.wire((180, s1.y2), "v", s2.y, role="ink")
    f.wire((230, s2.y2), "v", s3.y, role="ink")
    f.wire((400, s3.y), "v", s4.y2, role="ink")
    f.wire((450, s4.y), "v", s5.y2, role="ink")
    f.text(300, 20, "时间从左往右", 11.5, "f-dim")
    # 栈
    f.text(724, 18, "这时的栈", 13.5, "f-ink", weight=700)
    f.rect(650, 32, 150, 76, "f-io", 5, 'stroke-width="1.2"')
    f.text(725, 70, "被打断的程序", 12.5, "f-ink2")
    regs = ["t6  t5  t4  t3", "a7  a6  a5  a4", "a3  a2  a1  a0", "t2  t1  t0  ra"]
    for i, s in enumerate(regs):
        r = f.rect(650, 108 + i * 30, 150, 30, "f-seq", 2, 'stroke-width="1.2"')
        f.text(r.cx, r.cy, s, 12.5, "f-ink", mono=True, weight=650)
    f.rect(650, 228, 150, 52, "f-comb", 5, 'stroke-width="1.2"')
    f.text(725, 246, "C 函数自己的栈", 12, "f-ink")
    f.text(725, 264, "用到 s0 也存在这里", 11.5, "f-ink2")
    f.wire((725, 290), "v", 318, role="hot", width=2)
    f.text(738, 306, "往低地址长", 11.8, "t-hot", weight=650, anchor="start")
    f.text(642, 108, "原来的 sp", 11.5, "f-ink2", anchor="end")
    f.text(642, 228, "sp − 64", 11.5, "f-ink2", anchor="end", mono=False)
    f.text(420, 350, "s0 – s11 不在第 2 步的名单里：按调用约定，C 函数用到它们时自己会存、会还", 12.5, "f-ink2")
    return f


@fig("soc_bench")
def soc_bench():
    f = Fig(840, 330)
    chip = f.box(330, 96, 190, 130, "soc_top", "Verilator 翻译成 C++ 类", role="gold", size=16, mono=True)
    f.wire((425, 52), "v", chip.y, role="ctl")
    f.text(425, 38, "clk、rst：每个周期 clk 变 0，再变 1", 12.5, "f-ink", weight=650)
    m = f.box(30, 60, 200, 56, "装程序", "直接写进 RAM 的数组", role="mem", size=13.5)
    f.wire(m.r, "h", 290, "v", 130, "h", chip.x, role="mem")
    n = f.box(30, 190, 200, 56, "指令集模拟器", "同一个程序，逐条对照", role="comb", size=13.5)
    f.wire((chip.x, 196), "h", 290, "v", n.cy, "h", n.x2, role="comb")
    f.text(280, 180, "ret", 12, "t-comb", mono=True, weight=700, anchor="end")
    t = f.box(630, 60, 180, 56, "终端", "只看 tx，只动 rx", role="io", size=13.5)
    f.wire((chip.x2, 130), "h", 576, "v", t.cy, "h", t.x, role="io", both=True)
    f.text(586, 76, "uart_tx / rx", 11.5, "f-ink2", mono=True, anchor="middle")
    q = f.box(630, 190, 180, 56, "统计、波形", "周期都花在哪", role="io", size=13.5)
    f.wire((chip.x2, 196), "h", 576, "v", q.cy, "h", q.x, role="io")
    f.text(590, 184, "perf", 12, "f-ink2", mono=True)
    s = f.box(330, 266, 190, 36, "关机口：halt、code", role="io", size=12.5)
    f.wire((425, chip.y2), "v", s.y, role="io")
    f.text(620, 285, "halt = 1，主循环结束", 12, "f-ink2", anchor="start")
    return f
