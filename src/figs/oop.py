"""oop 一章的手绘图：transaction 与信号、分层的环境、class 与对象、handle、virtual、蓝图、randomize 的步骤、fork 的时间线。"""
from figlib import Fig
from reg import fig


@fig("oop_levels")
def levels():
    f = Fig(840, 300)
    x0, c = 140, 60
    f.text(x0 - 14, 50, "transaction", 14, "f-ink", anchor="end", weight=700)
    f.text(x0 - 14, 69, "一笔一笔地想", 12, "f-ink2", anchor="end")
    for a, n, gap, data in ((0, 3, 2, "1e"), (3, 1, 0, "c1"), (4, 2, 1, "78"), (6, 1, 0, "7c"), (7, 2, 1, "af"), (9, 1, 0, "d1")):
        b = f.box(x0 + a * c + 2, 34, n * c - 4, 48, role="ctl", rx=8)
        f.text(b.cx, 49, f"空 {gap}", 12, "f-ink2")
        f.text(b.cx, 67, f"送 {data}", 13, "f-ink", weight=700)
    f.wire((x0 + 2.5 * c, 90), "v", 142, role="ctl", width=2.4)
    f.text(x0 + 2.5 * c + 12, 116, "driver：一笔变成几个周期的信号", 13, "t-ctl", anchor="start", weight=650)
    f.wire((x0 + 8.5 * c, 142), "v", 90, role="data", width=2.4)
    f.text(x0 + 8.5 * c - 12, 116, "monitor：反过来", 13, "t-data", anchor="end", weight=650)
    f.text(x0 - 14, 283, "一个周期一个周期地看", 12, "f-ink2", anchor="end")
    f.wave(x0, 156, "p" * 10, cell=c, h=22, role="seq", name="clk")
    f.wave(x0, 196, "0.1.01.01.", cell=c, h=22, role="data", name="in_valid")
    f.wave(x0, 236, "=.==.==.==", cell=c, h=24, role="data", name="in_data", labels=["00", "1e", "c1", "78", "7c", "af", "d1"])
    for k in range(11):
        f.line(x0 + k * c, 150, x0 + k * c, 266, role="io", width=0.7, dash=True)
    f.text(x0 + 5 * c, 283, "这一段 in_ready 一直是 1，每个字节都是一亮出来就被收下", 12, "f-ink2")
    return f


@fig("oop_layers")
def layers():
    f = Fig(840, 372)
    t = f.box(270, 8, 300, 38, "test：换一张蓝图、改几个旋钮", role="gold", size=13.5)
    f.group(10, 66, 820, 296, "env", role="io", size=13)
    f.wire(t.b, "v", 66, role="gold", width=2)
    y, h = 96, 58
    gi = f.box(26, y, 108, h, "generator", "想出一笔", role="ctl", size=13.5)
    mi = f.box(152, y + 14, 70, 30, "mailbox", role="io", size=12, rx=15)
    di = f.box(240, y, 100, h, "in_driver", "送进去", role="ctl", size=13.5)
    dut = f.box(376, y - 8, 88, h + 16, "DUT", "fifo.sv", role="comb", size=16)
    do = f.box(500, y, 100, h, "out_driver", "取出来", role="ctl", size=13.5)
    mo = f.box(618, y + 14, 70, 30, "mailbox", role="io", size=12, rx=15)
    go = f.box(706, y, 108, h, "generator", "想出一笔", role="ctl", size=13.5)
    for a, b in ((gi, mi), (mi, di)):
        f.wire(a.r, "h", b.x, role="ctl", width=2)
    for a, b in ((go, mo), (mo, do)):
        f.wire(a.l, "h", b.x2, role="ctl", width=2)
    f.wire(di.r, "h", dut.x, role="data", bus=True)
    f.wire(do.l, "h", dut.x2, role="data", bus=True)
    m = f.box(340, 206, 160, 52, "monitor", "只看，不动", role="data", size=14)
    f.wire(dut.b, "v", m.y, role="data", bus=True)
    f.text(432, 187, "全部信号", 12, "t-data", anchor="start")
    s = f.box(96, 298, 200, 50, "scoreboard", "进去的和出来的，逐个对", role="mem", size=14)
    c = f.box(544, 298, 200, 50, "coverage", "哪些情形出现过", role="gold", size=14)
    f.wire(m.l, "h", s.cx, "v", s.y, role="data", width=2)
    f.text(206, 218, "两个 mailbox：", 12, "t-data", anchor="start")
    f.text(206, 248, "写进什么，读出什么", 12, "t-data", anchor="start")
    f.wire(m.r, "h", c.cx, "v", c.y, role="data", width=2)
    f.text(634, 218, "每个周期说一次", 12, "t-data", anchor="end")
    return f


