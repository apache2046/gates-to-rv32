"""《用 GDB 调试自己的处理器》的图。蓝灰 = 电脑上的程序，紫 = tck 这边，绿 = clk 这边，红 = 出错的地方。"""
from __future__ import annotations

from figlib import Fig
from genlib import fig


@fig("gdb_layers")
def gdb_layers():
    f = Fig(860, 372)
    f.group(14, 26, 832, 104, "你的电脑：三个程序", role="io", size=12.5)
    f.group(14, 196, 832, 160, "芯片", role="gold", size=12.5)
    g = f.box(36, 52, 190, 56, "GDB", "懂 C：变量、行号、断点", role="comb", size=15)
    o = f.box(330, 52, 210, 56, "OpenOCD", "懂调试规范：怎样停，怎样读", role="comb", size=15)
    j = f.box(646, 52, 180, 56, "JTAG 接头", "懂电线：扳高扳低", role="comb", size=15)
    f.wire(g.r, "h", o.x, role="data", both=True)
    f.text(278, 62, "一问一答", 11.5, "f-ink2")
    f.text(278, 96, "GDB 远程协议", 11.5, "t-data", weight=650)
    f.wire(o.r, "h", j.x, role="data", both=True)
    f.text(593, 62, "一个字符", 11.5, "f-ink2")
    f.text(593, 96, "动一次线", 11.5, "f-ink2")
    t = f.box(646, 222, 180, 56, "TAP + DTM", "懂位流：移进来，拼成一次读写", role="ctl", size=14)
    c = f.box(506, 222, 104, 56, "过桥", "tck → clk", role="hot", size=14)
    d = f.box(270, 222, 200, 56, "Debug Module", "一排寄存器：停、走、命令", role="seq", size=14)
    p = f.box(36, 222, 170, 56, "处理器", "停下，听命令", role="gold", size=14)
    f.wire(j.b, "v", t.y, role="ctl", both=True, bus=True)
    f.text(724, 163, "tck  tms  tdi  tdo", 12, "t-ctl", mono=True, weight=700, anchor="end")
    f.text(724, 181, "四根线，JTAG", 11.5, "f-ink2", anchor="end")
    f.wire(t.l, "h", c.x2, role="ctl", both=True)
    f.wire(c.l, "h", d.x2, role="seq", both=True)
    f.text(488, 208, "DMI", 11.5, "t-seq", weight=700, mono=True)
    f.wire(d.l, "h", p.x2, role="seq", both=True)
    f.text(238, 208, "调试口", 11.5, "t-seq", weight=700)
    m = f.box(270, 312, 340, 32, "总线 → RAM、外设", role="mem", size=13)
    f.wire((370, d.y2), "v", m.y, role="mem", both=True)
    f.text(380, 295, "不停机也能读写内存", 11.5, "f-ink2", anchor="start")
    f.wire((121, p.y2), "v", 328, "h", m.x, role="mem", both=True)
    f.text(28, 316, "处理器自己的", 11.5, "f-ink2", anchor="start")
    f.text(28, 333, "读写，过 cache", 11.5, "f-ink2", anchor="start")
    return f


@fig("gdb_overflow")
def gdb_overflow():
    f = Fig(800, 214)
    f.text(41, 22, "board[1] 在内存里的 12 个字节：name[0] 到 name[7]，后面紧跟着 score", 13, "f-ink", anchor="start", weight=700)
    names = [str(i) for i in range(8)]
    for i, n in enumerate(names):
        f.text(41 + i * 44 + 22, 48, n, 11.5, "f-dim", mono=True)
    f.text(393 + 88, 48, "score，4 个字节，低位在前", 11.5, "f-dim")
    f.text(30, 77, "前", 12.5, "f-ink2", anchor="end")
    f.cells(41, 62, ["?"] * 8, cw=44, role="io")
    f.cells(393, 62, [("d2", "seq"), ("04", "seq"), ("00", "seq"), ("00", "seq")], cw=44)
    f.text(584, 77, "0x000004d2 = 1234", 12.5, "t-seq", anchor="start", mono=True, weight=700)
    f.text(30, 137, "后", 12.5, "f-ink2", anchor="end")
    f.cells(41, 122, [(c, "comb") for c in "Margaret"], cw=44)
    f.cells(393, 122, [("00", "hot"), ("04", "seq"), ("00", "seq"), ("00", "seq")], cw=44)
    f.text(584, 137, "0x00000400 = 1024", 12.5, "t-hot", anchor="start", mono=True, weight=700)
    f.wire((415, 176), "v", 154, role="hot")
    f.text(41, 190, "8 个字母正好放满，字符串结尾的那个 0 没有地方放，写进了隔壁", 12.5, "f-ink", anchor="start")
    f.text(430, 172, "name[8]", 11.5, "t-hot", mono=True, anchor="start", weight=700)
    return f


