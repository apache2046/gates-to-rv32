"""“写一个小内核”那一章（kernel）的手绘图。
颜色：任务 A 用 comb，任务 B 用 ctl；换人时存的 14 个寄存器用 mem，进 trap 时存的用 seq，sp 用 hot（和寄存器表那张图一致）。"""
from figlib import Fig
from reg import fig

THIN = 'stroke-width="1.3"'
FREE = 'stroke-width="1.1" stroke-dasharray="4 4"'


@fig("kernel_stacks")
def kernel_stacks():
    f = Fig(840, 318)
    top, bottom = 58, 268

    def stack(x, name, role, saved, live):
        f.rect(x, top, 112, bottom - top, "f-paper", 4, FREE)
        f.text(x + 56, top - 14, f"{name} 的栈", 12.5, f"t-{role}", weight=700)
        f.rect(x, top, 112, 74, f"f-{role}", 4, THIN)
        f.text(x + 56, top + 27, "局部变量", 12, "f-ink")
        f.text(x + 56, top + 47, "返回地址", 12, "f-ink")
        y = top + 74
        if saved:
            f.rect(x, y, 112, 66, "f-mem", 4, THIN)
            f.text(x + 56, y + 23, "ra", 13, "f-ink", mono=True, weight=700)
            f.text(x + 56, y + 43, "s0 – s11", 13, "f-ink", mono=True, weight=700)
            y += 66
        f.text(x + 56, (y + bottom) / 2, "空着", 12, "f-dim")
        return y

    def panel(x0, who):
        a_runs = who == "A"
        ya = stack(x0 + 6, "A", "comb", not a_runs, a_runs)
        yb = stack(x0 + 272, "B", "ctl", a_runs, not a_runs)
        role = "comb" if a_runs else "ctl"
        c = f.box(x0 + 150, 84, 90, 96, "处理器", "", role=role, size=14)
        f.text(c.cx, c.cy + 24, f"{who} 在运行", 12, f"t-{role}", weight=700)
        f.text(c.cx, 20, "换人之前" if a_runs else "换人之后", 14, "f-ink", weight=700)
        # sp 指着在运行的那个栈；另一个的栈顶记在变量里
        if a_runs:
            f.wire((c.x + 20, c.y2), "v", 214, "h", x0 + 90, "v", ya + 3, role="hot", width=2)
            f.text(c.x + 28, 203, "sp", 13, "t-hot", mono=True, weight=700, anchor="start")
            v = f.box(x0 + 150, 230, 90, 30, "sp_b", role="mem", size=13, mono=True, rx=5)
            f.wire(v.r, "h", x0 + 256, "v", yb + 1, "h", x0 + 270, role="mem", width=1.8)
        else:
            f.wire((c.x2 - 20, c.y2), "v", 214, "h", x0 + 300, "v", yb + 3, role="hot", width=2)
            f.text(c.x2 - 28, 203, "sp", 13, "t-hot", mono=True, weight=700, anchor="end")
            v = f.box(x0 + 150, 230, 90, 30, "sp_a", role="mem", size=13, mono=True, rx=5)
            f.wire(v.l, "h", x0 + 134, "v", ya + 1, "h", x0 + 120, role="mem", width=1.8)

    panel(0, "A")
    panel(446, "B")
    f.wire((396, 132), "h", 442, role="ink", width=2.2)
    f.text(420, 298, "不在运行的任务，就是栈上的一叠数，外加一个记着栈顶在哪里的变量", 13, "f-ink2")
    return f


