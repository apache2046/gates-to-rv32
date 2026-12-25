"""《乱序执行》（ooo）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("ooo-path")
def path():
    """整颗核：按次序进来，乱着算，按次序出去。"""
    f = Fig(862, 386)
    for x, w, name, sub in ((8, 262, "按次序进来", "IF、DI"), (284, 318, "谁准备好谁先走", "EX"), (616, 238, "按次序出去", "CM")):
        f.rect(x, 44, w, 334, "f-paper", 10, 'stroke-width="1" stroke-dasharray="4 4"')
        f.text(x + w / 2, 17, name, 14, "f-ink", weight=700)
        f.text(x + w / 2, 34, sub, 11.5, "f-ink2")
    # 取指、派遣
    im = f.box(20, 86, 74, 64, "取指\n队列", role="io", size=13)
    de = f.box(118, 86, 70, 64, "译码", role="comb", size=13)
    f.box(118, 196, 140, 48, "重命名表", "最新的值去哪里找", role="ctl", size=13)
    f.box(118, 290, 140, 48, "寄存器堆", "提交过的值", role="seq", size=13)
    f.wire(im.r, "h", 117, role="data")
    f.wire((153, 150), "v", 195, role="ctl", both=True)
    # 等操作数的地方
    y = {"rs": 66, "md": 158, "ls": 250}
    rs = f.box(314, y["rs"], 122, 62, "整数 station", "8 格", role="seq", size=13)
    md = f.box(314, y["md"], 122, 62, "乘除 station", "2 格", role="seq", size=13)
    ls = f.box(314, y["ls"], 122, 62, "访存队列", "8 格，按次序排", role="seq", size=13)
    al = f.box(468, y["rs"], 108, 62, "两个 ALU", role="comb", size=13)
    mu = f.box(468, y["md"], 108, 62, "乘除部件", role="comb", size=13)
    me = f.box(468, y["ls"], 108, 62, "存储器", "回信有早有晚", role="mem", size=13)
    f.wire(de.r, "h", 313, role="data", bus=True)
    f.wire((276, 118), "v", 180, "h", 313, role="data")
    f.wire((276, 180), "v", 272, "h", 313, role="data")
    for a, b in ((rs, al), (md, mu), (ls, me)):
        f.wire(a.r, "h", b.x - 1, role="data")
    # 结果总线
    bx = 594
    f.raw(f'<path d="M{bx},92 V352" class="b-none s-gold" stroke-width="5" stroke-linecap="round"/>')
    for b in (al, mu, me):
        f.wire(b.r, "h", bx - 3, role="gold")
    f.wire((bx, 352), "h", 296, "v", 300, "h", 313, role="gold", dash=True)
    f.wire((296, 300), "v", 208, "h", 313, role="gold", dash=True)
    f.wire((296, 208), "v", 84, "h", 313, role="gold", dash=True)
    f.text(440, 366, "结果总线：谁在等，谁就抄下来", 12, "t-gold", weight=650)
    # ROB
    for k, (t, r) in enumerate((("最老的一条", "seq"), ("算完了", "mem"), ("还没算完", "io"), ("算完了", "mem"), ("", "io"), ("空着", "io"))):
        f.rect(676, 74 + 34 * k, 118, 30, f"f-{r}", 5, 'stroke-width="1.4"' + (' stroke-dasharray="4 4"' if k == 5 else ""))
        if t:
            f.text(735, 89 + 34 * k, t, 12, "f-ink2")
    f.text(735, 60, "ROB，16 项", 13, "f-ink", weight=650)
    f.wire((bx + 3, 176), "h", 675, role="gold")
    f.wire((676, 89), "h", 646, "v", 332, "h", 259, role="data")
    f.text(735, 312, "提交：最老的算完了，\n才写寄存器堆、写存储器", 12, "f-ink2")
    return f


@fig("ooo-rename")
def rename():
    """同一个名字 t0，两个不相干的值：改用 ROB 的编号来叫它们。"""
    f = Fig(860, 214)
    f.text(150, 16, "程序里：都叫 t0", 13.5, "f-ink", weight=700)
    f.text(620, 16, "重命名以后：各有各的编号", 13.5, "f-ink", weight=700)
    left = [("#1", "lw t0, 0(s0)", "mem"), ("#2", "mul t1, t0, a2", "comb"), ("#4", "addi t0, a4, 1", "comb"), ("#5", "sub t3, t0, a3", "comb")]
    right = [("#1 = 取来的数", "mem"), ("#2 = #1 × a2", "comb"), ("#4 = a4 + 1", "comb"), ("#5 = #4 − a3", "comb")]
    for k, ((n, t, r), (u, _)) in enumerate(zip(left, right)):
        y = 34 + 44 * k
        f.text(14, y + 16, n, 12, "f-dim", anchor="start", mono=True)
        f.box(44, y, 212, 32, t, role=r, size=13, mono=True)
        f.box(500, y, 240, 32, u, role=r, size=13)
    # 左边：两条线都指着 t0，看上去像连在一起
    f.wire((256, 50), "h", 292, "v", 94, "h", 257, role="data")
    f.wire((256, 138), "h", 292, "v", 182, "h", 257, role="data")
    f.wire((256, 50), "h", 330, "v", 138, "h", 294, role="hot", dash=True)
    f.text(340, 94, "看上去也有关系：\n都写 t0", 12, "t-hot", anchor="start", weight=600)
    f.wire((740, 50), "h", 780, "v", 94, "h", 741, role="data")
    f.wire((740, 138), "h", 780, "v", 182, "h", 741, role="data")
    f.text(620, 116, "", 12)
    f.note(812, 116, "两不相干", role="mem", size=12)
    return f


@fig("ooo-rob")
def rob():
    """ROB 是一个环：从尾巴进，从头出。"""
    f = Fig(860, 190)
    cell = [("t0 = 7", "mem", "算完"), ("t1", "io", "在算"), ("t2", "io", "在等"), ("t0 = 41", "mem", "算完"), ("t3 = 31", "mem", "算完"), ("存数", "io", "在算"), ("", "", ""), ("", "", "")]
    x0, w = 60, 92
    for k, (t, r, s) in enumerate(cell):
        x = x0 + k * w
        f.rect(x, 62, w - 6, 40, f"f-{r}" if r else "f-paper", 6, 'stroke-width="1.4"' + ("" if r else ' stroke-dasharray="4 4"'))
        f.text(x + (w - 6) / 2, 50, f"#{k + 1}", 12, "f-dim", mono=True)
        f.text(x + (w - 6) / 2, 82, t or "空", 12.5, "f-ink" if r else "f-dim", mono=bool(t) and t.isascii(), weight=650)
        if s:
            f.text(x + (w - 6) / 2, 116, s, 12, "f-ink2")
    f.wire((x0 + 43, 152), "v", 128, role="seq")
    f.text(x0 + 43, 166, "头：最老的，下一个提交", 12.5, "t-seq", weight=650)
    f.wire((x0 + 6 * w + 43, 152), "v", 106, role="ctl")
    f.text(x0 + 6 * w + 43, 166, "尾：新派遣的放这里", 12.5, "t-ctl", weight=650)
    f.wire((x0 + 4 * w + 86, 26), "h", x0 + 3 * w, role="io", arrow=False)
    f.text(x0 + 4 * w - 3, 14, "这两条早就算完了，前面还有没做完的，就不能提交", 12.5, "f-ink2")
    f.wire((x0 + 3 * w, 26), "v", 40, role="io", arrow=False)
    f.wire((x0 + 4 * w + 86, 26), "v", 40, role="io", arrow=False)
    return f


@fig("ooo-lsq")
def lsq():
    """一条取数和它前面的存数：三种情形，三种做法。"""
    f = Fig(860, 214)
    case = [("地址不同", [("sw a1, 0(t0)", "0x40", "mem"), ("lw a2, 4(s0)", "0x44", "comb")], "越过去，\n直接读存储器", "mem"),
            ("同一个地方", [("sw a5, 8(s0)", "0x48", "mem"), ("lw a3, 8(s0)", "0x48", "comb")], "拿队列里的值，\n不用去存储器", "gold"),
            ("不知道写到哪里", [("sw a1, 0(t0)", "？", "hot"), ("lw a2, 4(s0)", "0x44", "comb")], "等：万一是\n同一个地方呢", "hot")]
    for k, (name, rows, what, role) in enumerate(case):
        x = 10 + k * 288
        f.rect(x, 30, 264, 176, "f-paper", 10, 'stroke-width="1" stroke-dasharray="4 4"')
        f.text(x + 132, 14, name, 13.5, "f-ink", weight=700)
        for i, (t, a, r) in enumerate(rows):
            y = 44 + 48 * i
            f.text(x + 14, y + 17, "老" if i == 0 else "新", 11.5, "f-dim", anchor="start")
            f.box(x + 36, y, 140, 34, t, role=r if i == 0 else "comb", size=12, mono=True)
            f.box(x + 184, y, 68, 34, a, role="io", size=12.5, mono=a.isascii())
        f.note(x + 132, 172, what, role=role, size=12.5, w=180)
    return f