@fig("gdb_scan")
def gdb_scan():
    f = Fig(820, 252)
    f.bits(20, 40, [(40, 34, "address", "ctl", "7 位"), (33, 2, "data", "data", "32 位"), (1, 0, "op", "hot", "2 位")], total=41, bit_w=18.2, h=40)
    f.text(768, 60, "→ tdo", 12, "f-ink2", anchor="start")
    f.text(20, 100, "送进去：op = 1 读，2 写，0 什么也不做", 12, "f-ink2", anchor="start")
    f.text(766, 100, "收回来：op = 0 做完了，3 太早了", 12, "f-ink2", anchor="end")
    y = 128
    for i, (a, b, ra) in enumerate((("读 dmstatus", "（不管它）", "io"), ("读 data0", "dmstatus 的值", "ctl"), ("什么也不做", "data0 的值", "data"))):
        x = 60 + i * 250
        f.text(x + 105, y, f"第 {i + 1} 趟扫描", 12.5, "f-ink", weight=700)
        f.box(x, y + 16, 210, 34, "送进去：" + a, role=("ctl", "data", "io")[i], size=12.5)
        f.box(x, y + 60, 210, 34, "收回来：" + b, role=ra, size=12.5)
        if i < 2:
            f.wire((x + 210, y + 33), "h", x + 230, "v", y + 77, "h", x + 250, role=("ctl", "data")[i])
    return f


@fig("gdb_bridge")
def gdb_bridge():
    f = Fig(840, 320)
    f.group(16, 26, 330, 276, "tck 域", role="ctl", size=12.5)
    f.group(494, 26, 330, 276, "clk 域", role="seq", size=12.5)
    h = f.reg(150, 52, 170, 54, "hold", "写不写、地址、数据", role="ctl", size=13.5, mono=True)
    rq = f.reg(210, 134, 110, 44, "req", role="ctl", mono=True)
    a2 = f.reg(150, 226, 46, 44, "", role="ctl")
    a1 = f.reg(226, 226, 46, 44, "", role="ctl")
    f.text(211, 288, "两级同步器", 11.5, "f-ink2")
    f.text(32, 79, "扫描收下的", 11.5, "f-ink2", anchor="start")
    f.text(32, 95, "一次访问", 11.5, "f-ink2", anchor="start")
    f.wire((100, 79), "h", h.x, role="ctl", bus=True)
    land = f.reg(620, 52, 180, 54, "dmi_addr、dmi_wdata", "落脚的寄存器", role="seq", size=12.5)
    s1 = f.reg(520, 134, 46, 44, "", role="seq")
    s2 = f.reg(596, 134, 46, 44, "", role="seq")
    f.text(581, 194, "两级同步器", 11.5, "f-ink2")
    ak = f.reg(640, 226, 160, 44, "ack、rdata", role="seq", size=13)
    f.wire(h.r, "h", land.x, role="data", bus=True)
    f.text(420, 64, "40 根线，直接拉过去", 11.8, "t-data", weight=650)
    f.text(420, 94, "对面来取时早就稳了", 11.5, "f-ink2")
    f.wire(rq.r, "h", s1.x, role="hot")
    f.wire(s1.r, "h", s2.x, role="seq")
    f.text(420, 143, "req 翻一次 = 来了一件事", 11.8, "t-hot", weight=650)
    f.wire(s2.r, "h", 710, "v", land.y2, role="seq")
    f.text(722, 143, "和 ack 不一样：", 11.5, "f-ink2", anchor="start")
    f.text(722, 160, "去取", 11.5, "f-ink2", anchor="start")
    f.wire(ak.l, "h", a1.x2, role="hot")
    f.wire(a1.l, "h", a2.x2, role="ctl")
    f.text(420, 235, "ack 翻一次 = 做完了", 11.8, "t-hot", weight=650)
    f.text(420, 262, "rdata 跟着它一起准备好", 11.5, "f-ink2")
    f.wire(a2.l, "h", 104, role="ctl")
    f.text(98, 240, "busy =", 11.8, "t-ctl", anchor="end", mono=True, weight=700)
    f.text(98, 257, "req ≠ ack", 11.8, "t-ctl", anchor="end", weight=700)
    return f