@fig("kernel_frames")
def kernel_frames():
    f = Fig(840, 366)
    # 左：A 的栈
    x, w = 104, 150
    f.text(x + w / 2, 18, "A 被换走以后，它的栈", 13.5, "f-ink", weight=700)
    rows = [("A 自己的，数到一半", 46, "comb", "", ""),
            ("ra  t0 – t6  a0 – a7", 62, "seq", "16 个字", "trap_entry 存的"),
            ("mepc  mstatus", 34, "seq", "2 个字", ""),
            ("trap_handler 的栈帧", 40, "io", "", "C 函数自己的"),
            ("ra  s0 – s11", 58, "mem", "13 个字", "switch_to 存的")]
    y = 38
    for name, h, role, size, who in rows:
        f.rect(x, y, w, h, f"f-{role}", 3, THIN)
        mono = name[0] in "rmt" and "栈帧" not in name
        f.text(x + w / 2, y + h / 2 - (8 if size and h > 50 else 0), name, 12.2 if mono else 12.5, "f-ink", mono=mono, weight=650)
        if size and h > 50:
            f.text(x + w / 2, y + h / 2 + 12, size, 11.5, "f-ink2")
        if who:
            f.text(x - 8, y + h / 2 + (17 if role == "seq" else 0), who, 11.5, "f-ink2", anchor="end")
        y += h
    f.wire((x + w + 58, y), "h", x + w + 6, role="hot", width=2)
    f.text(x + w + 62, y, "sp[1]", 13, "t-hot", mono=True, weight=700, anchor="start")
    f.text(x + w / 2, y + 26, "下面空着", 12, "f-dim")

    # 右：谁在走
    f.text(480, 18, "A 的路", 13.5, "t-comb", weight=700)
    f.text(718, 18, "B 的路", 13.5, "t-ctl", weight=700)
    f.line(598, 34, 598, 224, width=0.8, cls="f-dash")

    def step(cx, y, n, title, sub, role, soft=False):
        b = f.box(cx - 104, y, 208, 44, title, sub, role=role, size=12.8, dash=soft)
        f.badge(b.x, y + 4, str(n), role=role, r=10.5)
        return b
    a1 = step(480, 40, 1, "定时器中断", "mepc = A 正在做的那一条", "comb")
    a2 = step(480, 104, 2, "trap_entry", "存 16 个寄存器和两个 CSR", "comb")
    a3 = step(480, 168, 3, "trap_handler", "决定：轮到 B", "comb")
    a4 = step(480, 232, 4, "switch_to 的上半", "存 13 个，记下 sp", "comb")
    b5 = step(718, 232, 5, "switch_to 的下半", "取回 B 的 13 个，ret", "ctl")
    b6 = step(718, 168, 6, "trap_handler", "从 B 上一次停下的地方返回", "ctl")
    b7 = step(718, 104, 7, "取现场", "取回 B 的 16 个和两个 CSR", "ctl")
    b8 = step(718, 40, 8, "mret", "回到 B 被打断的那一条", "ctl")
    for p, q in ((a1, a2), (a2, a3), (a3, a4)):
        f.wire(p.b, "v", q.y, role="comb")
    for p, q in ((b5, b6), (b6, b7), (b7, b8)):
        f.wire(p.t, "v", q.y2, role="ctl")
    f.wire(a4.r, "h", b5.x, role="hot", width=2.4)
    f.text(599, 298, "mv sp, a1", 13, "t-hot", mono=True, weight=700)
    f.wire((599, 288), "v", 258, role="hot", width=1.4)
    f.text(599, 328, "右边的四步，是 B 上一次被打断时没有走完的后半程", 12.5, "f-ink2")
    f.text(599, 350, "A 的后半程要等到下一次轮到它", 12.5, "f-ink2")
    return f


@fig("kernel_lists")
def kernel_lists():
    f = Fig(840, 296)

    def row(y, name, tasks, note, mono=True):
        f.text(150, y + 21, name, 13, "f-ink", mono=mono, weight=700, anchor="end")
        x = 176
        f.wire((156, y + 21), "h", x, role="ink")
        for i, (t, sub, role) in enumerate(tasks):
            b = f.box(x, y, 104, 42, t, sub, role=role, size=13.5, rx=6)
            if i < len(tasks) - 1:
                f.wire(b.r, "h", b.x2 + 26, role="ink")
            x = b.x2 + 26
        f.text(x + 2, y + 21, note, 12.3, "f-ink2", anchor="start")
    f.text(420, 16, "每个任务恰好在一条队列里", 14, "f-ink", weight=700)
    row(46, "ready", [("H", "优先级 2", "gold"), ("A", "优先级 1", "comb"), ("B", "优先级 1", "ctl"), ("idle", "优先级 0", "io")], "急的在前，同级先来先到")
    row(118, "sleeping", [("beat", "第 12 个节拍醒", "io"), ("jitter", "第 15 个节拍醒", "io")], "早醒的在前")
    row(182, "keys.used", [("shell", "优先级 2", "io")], "等信号量的人，急的在前")
    row(246, "uart", [("C", "优先级 3", "io")], "等锁的人，急的在前")
    f.pill(228, 102, "队头 = 正在运行的", role="hot", size=12)
    return f


