"""《性能分析》（perf）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("perf-hpm")
def hpm():
    """计数器从哪里来：核每个周期说一句话，一份给测试台，一份给程序自己读的计数器。"""
    f = Fig(860, 274)
    core = f.group(8, 18, 214, 244, "core_sys", role="io")
    del core
    f.box(28, 50, 174, 44, "五级流水线、cache", role="comb", size=13)
    say = f.box(28, 130, 174, 116, "", role="data")
    f.text(115, 148, "每个周期一份记录", 13.5, "t-data", weight=650)
    for i, s in enumerate(("退休了一条指令吗", "没有的话，是什么原因", "猜错了吗，miss 了吗")):
        f.text(115, 174 + i * 20, s, 12, "f-ink2")
    f.wire((115, 94), "v", say.y - 1, role="data")
    tb = f.box(300, 22, 250, 62, "测试台（C++）", "全部加起来。程序不知道有它", role="io", size=13.5)
    f.wire((202, 156), "h", 256, "v", tb.cy, "h", tb.x - 1, role="data")
    f.group(286, 112, 372, 150, "hpm.sv：四个一样的计数器", role="seq")
    ev = f.reg(302, 134, 132, 52, "mhpmevent3", "数哪一种事", size=12.5)
    hit = f.box(302, 210, 132, 36, "这个周期有它吗", role="comb", size=12.5)
    cnt = f.reg(502, 200, 138, 54, "mhpmcounter3", "64 位，有就加 1", size=12.5)
    f.wire(ev.b, "v", hit.y - 1, role="ctl")
    f.wire((202, 228), "h", hit.x - 1, role="data", bus=True)
    f.wire(hit.r, "h", cnt.x - 1, role="ctl")
    prog = f.box(748, 134, 104, 120, "程序", role="mem", size=14)
    f.wire((prog.x, 160), "h", ev.x2 + 1, role="ctl")
    f.wire((cnt.x2, 228), "h", prog.x - 1, role="data")
    f.text(702, 148, "csrw 选", 12, "t-ctl", weight=600)
    f.text(702, 216, "csrr 读", 12, "t-data", weight=600)
    f.text(588, 22 + 31, "make run、make top 用的是这一路", 12, "f-ink2", anchor="start")
    return f


@fig("perf-tree")
def tree():
    """每个周期归进哪一类：先看最后一段，再问 bubble 是谁放进来的。"""
    f = Fig(860, 318)
    for x, t in ((8, "每个周期，看 M 段"), (236, "它是什么情形"), (468, "是谁造成的"), (722, "归进哪一类")):
        f.text(x, 12, t, 12.5, "f-ink2", weight=650, anchor="start")
    top = f.box(8, 103, 146, 60, "M 段里有什么", role="ctl", size=14)
    st = [f.box(236, y, 178, 46, t, role=r, size=13) for y, t, r in ((32, "一条指令，做完了", "mem"), (110, "一条指令，还没做完", "comb"), (224, "空着，是一个 bubble", "io"))]
    for b in st:
        f.wire(top.r, "h", 192, "v", b.cy, "h", b.x - 1, role="ctl")
    why = [f.box(468, y, 204, 36, t, role="io", size=12.5) for y, t in ((84, "在等 cache 或设备"), (130, "在等除法"), (180, "猜错了，后面的都清掉了"), (226, "队列里没有指令可送"), (272, "前一条的结果还没出来"))]
    f.wire(st[1].r, "h", 442, "v", why[0].cy, "h", why[0].x - 1, role="comb")
    f.wire(st[1].r, "h", 442, "v", why[1].cy, "h", why[1].x - 1, role="comb")
    for w in why[2:]:
        f.wire(st[2].r, "h", 442, "v", w.cy, "h", w.x - 1, role="io")
    kinds = {k: f.box(722, y, 130, 36, k, role=r, size=13.5) for k, y, r in (("执行", 37, "mem"), ("存储器", 84, "data"), ("等数和部件", 130, "seq"), ("猜错", 180, "hot"), ("前端", 226, "gold"))}
    f.wire(st[0].r, "h", kinds["执行"].x - 1, role="mem")
    f.wire(why[0].r, "h", kinds["存储器"].x - 1, role="data")
    f.wire(why[1].r, "h", kinds["等数和部件"].x - 1, role="seq")
    f.wire(why[2].r, "h", kinds["猜错"].x - 1, role="hot")
    f.wire(why[3].r, "h", kinds["前端"].x - 1, role="gold")
    f.wire(why[4].r, "h", 702, "v", kinds["等数和部件"].y2 - 8, "h", kinds["等数和部件"].x - 1, role="seq")
    return f


@fig("perf-law")
def law():
    """铁律：时间拆成三个因子，每个因子由不同的人决定。"""
    f = Fig(860, 266)
    t = f.box(8, 52, 158, 66, "跑完要多久", "秒", role="gold", size=15)
    parts = [("指令数", "条", "data"), ("CPI", "周期 / 条", "ctl"), ("时钟周期", "秒 / 周期", "seq")]
    who = [("程序、编译器、指令集", "多了乘法指令，\n要执行的就少了"), ("微结构、存储器", "流水线、分支预测、\ncache、双发射"), ("电路、工艺", "切成几级让它变短，\n加宽又让它变长")]
    f.text(187, 85, "=", 22, "f-ink", weight=700)
    for k, ((name, unit, role), (by, how)) in enumerate(zip(parts, who)):
        x = 208 + k * 222
        b = f.box(x, 52, 190, 66, name, unit, role=role, size=15)
        if k:
            f.text(x - 16, 85, "×", 20, "f-ink", weight=700)
        f.text(b.cx, 144, by, 13, f"t-{role}", weight=700)
        for i, s in enumerate(how.split("\n")):
            f.text(b.cx, 172 + i * 20, s, 12.5, "f-ink2")
    f.text(87, 144, "由谁决定", 12.5, "f-dim")
    f.text(87, 172, "这门课里改过它的", 12.5, "f-dim")
    f.brace(434, 838, 36, "只看这一个乘积，叫“每秒几百万条指令”。指令集一换，它就不能比了", up=True, role="io", size=12)
    f.text(430, 238, "单独看哪一个因子都会被骗：改一个，常常带着另一个往坏处走", 13, "t-gold", weight=650)
    del t
    return f


@fig("perf-report")
def report():
    """一行合格的成绩由哪几段组成。"""
    f = Fig(860, 214)
    parts = [("CoreMark/MHz 1.0", 150, "io", "名字和版本", "按频率除过的，\n名字里要写明"),
             ("3.009", 72, "gold", "N", "种子 0,0,0x66、2000 字节\n每秒的圈数 ÷ 频率"),
             ("GCC 15.2.0 -O2 -march=rv32imac …", 282, "ctl", "C", "编译器的版本，\n和全部选项"),
             ("RAM，10 个周期，4 + 4 KiB cache，同频", 276, "mem", "P", "代码和数据放在哪里，\n存储器、cache 和核的频率比")]
    x = 6
    for k, (s, w, role, tag, what) in enumerate(parts):
        b = f.box(x, 58, w, 42, s, role=role, size=12.5, mono=k < 3)
        f.text(b.cx, 40, tag, 13, f"t-{role}", weight=700)
        for i, line in enumerate(what.split("\n")):
            f.text(b.cx if k != 1 else b.cx + 8, 122 + i * 19, line, 12, "f-ink2")
        if k:
            f.text(x - 9, 79, ":" if k == 1 else "/", 16, "f-ink", weight=700)
        x += w + 18
    f.text(430, 186, "P 在写 CoreMark/MHz 时不许省。少了它，谁也不知道这个分数是在多快的存储器上得到的", 13, "t-gold", weight=650)
    return f
