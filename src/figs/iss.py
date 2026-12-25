"""iss 一章的手绘图。角色：程序和数据用 mem（绿），模拟器用 comb（蓝），电路用 seq（橙），比较和出错用 hot（红）。"""
from figlib import Fig
from reg import fig


@fig("iss_role")
def role():
    f = Fig(840, 270)
    prog = f.box(20, 100, 128, 64, "同一个程序", "sum.hex", role="mem", size=14)
    cpu = f.box(250, 28, 250, 76, "你做的处理器（电路）", "每个周期、每根线都要算出来", role="seq", size=14)
    iss = f.box(250, 160, 250, 76, "指令集模拟器（软件）", "一条指令就是调用一个函数", role="comb", size=14)
    f.wire(prog.r, "h", 200, "v", cpu.cy, "h", cpu.x, role="ink")
    f.wire((200, prog.cy), "v", iss.cy, "h", iss.x, role="ink")
    f.dot(200, prog.cy, "ink")
    cmp_ = f.box(640, 92, 180, 80, "逐条比较", "寄存器、存储器、pc", role="hot", size=14)
    f.wire(cpu.r, "h", 570, "v", 114, "h", cmp_.x, role="ink")
    f.wire(iss.r, "h", 570, "v", 150, "h", cmp_.x, role="ink")
    f.text(536, 52, "结果", 12, "f-ink2")
    f.text(536, 186, "标准答案", 12, "f-ink2")
    f.text(375, 122, "写法完全不同，不容易错在同一个地方", 12, "f-ink2")
    f.text(730, 192, "第一条不一样的指令，就是出错的地方", 11.5, "f-ink2")
    f.text(375, 254, "不管用什么电路，也不管花几个周期", 12, "f-ink2")
    return f


@fig("iss_loop")
def loop():
    """主循环和分派表；圆圈里的数字是第几步写的。"""
    f = Fig(840, 372)
    f.text(120, 20, "step(cpu)：一条指令的一生", 14, "f-ink", weight=700)
    a = f.box(20, 44, 200, 50, "取指", "fetch：pc 处的 4 个字节", role="comb", size=14)
    b = f.box(20, 124, 200, 50, "看操作码", "bits(insn, 6, 0)", role="ctl", size=14)
    c = f.box(20, 204, 200, 50, "执行", "EXEC[操作码](cpu, insn)", role="data", size=14)
    d = f.box(20, 284, 200, 50, "更新 pc", "pc = next_pc", role="seq", size=14)
    for p, q in ((a, b), (b, c), (c, d)):
        f.wire(p.b, "v", q.y, role="ink")
    f.wire(d.l, "h", 7, "v", a.cy, "h", a.x, role="ink")
    f.badge(207, 56, "1", role="ink")
    f.text(420, 20, "EXEC：操作码 → 函数", 14, "f-ink", weight=700)
    rows = [("0110011", "op_reg", 2), ("0010011", "op_imm", 2), ("0110111", "op_lui", 2), ("0010111", "op_auipc", 2), ("1100011", "op_branch", 3),
            ("1101111", "op_jal", 3), ("1100111", "op_jalr", 3), ("0000011", "op_load", 4), ("0100011", "op_store", 4), ("1110011", "op_system", 5), ("0001111", "op_fence", 5)]
    roles = {2: "data", 3: "ctl", 4: "mem", 5: "io"}
    for i, (op, fn, n) in enumerate(rows):
        y = 40 + i * 29
        f.rect(300, y, 108, 26, "f-io", 4, 'stroke-width="1.1"')
        f.text(354, y + 13, op, 12.5, "f-ink", mono=True)
        f.rect(410, y, 128, 26, f"f-{roles[n]}", 4, 'stroke-width="1.3"')
        f.text(474, y + 13, fn, 12.5, "f-ink", mono=True, weight=700)
        f.badge(554, y + 13, str(n), role="ink", r=9)
    f.wire(c.r, "h", 296, role="data", width=2)
    f.text(258, 217, "查表", 12, "t-data", weight=650)
    f.text(706, 20, "函数能改的只有这些", 14, "f-ink", weight=700)
    f.box(610, 44, 200, 46, "cpu.x", "32 个寄存器，经过 set_reg", role="seq", size=14, mono=True)
    f.box(610, 104, 200, 46, "cpu.next_pc", "跳转才改；平时是 pc + 4", role="seq", size=14, mono=True)
    f.box(610, 164, 200, 46, "cpu.ram", "64 KiB，经过 store", role="mem", size=14, mono=True)
    f.box(610, 224, 200, 46, "cpu.uart", "地址 0x1000_0000", role="io", size=14, mono=True)
    f.text(710, 304, "圆圈里的数字：第几步写它", 12, "f-ink2")
    f.text(710, 326, "空表一格一格填满，模拟器就做完了", 12, "f-ink2")
    return f