@fig("kernel_states")
def kernel_states():
    f = Fig(840, 262)
    r = f.box(330, 28, 180, 56, "正在运行", "ready 的队头，只有一个", role="gold", size=15)
    q = f.box(96, 178, 180, 56, "能运行", "在 ready 里排队", role="comb", size=15)
    w = f.box(564, 178, 180, 56, "在等", "在别的某一条队列里", role="io", size=15)
    f.wire((q.x + 60, q.y), "v", 48, "h", r.x, role="comb")
    f.text(q.x + 50, 112, "dispatch 挑中它", 12.5, "t-comb", weight=650, anchor="end")
    f.wire((r.x + 30, r.y2), "v", 190, "h", q.x2, role="ink")
    f.text(r.x + 22, 112, "节拍到了", 12.3, "f-ink", anchor="end")
    f.text(r.x + 22, 130, "来了更急的", 12.3, "f-ink", anchor="end")
    f.text(r.x + 22, 148, "task_yield", 12.3, "f-ink", anchor="end", mono=True)
    f.wire((r.x2, 48), "h", w.x + 110, "v", w.y, role="hot")
    f.text(w.x + 120, 94, "task_sleep", 12.3, "f-ink", anchor="start", mono=True)
    f.text(w.x + 120, 112, "sem_take", 12.3, "f-ink", anchor="start", mono=True)
    f.text(w.x + 120, 130, "mutex_lock", 12.3, "f-ink", anchor="start", mono=True)
    f.wire((w.x, 220), "h", q.x2, role="mem")
    f.text(420, 208, "wake：到点了，有人给了，锁放开了", 12.5, "t-mem", weight=650)
    f.wire((20, 206), "h", q.x, role="ink")
    f.text(8, 184, "task_create", 12, "f-ink2", anchor="start", mono=True)
    f.wire((r.x2, 70), "h", 560, role="ink")
    f.text(566, 71, "task_exit", 12, "f-ink2", anchor="start", mono=True)
    return f


@fig("kernel_race")
def kernel_race():
    f = Fig(840, 236)
    lanes = {"A": (46, "comb"), "B": (104, "ctl")}
    for n, (y, role) in lanes.items():
        f.text(74, y + 18, f"任务 {n}", 13.5, f"t-{role}", weight=700, anchor="end")
        f.line(92, y + 42, 822, y + 42, width=0.6, cls="f-dash")
    f.text(74, 180, "count", 13.5, "f-ink", mono=True, weight=700, anchor="end")
    seq = [("A", "lw a5", "读到 7"), ("B", "lw a5", "也读到 7"), ("B", "addi", "8"), ("B", "sw a5", "写 8"), ("A", "addi", "7 + 1 = 8"), ("A", "sw a5", "又写 8")]
    x, xs = 96, []
    for i, (who, ins, what) in enumerate(seq):
        if i in (1, 4):
            f.line(x + 9, 30, x + 9, 204, role="hot", dash=True, width=1.4)
            f.text(x + 9, 16, "换人", 12, "t-hot", weight=700)
            x += 20
        y, role = lanes[who]
        b = f.box(x, y, 106, 38, ins, what, role=role, size=12.5, mono=True, rx=5)
        xs.append(b)
        x += 113
    f.cells(xs[0].x, 164, [("7", "mem")], cw=xs[3].cx - xs[0].x - 1, h=32, size=15)
    f.cells(xs[3].cx, 164, [("8", "mem")], cw=xs[5].cx - xs[3].cx - 1, h=32, size=15)
    f.cells(xs[5].cx, 164, [("8", "hot")], cw=822 - xs[5].cx, h=32, size=15)
    f.text(458, 220, "两个任务各加了一次，结果只多了 1", 13, "t-hot", weight=650)
    return f


@fig("kernel_lostwake")
def kernel_lostwake():
    f = Fig(840, 340)

    def part(y0, title, role, items, end, ok):
        f.text(8, y0 + 8, title, 13.5, f"t-{role}", weight=700, anchor="start")
        for k, n in enumerate(("任务", "中断", "信号量")):
            yy = y0 + 28 + k * 38
            f.text(66, yy + 15, n, 12.5, "f-ink2", weight=650, anchor="end")
            f.line(78, yy + 34, 822, yy + 34, width=0.6, cls="f-dash")
        for x, w, lane, text, r in items:
            f.box(x, y0 + 28 + lane * 38, w, 30, text, role=r, size=12.3, rx=5, weight=600)
        f.text(822, y0 + 8, end, 12.8, "t-hot" if not ok else "t-mem", weight=700, anchor="end")
    part(4, "先看，后关中断", "hot",
         [(84, 150, 0, "看 count：是 0", "comb"), (244, 236, 1, "sem_give：没有人在等，count = 1", "gold"), (490, 210, 0, "关中断，排进队列，睡下", "comb"),
          (84, 156, 2, "0，没有人等", "io"), (244, 242, 2, "1，没有人等", "io"), (490, 332, 2, "1，却有一个人在等，而且再没有人来叫", "hot")], "永远不醒", False)
    part(180, "先关中断，再看", "mem",
         [(84, 262, 0, "关中断，看 count，排队，睡下", "comb"), (356, 200, 1, "sem_give：有人在等，叫醒", "gold"), (566, 130, 0, "接着往下走", "comb"),
          (84, 266, 2, "0，有一个人在等", "io"), (356, 466, 2, "0，没有人等：直接交到了手里", "mem")], "正常", True)
    f.wire((230, 254), "h", 352, role="gold", dash=True, width=1.6)
    f.text(222, 254, "中断想在这时进来，得等", 11.8, "t-gold", anchor="end", weight=650)
    return f


