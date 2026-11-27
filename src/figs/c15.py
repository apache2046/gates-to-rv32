"""第 15 章的手绘图：SoC 的框图、存储映射、从 C 到 hex、两种仿真器。"""
from figlib import Fig
from reg import fig


@fig("c15_soc")
def soc():
    f = Fig(800, 344)
    f.group(20, 28, 760, 296, "soc.sv", role="io")
    core = f.box(48, 86, 150, 180, "rv32_core", "第 14 章的处理器核", role="seq", size=14.5, mono=True)
    dec = f.box(268, 150, 96, 56, "地址译码", "看最高 4 位", role="ctl", size=13)
    ys = [70, 138, 206, 274]
    names = [("RAM", "64 KiB：程序和数据", "mem", "0x0…"), ("uart_tx", "第 6 章的串口发送器", "comb", "0x1…"),
             ("GPIO", "8 位输出寄存器", "comb", "0x3…"), ("timer", "mtime / mtimecmp", "comb", "0x2…")]
    boxes = []
    for (name, sub, role, base), y in zip(names, ys):
        b = f.box(470, y - 26, 180, 52, name, sub, role=role, size=13.5, mono=True)
        boxes.append(b)
        f.wire((364, 178), "h", 410, "v", y, "h", 470, role="ink")
        f.text(440, y + 12, base, 10.5, "t-ctl", mono=True, weight=700)
    f.dot(410, 178, "ink")
    f.wire((198, 178), "h", dec.x, role="ink", width=2.4, both=True)
    f.text(233, 160, "访存口", 11.5, "f-ink")
    f.text(233, 196, "地址、数据\n读 / 写", 10.5, "f-ink2")
    # 取指口直接接 RAM
    f.wire((198, 110), "h", 330, "v", 56, "h", 470, role="mem", width=2)
    f.text(300, 44, "取指口：只读 RAM", 11, "t-mem", weight=650)
    # 引脚
    f.wire(boxes[1].r, "h", 768, role="ink")
    f.text(712, boxes[1].cy - 11, "uart_txd", 10.5, "f-ink", mono=True, weight=650)
    f.wire(boxes[2].r, "h", 768, role="ink", bus=True)
    f.text(712, boxes[2].cy - 11, "gpio[7:0]", 10.5, "f-ink", mono=True, weight=650)
    # 中断
    f.wire((boxes[3].cx, boxes[3].y2), "v", 312, "h", 123, "v", core.y2, role="hot", width=2)
    f.text(330, 302, "irq_timer：定时器的中断请求", 11, "t-hot", weight=650)
    return f


@fig("c15_map")
def memmap():
    f = Fig(800, 300)
    # 左：整个 4 GiB 地址空间
    f.text(150, 18, "4 GiB 的地址空间", 12.5, "f-ink", weight=700)
    rows = [("hole", "没有东西", "", 24), ("comb", "GPIO", "0x3000_0000", 24), ("hole", "空着", "", 20),
            ("comb", "定时器", "0x2000_0000", 24), ("hole", "空着", "", 20), ("comb", "串口", "0x1000_0000", 24),
            ("hole", "空着", "", 20), ("mem", "RAM　64 KiB", "0x0000_0000", 46)]
    y = 40
    ram_box = None
    for role, name, addr, h in rows:
        if role == "hole":
            f.rect(96, y, 150, h, "f-paper", 4, 'stroke-width="1" stroke-dasharray="4 3"')
            f.text(171, y + h / 2, name, 10, "f-ink2")
        else:
            f.rect(96, y, 150, h, f"f-{role}", 4, 'stroke-width="1.3"')
            f.text(171, y + h / 2, name, 12, "f-ink", weight=650)
            f.text(88, y + h - 8, addr, 10.5, "f-ink2", anchor="end", mono=True)
        if role == "mem":
            ram_box = (y, h)
        y += h + 2
    # 右：RAM 里面
    f.text(580, 18, "RAM 里面（hello 这个程序）", 12.5, "f-ink", weight=700)
    segs = [("栈：从最高处往下长", "seq", 44, "0x0001_0000"), ("空闲", "paper", 70, ""), (".bss　没有初值的全局变量", "gold", 30, ""),
            (".rodata　字符串、常数", "ctl", 30, ""), (".text　指令（启动代码在最前面）", "mem", 54, "")]
    y = 40
    x = 440
    for name, role, h, addr in segs:
        extra = 'stroke-width="1.3"' + (' stroke-dasharray="4 3"' if role == "paper" else "")
        f.rect(x, y, 280, h, f"f-{role}", 4, extra)
        f.text(x + 140, y + h / 2, name, 11.5, "f-ink2" if role == "paper" else "f-ink", weight=600)
        if addr:
            f.text(x + 288, y + 6, addr, 10.5, "f-ink2", anchor="start", mono=True)
        y += h + 2
    f.text(x + 288, y - 8, "0x0000_0000", 10.5, "f-ink2", anchor="start", mono=True)
    f.wire((x + 30, 40 + 44), "v", 40 + 44 + 26, role="seq", width=2)
    # 连接线：RAM 放大
    ry, rh = ram_box
    f.raw(f'<path d="M246,{ry} L{x},40 M246,{ry + rh} L{x},{y - 2}" class="f-wire s-dim" stroke-dasharray="4 4" stroke-width="1.1"/>')
    return f