@fig("gdb_dm")
def gdb_dm():
    f = Fig(840, 344)
    f.group(196, 24, 420, 306, "Debug Module", role="seq", size=12.5)
    rows = [("10  dmcontrol", "停、走、复位", "ctl", 44), ("11  dmstatus", "现在停着还是在跑", "ctl", 82),
            ("17  command", "写它，就执行一条命令", "comb", 140), ("04 / 05  data0、data1", "参数和结果", "comb", 178), ("16  abstractcs", "忙不忙，有没有出错", "comb", 216),
            ("38 / 39 / 3c  sb…", "总线上的地址和数据", "mem", 274)]
    for n, s, role, y in rows:
        f.rect(214, y, 236, 32, f"f-{role}", 5, 'stroke-width="1.3"')
        f.text(224, y + 16, n, 11.8, "f-ink", anchor="start", mono=True, weight=650)
        f.wire((130, y + 16), "h", 214, role="io", both=y not in (140,), arrow=True)
        f.text(604, y + 16, s, 11.5, "f-ink2", anchor="end")
    f.box(20, 60, 110, 230, role="io")
    f.text(75, 146, "DMI", 15, "f-ink", weight=700, mono=True)
    f.text(75, 180, "一次读或写\n一个寄存器", 11.5, "f-ink2")
    c = f.box(690, 44, 130, 208, "处理器", role="gold", size=14)
    f.wire((616, 60), "h", c.x, role="ctl")
    f.text(653, 50, "停！走！", 11, "t-ctl", weight=650)
    f.wire((c.x, 98), "h", 616, role="ctl")
    f.text(653, 112, "停了没有", 11, "t-ctl", weight=650)
    f.wire((616, 194), "h", c.x, role="comb", both=True)
    f.text(653, 184, "一条命令", 11, "t-comb", weight=650)
    f.text(653, 210, "一个结果", 11, "t-comb", weight=650)
    b = f.box(690, 270, 130, 40, "总线", role="mem", size=14)
    f.wire((616, 290), "h", b.x, role="mem", both=True)
    return f


@fig("gdb_stale")
def gdb_stale():
    f = Fig(840, 330)
    cols = [("① GDB 写进断点", 150), ("② 放开之前，写回 D-cache", 420), ("③ 清掉 I-cache，重新取", 690)]
    for s, x in cols:
        f.text(x, 22, s, 13, "f-ink", weight=700)
    state = [(("9002", "hot"), ("86aa", "seq"), ("86aa", "seq")), (("9002", "hot"), ("9002", "hot"), ("86aa", "seq")), (("9002", "hot"), ("9002", "hot"), ("9002", "hot"))]
    for (_, x), (dc, ram, ic) in zip(cols, state):
        f.box(x - 112, 46, 100, 36, "处理器", role="gold", size=12.5)
        for bx, by, w, h, n, (v, role) in ((x - 112, 112, 100, 56, "D-cache", dc), (x + 12, 112, 100, 56, "I-cache", ic), (x - 112, 212, 224, 56, "RAM", ram)):
            f.box(bx, by, w, h, role=role)
            f.text(bx + w / 2, by + 18, n, 12.5, "f-ink", weight=650)
            f.text(bx + w / 2, by + 39, v, 14, f"t-{role}", mono=True, weight=700)
    f.wire((88, 82), "v", 112, role="hot", width=2.2)
    f.text(98, 97, "写", 11.5, "t-hot", anchor="start", weight=700)
    f.wire((358, 168), "v", 212, role="hot", width=2.2)
    f.text(368, 190, "写回", 11.5, "t-hot", anchor="start", weight=700)
    f.wire((752, 212), "v", 168, role="hot", width=2.2)
    f.text(742, 190, "重新取", 11.5, "t-hot", anchor="end", weight=700)
    for x in (286, 556):
        f.wire((x - 20, 137), "h", x + 14, role="io", width=2)
    f.text(420, 308, "少了第 ② 步或者第 ③ 步，处理器取到的都还是旧指令 86aa，断点就不起作用", 12.5, "f-ink")
    return f