@fig("iss_steps")
def steps():
    f = Fig(840, 236)
    data = [("step1", "取指、译码", "拆开一条机器码", "comb"), ("step2", "运算", "first.s", "data"), ("step3", "分支、跳转", "sum.s", "ctl"),
            ("step4", "取数、存数", "fact.s", "mem"), ("step5", "停机、串口", "hello.s", "io"), ("step6", "官方测试", "41 个全过", "gold")]
    prev = None
    for i, (name, what, runs, role) in enumerate(data):
        x = 12 + i * 139
        b = f.box(x, 50, 118, 62, name + ".py", what, role=role, size=13.5, mono=True)
        if prev:
            f.wire(prev.r, "h", b.x, role="ink")
        f.wire(b.b, "v", 148, role=role, width=1.5)
        f.rect(x, 150, 118, 34, "f-paper", 6, 'stroke-width="1.1"')
        f.text(x + 59, 167, runs, 12.5, "f-ink", mono=runs.endswith(".s"), weight=600)
        prev = b
    f.text(420, 20, "每个文件接着上一个写：from step1 import *", 13, "f-ink", weight=650)
    f.text(420, 210, "做完这一步，就能跑这样的程序", 12.5, "f-ink2")
    return f


@fig("iss_views")
def views():
    """寄存器里的数和有符号数，两个方向的换算。"""
    f = Fig(840, 208)
    a = f.box(70, 52, 280, 96, role="seq")
    f.text(210, 74, "寄存器里存的", 14, "f-ink", weight=700)
    f.text(210, 100, "0 到 4294967295", 13.5, "f-ink", mono=True)
    f.text(210, 126, "例：0xfffffff8 = 4294967288", 12, "f-ink2", mono=True)
    b = f.box(490, 52, 280, 96, role="data")
    f.text(630, 74, "当成有符号数来看", 14, "f-ink", weight=700)
    f.text(630, 100, "-2147483648 到 2147483647", 13.5, "f-ink", mono=True)
    f.text(630, 126, "例：-8", 12, "f-ink2", mono=True)
    f.wire((350, 82), "h", 490, role="data", width=2)
    f.text(420, 66, "signed(v)", 13, "t-data", mono=True, weight=700)
    f.wire((490, 118), "h", 350, role="seq", width=2)
    f.text(420, 136, "v & MASK", 13, "t-seq", mono=True, weight=700)
    f.text(420, 22, "位模式只有一个，读法有两种", 14, "f-ink", weight=700)
    f.text(420, 184, "slt、sra、blt、bge 要先换到右边再算；写回寄存器之前，都要换回左边", 12.5, "f-ink2")
    del a, b
    return f