@fig("oop_object")
def object_():
    f = Fig(840, 236)
    b = f.box(28, 22, 262, 190, role="ctl", rx=10)
    f.text(b.cx, 42, "class txn", 15, "f-ink", weight=700, mono=True)
    f.line(b.x, 58, b.x2, 58, role="ctl", width=1.2)
    f.text(46, 78, "bit [7:0] data;", 13, "f-ink", anchor="start", mono=True)
    f.text(46, 100, "int       gap;", 13, "f-ink", anchor="start", mono=True)
    f.line(b.x, 118, b.x2, 118, role="ctl", width=1.2)
    f.text(46, 138, "function new(…)", 13, "f-ink", anchor="start", mono=True)
    f.text(46, 160, "function string str()", 13, "f-ink", anchor="start", mono=True)
    f.text(b.cx, 192, "图纸：编译的时候就有，只有一份", 12, "f-ink2")
    for k, (call, no, data, gap) in enumerate((("a = new(8'h5A, 3);", "#1", "5a", "3"), ("b = new(8'hC3);", "#2", "c3", "0"))):
        y = 26 + k * 100
        o = f.box(560, y, 250, 82, role="mem", rx=12)
        f.text(578, y + 17, no, 12.5, "f-ink2", anchor="start", mono=True)
        f.text(o.cx, y + 34, f"data = {data}", 15, "f-ink", weight=700, mono=True)
        f.text(o.cx, y + 58, f"gap  = {gap}", 15, "f-ink", weight=700, mono=True)
        f.wire((b.x2, o.cy), "h", o.x, role="mem", width=2.2)
        f.text(424, o.cy - 14, call, 13, "t-mem", mono=True, weight=650)
    f.text(685, 222, "对象：运行的时候造出来，要几个有几个", 12, "f-ink2")
    return f


def _var(f, x, y, name, w=56):
    f.text(x - 8, y + 13, name, 13.5, "f-ink", anchor="end", mono=True, weight=700)
    return f.box(x, y, w, 26, role="ctl", rx=6)


def _obj(f, x, y, no, data, w=120):
    b = f.box(x, y, w, 40, role="mem", rx=10)
    f.text(x + 10, y + 20, no, 11.5, "f-ink2", anchor="start", mono=True)
    f.text(x + w / 2 + 12, y + 20, f"data = {data}", 13, "f-ink", mono=True, weight=700)
    return b


@fig("oop_handles")
def handles():
    f = Fig(840, 236)
    for k, title in enumerate(("b = a;", "b = new a;", "只 new 一次，放四次")):
        f.group(8 + k * 278, 20, 268, 206, title, role="io", size=13)
    a, b = _var(f, 44, 62, "a"), _var(f, 44, 140, "b")
    o = _obj(f, 146, 94, "#1", "22")
    f.wire(a.r, "to", o.x, o.cy - 8, role="ctl", width=2)
    f.wire(b.r, "to", o.x, o.cy + 8, role="ctl", width=2)
    f.text(142, 204, "从哪边改，两边都看得到", 12.5, "f-ink2")
    a, b = _var(f, 322, 62, "a"), _var(f, 322, 140, "b")
    o1, o2 = _obj(f, 424, 55, "#1", "22"), _obj(f, 424, 133, "#2", "33")
    f.wire(a.r, "h", o1.x, role="ctl", width=2)
    f.wire(b.r, "h", o2.x, role="ctl", width=2)
    f.text(420, 204, "多出来一个，从此各管各的", 12.5, "f-ink2")
    o = _obj(f, 702, 94, "#1", "03")
    for i in range(4):
        v = _var(f, 614, 40 + i * 37, f"q[{i}]", 46)
        f.wire(v.r, "to", o.x, o.y + 8 + i * 8, role="hot", width=1.9)
    f.text(698, 204, "取出来全是最后一次写的 03", 12.5, "f-ink2")
    return f


@fig("oop_virtual")
def virtual():
    f = Fig(840, 238)
    v = f.box(40, 62, 150, 60, "t", "声明的类型：txn", role="ctl", size=16, mono=True)
    o = f.box(330, 52, 214, 80, role="mem", rx=12)
    f.text(o.cx, 74, "corner_txn 的对象", 14, "f-ink", weight=700)
    f.text(o.cx, 98, "data = ff，all_one = 1", 12, "f-ink", mono=False)
    f.text(o.cx, 118, "造它的时候写的是 corner_txn", 11.5, "f-ink2")
    f.wire(v.r, "h", o.x, role="ctl", width=2.4)
    f.text(260, 76, "t = c;", 13, "t-ctl", mono=True, weight=650)
    for k, (call, how, res, role) in enumerate((("t.plain()", "没写 virtual：看 t 声明成什么", "txn 的 plain", "ctl"), ("t.shape()", "写了 virtual：看对象是什么", "corner_txn 的 shape", "mem"))):
        y = 160 + k * 40
        f.text(48, y + 14, call, 14, "f-ink", anchor="start", mono=True, weight=700)
        f.wire((150, y + 14), "h", 196, role=role, width=2)
        f.text(206, y + 14, how, 13, "f-ink2", anchor="start")
        f.wire((424, y + 14), "h", 470, role=role, width=2)
        f.pill(480, y + 14, res, role=role, size=13, anchor="start")
    f.line(115, 122, 115, 158, role="ctl", width=1.4, dash=True)
    f.note(700, 92, "同一个 t、同一个对象，\n两个调用走的是两条路", role="gold", size=12.5)
    return f