@fig("c15_flow")
def flow():
    f = Fig(800, 276)
    src = [("hello.c", "你的程序"), ("lib.c", "打印函数"), ("crt0.S", "启动代码")]
    for k, (name, sub) in enumerate(src):
        f.box(20, 30 + k * 62, 104, 48, name, sub, role="comb", size=12.5, mono=True)
        f.wire((124, 54 + k * 62), "h", 150, "v", 116, "h", 170, role="ink", arrow=(k == 1))
    gcc = f.box(170, 86, 110, 60, "gcc", "编译、汇编、链接", role="ctl", size=14, mono=True)
    ld = f.box(170, 186, 110, 44, "link.ld", "各段放在哪里", role="gold", size=12.5, mono=True)
    f.wire(ld.t, "v", gcc.y2, role="ink")
    elf = f.box(320, 92, 96, 48, "hello.elf", "带符号表", role="mem", size=12.5, mono=True)
    f.wire(gcc.r, "h", elf.x, role="ink")
    oc = f.box(446, 92, 96, 48, "objcopy", "只留内容", role="ctl", size=12.5, mono=True)
    f.wire(elf.r, "h", oc.x, role="ink")
    hexf = f.box(572, 92, 96, 48, "hello.hex", "每行一个字", role="mem", size=12.5, mono=True)
    f.wire(oc.r, "h", hexf.x, role="ink")
    f.wire((elf.cx, elf.y2), "v", 196, role="ink")
    f.box(320, 196, 96, 40, "objdump", "反汇编来看", role="io", size=12, mono=True)
    users = [("rvsim", "模拟器", 22), ("Icarus", "仿真", 92), ("Verilator", "仿真", 162), ("FPGA", "第 16 章", 232)]
    for name, sub, y in users:
        b = f.box(704, y - 14, 84, 46, name, sub, role="seq", size=12, mono=name != "FPGA")
        f.wire((668, 116), "h", 686, "v", b.cy, "h", b.x, role="ink")
    f.dot(686, 116, "ink")
    return f


@fig("c15_sims")
def sims():
    f = Fig(800, 214)
    f.text(20, 22, "Icarus Verilog：解释执行", 12.5, "f-ink", anchor="start", weight=700)
    a = f.box(20, 40, 100, 44, "*.sv", role="comb", size=13, mono=True)
    b = f.box(160, 40, 110, 44, "iverilog", "翻译", role="ctl", size=13, mono=True)
    c = f.box(310, 40, 120, 44, "tb_soc.vvp", "事件表", role="mem", size=12.5, mono=True)
    d = f.box(470, 40, 110, 44, "vvp", "一条条解释", role="seq", size=13, mono=True)
    for p, q in ((a, b), (b, c), (c, d)):
        f.wire(p.r, "h", q.x, role="ink")
    f.text(600, 62, "每个信号每次变化都是一个事件\n四态（0、1、x、z），带延迟", 11, "f-ink2", anchor="start")
    f.text(20, 122, "Verilator：先变成 C++ 再编译", 12.5, "f-ink", anchor="start", weight=700)
    a2 = f.box(20, 140, 100, 44, "*.sv", role="comb", size=13, mono=True)
    b2 = f.box(160, 140, 110, 44, "verilator", "翻译", role="ctl", size=13, mono=True)
    c2 = f.box(310, 140, 120, 44, "Vsoc.cpp", "一个 C++ 类", role="mem", size=12.5, mono=True)
    d2 = f.box(470, 140, 110, 44, "c++ -O2", "+ main.cpp", role="ctl", size=13, mono=True)
    e2 = f.box(620, 140, 100, 44, "simsoc", "本机程序", role="seq", size=13, mono=True)
    for p, q in ((a2, b2), (b2, c2), (c2, d2), (d2, e2)):
        f.wire(p.r, "h", q.x, role="ink")
    f.text(20, 202, "每个时钟沿把整个电路按固定顺序算一遍；只有 0 和 1，没有延迟。", 11, "f-ink2", anchor="start")
    return f