@fig("iss_official")
def official():
    f = Fig(840, 300)
    f.text(420, 20, "一个官方测试：许多小项排成一串，第一个不对的让它停下", 14, "f-ink", weight=700)
    xs = [30, 204, 378, 552]
    boxes = []
    for x, n in zip(xs, ("2", "3", "4", "…")):
        b = f.box(x, 62, 138, 92, role="comb" if n != "…" else "io")
        if n == "…":
            f.text(x + 69, 108, "……", 16, "f-ink", weight=700)
        else:
            f.text(x + 69, 80, f"test_{n}", 14, "f-ink", weight=700, mono=True)
            f.text(x + 69, 104, f"gp = {n}", 12, "f-ink2", mono=True)
            f.text(x + 69, 122, "做一次运算", 12, "f-ink2")
            f.text(x + 69, 140, "和期望值比较", 12, "f-ink2")
        boxes.append(b)
    for p, q in zip(boxes, boxes[1:]):
        f.wire(p.r, "h", q.x, role="mem", width=2)
    good = f.box(720, 62, 106, 92, role="mem")
    f.text(773, 82, "通过", 14, "f-ink", weight=700)
    f.text(773, 108, "gp = 1", 12, "f-ink2", mono=True)
    f.text(773, 128, "a0 = 0", 12, "f-ink2", mono=True)
    f.wire(boxes[-1].r, "h", good.x, role="mem", width=2)
    f.text(185, 50, "相同", 11.5, "t-mem", weight=650)
    bad = f.box(232, 216, 360, 48, "没通过：gp = 2 × n + 1，a0 = gp", role="hot", size=13.5)
    for b in boxes:
        f.wire(b.b, "v", 190, "h", 412, "v", bad.y, role="hot", width=1.5, arrow=b is boxes[0])
    f.text(172, 180, "不同", 11.5, "t-hot", weight=650)
    f.text(420, 286, "两种结局最后都是 ebreak 停机，区别全在 gp 和 a0 里", 12.5, "f-ink2")
    return f


@fig("iss_cpp")
def cpp():
    f = Fig(840, 344)
    g = f.group(238, 34, 330, 222, "hart.cpp：处理器", role="comb")
    del g
    rows = [("① 有没有中断要响应", "ctl"), ("② 取指：2 或 4 个字节", "comb"), ("③ 执行：switch（操作码）", "data"), ("④ 生效：没有异常才写寄存器、改 pc", "seq")]
    prev = None
    for i, (s, role) in enumerate(rows):
        b = f.box(262, 58 + i * 48, 282, 36, s, role=role, size=13, weight=600, rx=6)
        if prev:
            f.wire(prev.b, "v", b.y, role="ink")
        prev = b
    main = f.box(20, 76, 160, 52, "main.cpp", "命令行、跟踪、统计", role="io", size=13.5, mono=True)
    f.wire(main.r, "h", 262, role="ink")
    lock = f.box(20, 196, 160, 52, "lockstep.cpp", "逐条核对", role="hot", size=13.5, mono=True)
    f.group(622, 34, 200, 222, "bus.cpp：地址空间", role="mem")
    for i, (s, role) in enumerate((("RAM", "mem"), ("定时器 CLINT", "io"), ("中断控制器 PLIC", "io"), ("串口", "io"), ("关机口", "io"))):
        f.box(642, 58 + i * 38, 160, 30, s, role=role, size=12.5, weight=600, rx=5)
    f.wire((544, 172), "h", 636, role="mem", both=True, width=2)
    f.text(592, 158, "读写", 11.5, "t-mem", weight=650)
    r = f.box(262, 288, 282, 40, "一条指令一份退休记录 Retire", role="gold", size=13)
    f.wire((403, 238), "v", r.y, role="gold", width=2)
    f.wire(r.l, "h", 100, "v", lock.y2, role="gold", width=2)
    rtl = f.box(622, 288, 200, 40, "你的处理器交来的记录", role="seq", size=12.5)
    f.text(585, 280, "两份比一比", 11.5, "t-hot", weight=650)
    f.wire(rtl.l, "h", r.x2, role="hot", both=True, width=2)
    return f