@fig("oop_blueprint")
def blueprint():
    f = Fig(840, 216)
    g = f.group(206, 24, 400, 176, "generator：每一笔做三步", role="ctl", size=13)
    s = f.box(226, 80, 118, 64, "blueprint", "txn 的 handle", role="ctl", size=13, mono=True)
    f.box(392, 48, 188, 34, "① 蓝图.randomize()", role="io", size=13, weight=600)
    f.box(392, 96, 188, 34, "② 拷贝一份", role="io", size=13, weight=600)
    f.box(392, 144, 188, 34, "③ 放进 mailbox", role="io", size=13, weight=600)
    f.wire((s.x2, s.cy), "h", 390, role="ctl", width=1.8)
    f.wire((486, 82), "v", 94, role="ctl", width=1.8)
    f.wire((486, 130), "v", 142, role="ctl", width=1.8)
    f.wire((580, 161), "h", 676, role="ctl", width=2.2)
    m = f.box(678, 136, 140, 50, "mailbox", "等 driver 来取", role="io", size=13.5, rx=20)
    for k, (name, sub) in enumerate((("txn", "原来的"), ("corner_txn", "专挑 00 和 FF"), ("talk_txn", "说出自己是什么"))):
        y = 34 + k * 56
        b = f.box(16, y, 134, 44, name, sub, role="mem", size=13, mono=True)
        f.wire(b.r, "to", s.x - 2, s.cy + (k - 1) * 12, role="mem", width=2 if k == 0 else 1.6, dash=k > 0)
    f.text(748, 60, "这三步一个字都不用改，\n换的只是左边插的那张卡", 12.5, "f-ink2")
    return f


@fig("oop_solve")
def solve():
    f = Fig(840, 212)
    a = f.box(14, 62, 124, 52, "pre_randomize", "你可以改旋钮", role="io", size=12.5, mono=True)
    b = f.box(168, 62, 138, 52, "收集约束", "连同旋钮现在的值", role="ctl", size=14)
    c = f.box(336, 56, 144, 64, "求解器 z3", "另一个进程", role="gold", size=15)
    d = f.box(510, 62, 134, 52, "填回 rand 变量", "别的成员不动", role="mem", size=13.5)
    e = f.box(674, 62, 150, 52, "post_randomize", "你可以接着加工", role="io", size=12.5, mono=True)
    for p, q in ((a, b), (b, c), (c, d), (d, e)):
        f.wire(p.r, "h", q.x, role="ctl", width=2)
    f.wire(e.b, "v", 164, "h", 640, role="mem", width=2)
    f.pill(632, 164, "返回 1", role="mem", size=13, anchor="end")
    f.wire(c.b, "v", 176, "h", 350, role="hot", width=2)
    f.pill(342, 176, "没有解：返回 0，变量保持原样", role="hot", size=13, anchor="end")
    f.text(420, 26, "p.randomize() 里面发生的事，从左到右", 13, "f-ink", weight=650)
    f.text(495, 76, "有解", 11.5, "t-mem", weight=650)
    return f


@fig("oop_fork")
def fork():
    f = Fig(840, 304)
    x0, k = 118, 5.7                                           # 1 ns = 5.7 px，一直画到 120 ns

    def X(t):
        return x0 + t * k
    rows = [("甲", 0, 30, "ctl"), ("乙", 0, 10, "ctl"), ("正事", 30, 80, "hot"), ("看门狗", 30, 80, "ctl"), ("丙", 80, 100, "ctl"), ("丁", 80, 120, "ctl")]
    for i, (name, a, b, role) in enumerate(rows):
        y = 44 + i * 34
        f.text(x0 - 14, y + 11, name, 13, "f-ink", anchor="end", weight=650)
        f.raw(f'<rect x="{X(a):g}" y="{y}" width="{(b - a) * k:g}" height="22" rx="5" class="f-{role}" stroke-width="1.3"/>')
        f.text((X(a) + X(b)) / 2, y + 11, "要 500 ns，被停掉" if name == "正事" else f"{b - a} ns", 11.5, "f-ink", weight=600)
    for t in range(0, 121, 10):
        f.line(X(t), 252, X(t), 257, role="io", width=1.2)
        if t % 20 == 0 or t in (10, 30):
            f.text(X(t), 268, str(t), 11.5, "f-ink2", mono=True)
    f.line(X(0), 252, X(120), 252, role="io", width=1.4)
    f.text(X(120) + 12, 252, "ns", 11.5, "f-ink2", anchor="start")
    for t, s, top, side in ((30, "join：都做完了", 24, "end"), (80, "join_any：第一个做完了", 24, "end"), (80, "join_none：马上", 24, "start"), (120, "wait fork：都回来了", 24, "end")):
        f.line(X(t), 36, X(t), 252, role="gold", width=2.2)
        f.text(X(t) + (-6 if side == "end" else 6), top if s[:9] != "wait fork" else 10, s, 12.5, "t-gold", anchor=side, weight=650)
    f.text(420, 292, "黄线是发起的那一方接着往下走的时刻。同一时刻放出去的几支同时开始", 12.5, "f-ink2")
    return f
