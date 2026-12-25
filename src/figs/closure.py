"""第 closure 章（布局布线与时序收敛）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("closure_loop")
def loop():
    f = Fig(860, 250)
    names = [("量", "几颗种子，取中位数", "data"), ("找", "最慢的路是哪几行代码", "comb"), ("改", "一次只改一处", "ctl"), ("验", "功能还对不对", "mem"), ("再量", "真的快了吗", "data")]
    bx = []
    for i, (t, s, r) in enumerate(names):
        bx.append(f.box(14 + i * 170, 60, 142, 66, t, s, role=r, size=17))
    for a, b in zip(bx, bx[1:]):
        f.wire(a.r, "h", b.x, role="data")
    f.wire(bx[-1].b, "v", 176, "h", bx[1].cx, "v", bx[1].y2, role="io")
    f.text(480, 190, "又冒出来一条最慢的路：回去接着找", 12.5, "f-ink2")
    f.wire(bx[3].t, "v", 30, "h", bx[2].cx, "v", bx[2].y, role="hot", dash=True)
    f.text(439, 18, "功能不对：撤掉", 12, "t-hot", weight=650)
    f.text(430, 232, "停下来的理由有两个：目标到了；或者再改要动结构，不值得", 12.5, "f-ink2")
    return f


@fig("closure_queue")
def queue():
    f = Fig(860, 330)
    f.text(210, 16, "第一版：出队就搬家", 14, "f-ink", weight=700)
    f.text(650, 16, "现在：内容不动，只动指针", 14, "f-ink", weight=700)
    # 左：四格，每格前面一个选择器
    for i in range(4):
        x = 28 + i * 98
        m = f.mux(x, 76, h=62, w=18, n=3, role="hot", labels=[""] * 3)
        r = f.reg(x + 34, 84, 48, 46, f"q[{i}]", size=12.5, mono=True)
        f.wire(m["o"], "h", r.x, role="data", arrow=False)
        f.wire((x + 9, 206), "v", m["s"][1] + 1, role="hot", width=2.0)
        if i < 3:
            f.wire((x + 98 + 58, 130), "v", 156, "h", x - 8, "v", m["i"][2][1], "h", x, role="data", width=1.1, radius=4)
    f.wire((28, 206), "h", 340, role="hot", width=2.4, arrow=False)
    f.text(210, 224, "pop：等 D-cache 比完 tag 才知道，来得最晚", 12.5, "t-hot", weight=650)
    f.text(210, 244, "它要管住四格 × 80 位，三百二十只触发器", 12.5, "f-ink2")
    # 右：小 RAM + 指针
    ram = f.box(560, 60, 180, 96, "小 RAM", "4 × 80，内容放进去就不动", role="mem", size=14)
    f.text(488, 84, "din", 12.5, "f-ink", mono=True, weight=700)
    f.wire((506, 84), "h", ram.x, role="data", bus=True)
    f.wire((ram.x2, 108), "h", 812, role="data", bus=True)
    f.text(800, 92, "q0", 12.5, "f-ink", mono=True, weight=700)
    w = f.reg(566, 178, 66, 36, "wptr", size=12, mono=True)
    r = f.reg(668, 178, 66, 36, "rptr", size=12, mono=True)
    f.wire(w.t, "v", ram.y2, role="ctl")
    f.wire(r.t, "v", ram.y2, role="ctl")
    f.wire((701, 250), "v", r.y2, role="hot", width=2.4)
    f.text(650, 264, "pop 只管指针和个数，五只触发器", 12.5, "t-hot", weight=650)
    f.note(430, 306, "晚到的信号，让它管得越少越好；管的东西越少，离终点就越近", role="gold", size=13)
    return f


@fig("closure_half")
def half():
    f = Fig(860, 250)
    x0, c = 118, 116
    for k, (y, t) in enumerate(((36, "全用上升沿"), (150, "RAM 用下降沿"))):
        f.text(8, y + 10, t, 13, "f-ink", weight=700, anchor="start")
        f.wave(x0, y, "pppppp", cell=c, h=20, role="ctl")
    y = 76
    f.box(x0, y, c - 6, 28, "地址寄存 → RAM", role="data", size=12)
    f.box(x0 + c, y, c - 6, 28, "RAM → 加法 → y", role="mem", size=12)
    f.brace(x0 + c, x0 + 2 * c - 6, y + 34, "每一段都有一整个周期", up=False, role="mem", size=12.5)
    y = 190
    f.box(x0, y, c / 2 - 4, 28, "地址", role="data", size=12)
    f.box(x0 + c / 2, y, c / 2 - 4, 28, "RAM→y", role="hot", size=11.5)
    f.text(x0 + c + 12, y + 14, "RAM 读出来只剩半个周期：里面的路多长，周期就得是它的两倍", 12.5, "t-hot", weight=650, anchor="start")
    f.text(x0 + 2 * c + 12, 90, "多等一个周期，时钟可以快一倍", 12.5, "t-mem", weight=650, anchor="start")
    return f