@fig("iss_tool")
def tool():
    f = Fig(840, 330)
    f.text(420, 18, "从 C 源文件到能运行的机器码", 14, "f-ink", weight=700)
    top = [("demo.c", "你写的 C", "mem"), ("demo.i", "宏都展开了", "io"), ("demo.s", "汇编", "io"), ("demo.o", "机器码，但有欠条", "io")]
    ops = ["预处理", "编译", "汇编"]
    prev = None
    for i, (n, what, role) in enumerate(top):
        b = f.box(20 + i * 226, 48, 122, 56, n, what, role=role, size=14, mono=True)
        if prev:
            f.wire(prev.r, "h", b.x, role="ctl", width=2)
            f.text((prev.x2 + b.x) / 2, 62, ops[i - 1], 12.5, "t-ctl", weight=650)
        prev = b
    obj = prev
    for i, (n, what) in enumerate((("start.s", "启动代码"), ("libgcc.a", "软件除法等"), ("link.ld", "存储器在哪里"))):
        f.box(246 + i * 142, 150, 126, 50, n, what, role="gold", size=13, mono=True)
        f.wire((309 + i * 142, 200), "v", 226, role="gold", arrow=False, width=1.5)
    f.wire((309, 226), "h", 720, role="gold", arrow=False, width=1.5)
    link = f.box(664, 206, 146, 44, "链接", "把欠条都填上", role="ctl", size=14)
    f.wire(obj.b, "v", link.y, role="ctl", width=2)
    elf = f.box(498, 268, 122, 50, "demo.elf", "完整的程序", role="mem", size=14, mono=True)
    f.wire(link.b, "v", elf.cy, "h", elf.x2, role="ctl", width=2)
    hx = f.box(260, 268, 122, 50, "demo.hex", "存储器的内容", role="mem", size=14, mono=True)
    f.wire(elf.l, "h", hx.x2, role="ctl", width=2)
    f.text(440, 280, "objcopy", 12, "t-ctl", weight=650, mono=True)
    sim = f.box(20, 268, 122, 50, "模拟器", "或者处理器", role="comb", size=14)
    f.wire(hx.l, "h", sim.x2, role="ink", width=2)
    f.text(201, 280, "装入", 12, "f-ink2", weight=600)
    return f


@fig("iss_reloc")
def reloc():
    f = Fig(840, 206)
    f.text(206, 20, "demo.o：还不知道 sum 会放在哪里", 13.5, "f-ink", weight=700)
    f.rect(20, 40, 372, 92, "f-io", 8, 'stroke-width="1.2"')
    for i, (a, s, hot) in enumerate((("6c", "auipc  ra, 0x0", True), ("70", "jalr   ra", True))):
        y = 64 + i * 26
        f.text(42, y, a, 12.5, "f-dim", mono=True, anchor="start")
        f.text(76, y, s, 13.5, "f-ink", mono=True, anchor="start", weight=700)
    f.note(306, 70, "欠条：把 sum 的地址\n填进这两条指令", role="hot", size=12)
    f.text(206, 118, "符号 sum 在 .text 里，偏移 0", 12, "f-ink2")
    f.text(634, 20, "demo.elf：地址都定下来了", 13.5, "f-ink", weight=700)
    f.rect(448, 40, 372, 92, "f-mem", 8, 'stroke-width="1.2"')
    f.text(470, 70, "90", 12.5, "f-dim", mono=True, anchor="start")
    f.text(504, 70, "jal    ra, 28 <sum>", 13.5, "f-ink", mono=True, anchor="start", weight=700)
    f.text(634, 104, "sum 放在 0x28，近得很，一条 jal 就够", 12, "f-ink2")
    f.wire((392, 86), "h", 448, role="ctl", width=2.4)
    f.text(420, 70, "链接", 12, "t-ctl", weight=650)
    f.text(420, 160, "每样东西最后放在哪里，要等链接器把所有文件排好才知道", 12.5, "f-ink2")
    f.text(420, 184, "所以先按最远的情形留出两条指令，附上一张欠条；链接器填上地址，够近就省掉一条", 12.5, "f-ink2")
    return f
