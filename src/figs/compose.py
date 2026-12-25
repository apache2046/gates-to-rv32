"""第 compose 章（把设计写大）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("cp_system")
def system():
    f = Fig(880, 404)
    pc = f.box(14, 58, 92, 132, "电脑", "发命令", role="io", size=15)
    rx = f.box(176, 58, 92, 50, "uart_rx", role="seq", size=13, mono=True)
    ca = f.box(304, 58, 120, 50, "拼成命令", "两个字节一条", role="comb", size=13.5)
    qu = f.box(460, 58, 104, 50, "队列", "最多 8 条", role="mem", size=13.5)
    ex = f.box(600, 58, 116, 132, "执行", "一次一条", role="ctl", size=15)
    tx = f.box(176, 140, 92, 50, "uart_tx", role="seq", size=13, mono=True)
    f.wire((pc.x2, 83), "h", rx.x, role="data", width=2)
    f.text(141, 70, "rx", 12.5, "t-data", mono=True, weight=700)
    f.wire(rx.r, "h", ca.x, role="data", bus=True)
    f.wire(ca.r, "h", qu.x, role="data", bus=True)
    f.wire(qu.r, "h", ex.x, role="data", bus=True)
    f.wire((ex.x, 165), "h", tx.x2, role="mem", bus=True)
    f.text(434, 152, "回音：每条命令送回两个字节", 12.5, "t-mem", weight=650)
    f.wire((tx.x, 165), "h", pc.x2, role="mem", width=2)
    f.text(141, 152, "tx", 12.5, "t-mem", mono=True, weight=700)
    for i in range(4):
        y = 66 + i * 38
        f.wire((ex.x2, y + 2), "h", 776, role="gold", width=1.6)
        f.o.append(f'<circle cx="790" cy="{y + 2}" r="12" class="f-gold" stroke-width="1.5"/>')
        f.text(790, y + 2, str(i), 11.5, "f-ink", mono=True, weight=700)
    f.text(826, 124, "四盏灯", 13, "t-gold", weight=700)
    f.text(746, 38, "模式 · 亮度 · 快慢", 12, "t-gold", weight=650)
    # 命令的格式
    f.text(14, 302, "一条命令", 14, "f-ink", weight=700, anchor="start")
    bs = f.bits(110, 282, [(15, 14, "op", "ctl"), (13, 12, "field", "ctl"), (11, 8, "lamp", "gold"), (7, 0, "data", "data")], total=16, bit_w=45, h=40, size=14)
    f.brace(bs[0].x, bs[2].x2 - 2, 264, "先到的字节", role="io")
    f.brace(bs[3].x + 2, bs[3].x2, 264, "后到的字节", role="io")
    f.text(bs[0].cx, 360, "0 读\n1 写\n2 等", 12.5, "t-ctl", weight=600)
    f.text(bs[1].cx, 360, "0 模式\n1 亮度\n2 快慢", 12.5, "t-ctl", weight=600)
    f.text(bs[2].cx, 344, "几号灯", 12.5, "t-gold", weight=600)
    f.text(bs[3].cx, 344, "要写进去的值，或者要等几个节拍", 12.5, "t-data", weight=600)
    return f


@fig("cp_same")
def same():
    f = Fig(860, 232)
    a = f.box(24, 78, 156, 76, "同样的输入", "138 条命令，逐个周期相同", role="io", size=14.5)
    o = f.box(290, 34, 190, 62, "第一版", "写得乱，但是对的", role="hot", size=15)
    n = f.box(290, 136, 190, 62, "改过的版本", "写得整齐，对不对？", role="comb", size=15)
    f.wire((a.x2, 116), "h", 234, "v", o.cy, "h", o.x, role="io", width=2)
    f.wire((a.x2, 116), "h", 234, "v", n.cy, "h", n.x, role="io", width=2)
    f.dot(234, 116, "io")
    t1 = f.box(562, 40, 132, 50, "跳变记录", role="data", size=13.5)
    t2 = f.box(562, 142, 132, 50, "跳变记录", role="data", size=13.5)
    f.wire(o.r, "h", t1.x, role="data", width=2)
    f.wire(n.r, "h", t2.x, role="data", width=2)
    f.text(521, 53, "tx、lamp", 11.8, "t-data", weight=600)
    f.text(521, 155, "tx、lamp", 11.8, "t-data", weight=600)
    c = f.box(752, 88, 84, 56, "逐行比", role="mem", size=14)
    f.wire(t1.r, "h", c.cx, "v", c.y, role="mem", width=2)
    f.wire(t2.r, "h", c.cx, "v", c.y2, role="mem", width=2)
    f.text(430, 220, "一行不差，才叫没有改坏", 13.5, "f-ink", weight=650)
    return f


@fig("cp_layout")
def layout():
    f = Fig(880, 326)
    lines = [("typedef struct packed {", None), ("    op_t        op;", "ctl"), ("    field_t     field;", "ctl"), ("    logic [3:0] lamp;", "gold"), ("    logic [7:0] data;", "data"), ("} cmd_t;", None)]
    f.rect(16, 26, 268, 172, "f-paper", 10)
    for i, (s, role) in enumerate(lines):
        y = 46 + i * 26.5
        if role:
            f.rect(24, y - 12, 252, 24, f"f-{role}", 5, 'stroke="none"')
        f.text(34, y, s, 13.5, "f-ink", anchor="start", mono=True, weight=600 if role else 500, extra='xml:space="preserve"')
    f.wire((300, 70), "v", 156, role="io", width=1.6)
    f.text(312, 113, "先写的\n在高位", 12.5, "f-ink2", anchor="start")
    x0, bw = 392, 29.5
    bs = f.bits(x0, 66, [(15, 14, "op", "ctl", "01"), (13, 12, "field", "ctl", "01"), (11, 8, "lamp", "gold", "0011"), (7, 0, "data", "data", "10000000")], total=16, bit_w=bw, h=48, size=13)
    f.text(x0 + 8 * bw, 30, "cmd 就是一个 16 位的向量", 14, "f-ink", weight=700)
    for b, s, role in zip(bs, ("OP_WRITE", "FLD_LEVEL", "3", "8'h80"), ("ctl", "ctl", "gold", "data")):
        pass
    y1 = 186
    b1 = f.box(x0, y1, 8 * bw - 3, 38, "8'h53", role="io", size=14, mono=True)
    b2 = f.box(x0 + 8 * bw + 3, y1, 8 * bw - 3, 38, "8'h80", role="io", size=14, mono=True)
    f.text(b1.cx, y1 + 54, "first：先到的字节", 12.5, "f-ink2")
    f.text(b2.cx, y1 + 54, "byte_data：后到的字节", 12.5, "f-ink2")
    f.wire((b1.cx, y1), "v", 117, role="io", width=1.8)
    f.wire((b2.cx, y1), "v", 117, role="io", width=1.8)
    f.text(b1.cx + 118, 146, "cmd_t'({first, byte_data})", 13, "f-ink", mono=True, weight=650)
    f.text(b1.cx + 118, 166, "只是换个看法，不花一个门", 12, "f-ink2")
    f.text(440, 280, "cmd.op = OP_WRITE    cmd.field = FLD_LEVEL    cmd.lamp = 3    cmd.data = 8'h80", 13, "f-ink", mono=True, weight=600, extra='xml:space="preserve"')
    f.text(440, 306, "把 3 号灯的亮度写成 128", 13, "f-ink2")
    return f


@fig("cp_when")
def when():
    f = Fig(880, 300)
    cols = [("读文件", "预处理", "ctl", "宏", "`define  `ifdef", "只是替换文字", "从定义它的那一行起，\n直到最后一个文件", "一份代码只有一种结果"),
            ("展开", "elaboration", "comb", "参数", "parameter  localparam\ngenerate", "决定造出什么电路", "一个实例各算各的，\n要几种尺寸有几种", "电路定下来，不再变"),
            ("运行", "仿真，或者通上电", "data", "信号", "logic", "电路里真的有的线", "每个周期都可以变", "改它不会多出电路")]
    w, gap = 272, 20
    x0 = 12
    for i, (name, sub, role, what, code, a, b, c) in enumerate(cols):
        x = x0 + i * (w + gap)
        f.box(x, 14, w, 50, name, sub, role=role, size=15)
        if i < 2:
            f.wire((x + w + 1, 39), "h", x + w + gap - 1, width=2)
        f.rect(x, 78, w, 208, "f-paper", 10)
        f.text(x + w / 2, 102, what, 16, f"t-{role}", weight=700)
        f.text(x + w / 2, 134, code, 12.8, "f-ink", mono=True, weight=600, extra='xml:space="preserve"')
        f.text(x + w / 2, 176, a, 13, "f-ink", weight=650)
        f.text(x + w / 2, 214, b, 12.5, "f-ink2")
        f.text(x + w / 2, 262, c, 12.5, f"t-{role}", weight=650)
    return f


@fig("cp_gen")
def gen_():
    f = Fig(880, 262)

    def one(x, w, n, title, cols):
        f.group(x, 30, w, 212, title, role="comb")
        for k in range(n):
            cx = x + 22 + (k % cols) * 92
            cy = 66 + (k // cols) * 66
            f.box(cx, cy, 80, 46, "lamp", f"g_lamp[{k}]", role="mem", size=13, mono=True)
        return x
    one(14, 206, 2, "#(.N_LAMP(2))", 2)
    one(252, 300, 6, "#(.N_LAMP(6))", 3)
    f.text(117, 214, "2 份电路", 13, "f-ink", weight=650)
    f.text(402, 214, "6 份电路", 13, "f-ink", weight=650)
    code = ["for (genvar i = 0; i < N_LAMP; i++)", "begin : g_lamp", "    lamp u_lamp (", "        …,", "        .cfg(cfg[i]),", "        .out(lamp[i])", "    );", "end"]
    f.rect(584, 30, 282, 212, "f-paper", 10)
    for i, s in enumerate(code):
        f.text(594, 50 + i * 21, s, 12.6, "f-ink", anchor="start", mono=True, weight=600 if "genvar" in s else 500, extra='xml:space="preserve"')
    f.text(725, 224, "同一段代码，例化的时候才知道造几份", 12.2, "t-comb", weight=650)
    return f


@fig("cp_blocks")
def blocks():
    f = Fig(784, 412)
    f.group(8, 26, 768, 344, "panel.sv：只接线，没有自己的逻辑", role="io")
    rx = f.box(40, 62, 102, 54, "uart_rx", "收字节", role="seq", size=13, mono=True)
    cr = f.box(228, 62, 102, 54, "cmd_rx", "拼命令", role="comb", size=13, mono=True)
    fi = f.box(416, 62, 102, 54, "fifo", "排队", role="mem", size=13, mono=True)
    ex = f.box(620, 62, 132, 118, "cmd_exec", "执行、回音", role="ctl", size=14, mono=True)
    tx = f.box(40, 146, 102, 54, "uart_tx", "发回音", role="seq", size=13, mono=True)
    ti = f.box(40, 276, 102, 54, "tick_gen", "节拍", role="seq", size=13, mono=True)
    f.wire(rx.r, "h", cr.x, role="data", bus=True)
    f.text(185, 76, "rx_data", 11.5, "t-data", mono=True, weight=650)
    f.wire(cr.r, "h", fi.x, role="data", bus=True)
    f.text(373, 76, "in_cmd", 11.5, "t-data", mono=True, weight=650)
    f.wire(fi.r, "h", ex.x, role="data", bus=True)
    f.text(568, 76, "cmd", 11.5, "t-data", mono=True, weight=650)
    f.wire((ex.x, 173), "h", tx.x2, role="mem", bus=True)
    f.text(380, 160, "tx_data", 11.5, "t-mem", mono=True, weight=650)
    f.group(196, 236, 560, 116, role="gold")
    f.o.append('<rect x="266" y="226" width="114" height="20" class="b-paper"/>')
    f.text(323, 236, "g_lamp × N_LAMP", 12, "t-gold", weight=700, mono=True)
    ls = [f.box(214 + k * 134, 272, 112, 60, "lamp", f"自己存着 cfg[{k}]", role="gold", size=13, mono=True) for k in range(4)]
    # cmd、wr 送到每一盏灯；cfg 送回来
    f.dot(560, 89, "data")
    f.wire((560, 89), "v", 212, role="data", width=1.7, arrow=False)
    f.line(ls[0].cx - 14, 212, ls[3].cx - 14, 212, role="data", width=1.7)
    f.dot(560, 212, "data")
    for b in ls:
        f.wire((b.cx - 14, 212), "v", 271, role="data", width=1.7)
    f.text(402, 199, "cmd、wr 送到每一盏灯", 11.8, "t-data", weight=650)
    f.wire((ls[3].cx + 34, 271), "v", 183, role="ctl", width=1.9)
    f.text(ls[3].cx + 44, 212, "cfg_sel", 11.5, "t-ctl", mono=True, weight=650, anchor="start")
    f.wire((ti.x2, 303), "h", 195, role="seq", width=1.7)
    f.text(168, 292, "tick", 11.5, "t-seq", mono=True, weight=650)
    f.text(392, 392, "每个方框是一个文件；类型和常数都来自 panel_pkg.sv", 13, "f-ink2")
    return f


@fig("cp_iface")
def iface():
    f = Fig(880, 262)

    def pair(x, title, role):
        f.group(x, 28, 418, 214, title, role=role)
        a = f.box(x + 22, 72, 112, 122, "cmd_rx", role="comb", size=13.5, mono=True)
        b = f.box(x + 284, 72, 112, 122, "cmd_exec", role="ctl", size=13.5, mono=True)
        return a, b
    a, b = pair(12, "分开的三个端口", "io")
    for y, name, back in ((92, "cmd_valid", False), (132, "cmd_ready", True), (172, "cmd", False)):
        f.wire((b.x, y) if back else (a.x2, y), "h", a.x2 if back else b.x, role="hot" if back else "data", width=2)
        f.text(a.x2 + 75, y - 10, name, 12, "t-hot" if back else "t-data", mono=True, weight=650)
    f.text(221, 222, "每一头写三遍方向，顶层再连三根线", 12.5, "f-ink2")
    a, b = pair(450, "一个 interface 端口", "mem")
    f.o.append(f'<rect x="{a.x2 + 6}" y="104" width="138" height="58" rx="12" class="f-mem" stroke-width="1.5"/>')
    f.text(a.x2 + 75, 123, "stream_if", 13, "f-ink", mono=True, weight=700)
    f.text(a.x2 + 75, 144, "valid ready data", 11.2, "f-ink2", mono=True)
    f.text(a.x2 + 75, 86, "方向由 modport 定", 12, "f-ink2")
    f.text(a.cx, 176, ".src", 12.5, "t-mem", mono=True, weight=700)
    f.text(b.cx, 176, ".dst", 12.5, "t-mem", mono=True, weight=700)
    f.text(659, 222, "方向写一次；顶层例化一次，两头各接一下", 12.5, "f-ink2")
    return f


@fig("cp_order")
def order():
    f = Fig(880, 268)

    def strip(y, files, title, final, role):
        f.text(14, y + 24, title, 14, "f-ink", weight=700, anchor="start")
        x = 96
        for name, say, r in files:
            f.box(x, y, 176, 48, name, say, role=r, size=13, mono=True)
            x += 176 + 20
        for k in range(len(files) - 1):
            f.wire((96 + 176 + k * 196 + 1, y + 24), "h", 96 + (k + 1) * 196 - 1, width=1.8)
        f.text(x + 4, y + 14, "队列的深度", 12, "f-ink2", anchor="start")
        f.text(x + 4, y + 35, final, 17, f"t-{role}", weight=700, anchor="start")
    d, u, l = ("conf.sv", "定义 DEPTH = 16", "ctl"), ("queue.sv", "用 DEPTH", "mem"), ("logger.sv", "定义 DEPTH = 4", "hot")
    strip(56, [d, u, l], "次序一", "16", "mem")
    strip(166, [d, l, u], "次序二", "4", "hot")
    f.text(440, 22, "宏的值沿着文件的次序往下传，后来的盖掉前面的", 14, "f-ink", weight=650)
    f.wire((184, 120), "h", 860, role="ctl", width=2)
    f.text(284, 134, "DEPTH = 16", 12, "t-ctl", mono=True, weight=650)
    f.text(668, 134, "= 4", 12, "t-hot", mono=True, weight=650)
    f.wire((184, 230), "h", 860, role="ctl", width=2)
    f.text(284, 246, "DEPTH = 16", 12, "t-ctl", mono=True, weight=650)
    f.text(560, 246, "= 4", 12, "t-hot", mono=True, weight=650)
    return f


@fig("cp_warn")
def warn():
    f = Fig(880, 330)
    q = f.box(30, 118, 156, 62, "lint 报了一条", "先读懂它在说什么", role="io", size=14)
    q1 = f.box(246, 118, 176, 62, "电路会错吗？", "包括将来改了参数以后", role="ctl", size=14)
    a = f.box(524, 26, 336, 54, "改代码", "WIDTHTRUNC、LATCH、BLKSEQ 几乎都在这里", role="mem", size=14)
    b = f.box(524, 104, 336, 54, "写清楚本来的意思", "补上位宽，接上没用的脚，删掉没用的参数", role="comb", size=14)
    c = f.box(524, 182, 336, 54, "放行这一条，理由写在旁边", "规则、文件、信号都写明，越窄越好", role="gold", size=14)
    d = f.box(524, 260, 336, 54, "在命令行上关掉这种警告", "以后真的错了，它也不再说话", role="hot", size=14, dash=True)
    f.wire(q.r, "h", q1.x, width=2)
    f.wire((q1.x2, 149), "h", 462, "v", a.cy, "h", a.x, role="mem", width=2)
    f.wire((q1.x2, 149), "h", 462, "v", b.cy, "h", b.x, role="comb", width=2)
    f.wire((q1.x2, 149), "h", 462, "v", c.cy, "h", c.x, role="gold", width=2)
    f.dot(462, 149, "ctl")
    f.text(478, 41, "会", 12.5, "t-mem", weight=700)
    f.text(484, 119, "不会", 12.5, "t-comb", weight=700)
    f.text(484, 197, "写不清", 12.5, "t-gold", weight=700)
    f.text(334, 287, "不要走这条路", 13.5, "t-hot", weight=700)
    f.wire((400, 287), "h", d.x, role="hot", dash=True, width=1.8)
    return f