@fig("kernel_umode")
def kernel_umode():
    f = Fig(840, 318)

    def panel(x0, title, inside):
        f.text(x0 + 190, 18, title, 13.8, "f-ink", weight=700)
        for x, name, role in ((x0 + 6, "用户栈", "comb"), (x0 + 264, "内核栈", "seq")):
            f.text(x + 56, 48, name, 12.5, f"t-{role}", weight=700)
            f.rect(x, 62, 112, 206, "f-paper", 4, FREE)
        f.rect(x0 + 6, 62, 112, 90, "f-comb", 4, THIN)
        f.text(x0 + 62, 107, "应用程序的\n局部变量", 12.3, "f-ink")
        f.text(x0 + 62, 214, "空着", 12, "f-dim")
        if inside:
            f.rect(x0 + 264, 62, 112, 104, "f-seq", 4, THIN)
            f.text(x0 + 320, 96, "trap frame", 12.3, "f-ink", mono=True, weight=700)
            f.text(x0 + 320, 118, "用户的寄存器", 11.8, "f-ink2")
            f.text(x0 + 320, 136, "也包括用户的 sp", 11.8, "f-ink2")
        f.text(x0 + 320, 214, "空着", 12, "f-dim")
        sp = f.box(x0 + 146, 88, 90, 34, "sp", role="hot", size=14, mono=True, rx=6)
        ms = f.box(x0 + 146, 178, 90, 34, "mscratch", role="gold", size=13, mono=True, rx=6)
        if not inside:
            f.wire(sp.l, "h", x0 + 132, "v", 152, "h", x0 + 120, role="hot", width=2)
            f.wire(ms.r, "h", x0 + 250, "v", 62, "h", x0 + 262, role="gold", width=1.8)
        else:
            f.wire(sp.r, "h", x0 + 250, "v", 166, "h", x0 + 262, role="hot", width=2)
            f.text(ms.cx, ms.y2 + 14, "0", 13.5, "t-gold", mono=True, weight=700)
            f.text(ms.cx, ms.y2 + 32, "人在内核里", 11.8, "f-ink2")
    panel(0, "在 U 态运行", False)
    panel(452, "ecall 之后，内核里", True)
    f.wire((388, 140), "h", 446, role="ink", width=2.2)
    f.text(418, 116, "csrrw", 12, "f-ink", mono=True, weight=700)
    f.text(418, 164, "对换", 12, "f-ink2")
    f.text(420, 298, "应用程序可以把自己的 sp 改成任何值，内核一个字也不会往那上面存", 13, "f-ink2")
    return f


@fig("kernel_pmp")
def kernel_pmp():
    f = Fig(840, 334)
    rows = [("关机口、CLINT、PLIC、串口", 0, 46), ("空地址", 1, 30), ("内核的代码和数据", 2, 46), ("这个任务的代码", 3, 38), ("这个任务的栈", 4, 38), ("别的任务的栈", 5, 38)]
    cols = [("M 态", 300), ("U 态，没有 PMP", 468), ("U 态，加上 PMP", 636)]
    f.text(144, 22, "地址", 13, "f-ink2", weight=650)
    for name, x in cols:
        f.text(x + 76, 22, name, 13.2, "f-ink", weight=700)
    what = {0: ("读 写", "读 写", "不许"), 1: ("异常", "异常", "不许"), 2: ("读 写 执行", "读 写 执行", "不许"),
            3: ("读 写 执行", "读 写 执行", "读 执行"), 4: ("读 写 执行", "读 写 执行", "读 写"), 5: ("读 写 执行", "读 写 执行", "不许")}
    y = 40
    for name, k, h in rows:
        f.rect(20, y, 252, h - 4, "f-io", 4, THIN)
        f.text(146, y + h / 2 - 2, name, 12.6, "f-ink", weight=600)
        for (_, x), t in zip(cols, what[k]):
            own = k in (3, 4)
            role = "io" if x == 300 else "mem" if t == "不许" and not own or own and x == 636 or t == "异常" else "hot" if not own else "mem"
            f.rect(x, y, 152, h - 4, f"f-{role}", 4, THIN)
            f.text(x + 76, y + h / 2 - 2, t, 12.6, "f-ink", weight=600)
        y += h
    f.text(420, y + 16, "红的三格就是缺口：应用程序写错一个指针，照样能改掉内核", 13, "t-hot", weight=650)
    f.text(420, y + 38, "PMP 用几条规则写出最右边那一列，换任务的时候由内核换一套", 12.8, "f-ink2")
    return f