@fig("gdb_frames")
def gdb_frames():
    f = Fig(840, 312)
    f.text(150, 20, "GDB 看到的", 13, "f-ink", weight=700)
    items = [("unexpected_trap", "comb"), ("trap_handler", "comb"), ("trap_entry", "hot")]
    for i, (n, role) in enumerate(items):
        f.box(40, 40 + i * 48, 220, 38, n, role=role, size=13, mono=True)
        f.text(30, 59 + i * 48, f"#{i}", 11.5, "f-dim", anchor="end", mono=True)
    f.text(150, 200, "到这里就断了", 12.5, "t-hot", weight=700)
    f.box(40, 220, 220, 34, "travel_time", role="io", size=13, mono=True, dash=True)
    f.box(40, 262, 220, 34, "main", role="io", size=13, mono=True, dash=True)
    f.text(420, 20, "栈里存着的", 13, "f-ink", weight=700)
    st = f.stack(340, 40, 160, [("main 的栈", 40, "io"), ("t6 … t3", 28, "seq"), ("a7 … a0", 28, "seq"), ("t2 t1 t0", 28, "seq"), ("ra", 28, "ctl"), ("C 函数的栈", 44, "comb")])
    f.text(332, 80, "出事时的 sp", 11.5, "f-ink2", anchor="end")
    f.text(332, 192, "sp − 64", 11.5, "f-ink2", anchor="end")
    f.text(690, 20, "before-trap 做的事", 13, "f-ink", weight=700)
    acts = [("sp ← 存着的地方 + 64", "io"), ("t0 – t6、a0 – a7 ← 栈", "seq"), ("ra ← 栈", "ctl"), ("pc ← mepc", "hot")]
    for i, (s, role) in enumerate(acts):
        b = f.box(580, 40 + i * 48, 220, 38, s, role=role, size=12.5)
    f.wire((500, 96), "h", 540, "v", 107, "h", 580, role="seq")
    f.wire((500, 178), "h", 552, "v", 155, "h", 580, role="ctl")
    f.text(690, 246, "寄存器回到出事那一刻，", 12.5, "f-ink")
    f.text(690, 266, "backtrace 就看得见 main 了", 12.5, "f-ink")
    return f


@fig("gdb_paths")
def gdb_paths():
    f = Fig(820, 262)
    c = f.box(60, 36, 150, 52, "处理器", "正在跑", role="gold", size=14)
    d = f.box(60, 142, 150, 60, "D-cache", "found 的新值", role="hot", size=13.5)
    dm = f.box(560, 36, 200, 52, "Debug Module", role="seq", size=14)
    r = f.box(330, 142, 180, 60, "RAM", "found 的旧值", role="mem", size=13.5)
    f.wire(c.b, "v", d.y, role="gold", both=True, width=2)
    f.text(144, 115, "每次加 1", 11.5, "f-ink2", anchor="start")
    f.wire(d.r, "h", r.x, role="io", dash=True)
    f.text(270, 160, "要等到被挤出去", 11.2, "f-ink2")
    f.text(270, 188, "才写回来", 11.2, "f-ink2")
    f.wire(dm.b, "v", 172, "h", r.x2, role="seq", both=True, width=2)
    f.text(672, 130, "系统总线：不用停机，", 11.8, "t-seq", anchor="start", weight=650)
    f.text(672, 148, "但只看得见 RAM", 11.8, "t-seq", anchor="start", weight=650)
    f.wire(dm.l, "h", c.x2, role="comb", dash=True)
    f.text(385, 50, "抽象命令：看得见 cache，但要先停下", 11.8, "t-comb", weight=650)
    f.text(410, 240, "同一个变量，两处的值不一样。从总线上看，它永远停在上一次写回的那一刻", 12.5, "f-ink")
    return f
