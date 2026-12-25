"""《把处理器测到放心》（cpuverif）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("cpuverif_retire")
def retire():
    """两颗处理器，节奏不同，交出的流水账相同。记录取自 mem.s 的第 4 – 7 条指令。"""
    f = Fig(860, 340)
    x0, cw = 116, 34
    f.text(x0, 16, "时钟周期 →", 11.5, "f-dim", anchor="start")

    def lane(y, name, ends, total):
        f.text(x0 - 14, y + 15, name, 13, weight=650, anchor="end")
        start = 0
        for n, end in enumerate(ends, 4):
            for c in range(start, end):
                last = c == end - 1
                f.rect(x0 + c * cw + 1.5, y, cw - 3, 30, "f-gold" if last else "f-comb", 5, 'stroke-width="1.2"' + ("" if last else ' opacity=".55"'))
                if last:
                    f.text(x0 + c * cw + cw / 2, y + 15, str(n), 13, "f-ink", weight=700, mono=True)
            start = end
        for c in range(start, total):
            f.rect(x0 + c * cw + 1.5, y, cw - 3, 30, "f-io", 5, 'stroke-width="1" opacity=".3"')

    lane(30, "单周期", [1, 2, 3, 4], 14)
    lane(76, "多周期", [3, 7, 11, 14], 14)
    f.rect(622, 36, 18, 18, "f-gold", 4, 'stroke-width="1.2"')
    f.text(650, 45, "退休：第几条指令在这个", 12, "f-ink2", anchor="start")
    f.text(650, 62, "周期做完，交出一条记录", 12, "f-ink2", anchor="start")
    f.rect(622, 80, 18, 18, "f-comb", 4, 'stroke-width="1.2" opacity=".55"')
    f.text(650, 89, "还在做，ret.valid = 0", 12, "f-ink2", anchor="start")
    f.wire((x0 + 7 * cw, 112), "v", 152, role="gold", width=2.2)
    f.text(x0 + 7 * cw + 14, 132, "节奏不同，交出来的是同一份", 12.5, "t-gold", weight=650, anchor="start")
    rows = [["第几条", "pc", "insn", "rd", "rd_data", "mem_addr", "mem_wmask", "mem_wdata"],
            ["4   addi t1, t1, 836", "0000000c", "34430313", "x6", ("11223344", "gold"), "—", "0000", "—"],
            ["5   sw t1, 0(t0)", "00000010", "0062a023", "x0", "—", ("00000050", "gold"), ("1111", "gold"), ("11223344", "gold")],
            ["6   lw a0, 0(t0)", "00000014", "0002a503", "x10", ("11223344", "gold"), "00000050", "0000", "—"],
            ["7   addi t2, zero, 171", "00000018", "0ab00393", "x7", ("000000ab", "gold"), "—", "0000", "—"]]
    f.grid(16, 164, rows, [178, 88, 88, 50, 92, 104, 104, 104], rh=30, size=11.5, mono=True)
    return f


@fig("cpuverif_ways")
def ways():
    """三种核对方式：比终点、比文本、同步推进。"""
    f = Fig(860, 402)
    for k in (1, 2):
        f.line(k * 287, 14, k * 287, 392, role="io", width=1, dash=True)

    def head(cx, no, title):
        f.badge(cx - 74, 22, no, "gold", 11)
        f.text(cx - 56, 22, title, 14, weight=650, anchor="start")
        a = f.box(cx - 122, 44, 104, 38, "处理器", role="comb", size=13)
        b = f.box(cx + 18, 44, 104, 38, "模拟器", role="io", size=13)
        return a, b

    # ① 只比终点
    a, b = head(143, "1", "只比终点")
    for t in (a, b):
        f.wire((t.cx, t.y2), "v", 190, role="data")
        f.text(t.cx + 8, 136, "一直跑到停机", 11.5, "f-ink2", anchor="start" if t is b else "start") if t is a else None
        f.reg(t.cx - 47, 190, 94, 46, "停机时的\n32 个寄存器", size=11.5)
    f.wire((a.cx, 236), "v", 274, "h", 125, role="data")
    f.wire((b.cx, 236), "v", 274, "h", 161, role="data")
    f.badge(143, 274, "=?", "gold", 17)
    f.text(143, 330, "只比一次。对不上的时候，\n不知道是哪一条指令错的", 12.5, "f-ink2")

    # ② 事后比文本
    a, b = head(430, "2", "跑完再比文本")
    rows = ["第 1 条", "第 2 条", "第 3 条", "第 4 条", "第 5 条"]
    for t in (a, b):
        f.wire((t.cx, t.y2), "v", 112, role="data")
    for i, r in enumerate(rows):
        y = 114 + i * 32
        bad = i == 3
        for t in (a, b):
            f.rect(t.x, y, 104, 28, "f-hot" if bad and t is a else "f-paper", 4, 'stroke-width="1.1"')
            f.text(t.cx, y + 14, r, 12, "f-ink", weight=600)
        f.text(430, y + 14, "≠" if bad else "=" if i < 3 else "", 15, "t-hot" if bad else "t-mem", weight=700)
    f.text(430, 294, "两份文件，一行一条指令", 12, "f-dim")
    f.text(430, 330, "报告第一条不一致的指令。\n不过处理器早就跑完了", 12.5, "f-ink2")

    # ③ 同步推进
    a, b = head(717, "3", "同步推进")
    f.line(a.cx, a.y2, a.cx, 270, role="data", width=2)
    f.line(b.cx, b.y2, b.cx, 262, role="data", width=2)
    for i in range(4):
        y = 112 + i * 42
        bad = i == 3
        f.wire((a.cx, y), "h", b.cx - 4, role="hot" if bad else "data")
        f.rect(717 - 40, y - 10, 80, 20, "b-paper", 4)
        f.text(717, y, f"第 {i + 1} 条" + ("  ≠" if bad else "  ="), 12, "t-hot" if bad else "f-ink", weight=650)
        if not bad:
            f.dot(b.cx, y, "data", 4)
    f.box(a.cx - 32, 254, 64, 28, "停", role="hot", size=13)
    f.text(b.cx, 276, "交一条，走一步", 12, "f-dim")
    f.text(717, 330, "当场停下，处理器还停在\n出错的那个周期", 12.5, "f-ink2")
    for cx, s in ((143, "make run-…"), (430, "make cosim-…"), (717, "make vsim-…")):
        f.pill(cx, 376, s, "comb", 12, mono=True)
    return f


@fig("cpuverif_program")
def program():
    """随机程序的骨架：随便写，但一定会停。"""
    f = Fig(860, 404)
    x, w = 150, 236

    def part(y, h, title, role, sub=None):
        b = f.rect(x, y, w, h, f"f-{role}", 6, 'stroke-width="1.3"')
        f.text(x + 12, y + (h / 2 if not sub else h / 2 - 9), title, 12.5, "f-ink", anchor="start", weight=650)
        if sub:
            f.text(x + 12, y + h / 2 + 10, sub, 11.5, "f-ink2", anchor="start", mono=True)
        return b

    part(16, 42, "开头：31 个寄存器都装上初值", "io")
    b0 = part(62, 32, "B0   几条随机指令", "comb")
    b1 = part(98, 32, "B1   一条分支，跳到 B4", "ctl")
    lp = part(134, 44, "B2   小循环", "comb", "s1 从 4 数到 0")
    part(182, 32, "B3   存数、取数", "mem")
    b4 = part(218, 32, "B4   jal，跳到 B6", "ctl")
    part(254, 24, "……", "comb")
    part(282, 30, "ebreak", "hot")
    dat = f.rect(x, 322, w, 66, "f-mem", 6, 'stroke-width="1.3"')
    f.text(x + 12, 338, "数据区，256 字节", 12.5, "f-ink", anchor="start", weight=650)
    # 往前跳
    f.wire((x + w, b1.cy), "h", x + w + 26, "v", b4.cy - 6, "h", x + w + 3, role="ctl")
    f.wire((x + w, b4.cy + 6), "h", x + w + 26, "v", 266, "h", x + w + 3, role="ctl")
    # 循环往回跳
    f.wire((x, lp.y2 - 10), "h", x - 26, "v", lp.y + 10, "h", x - 3, role="gold")
    f.text(x - 34, lp.cy, "次数固定", 12, "t-gold", weight=650, anchor="end")
    # s0
    f.wire((x - 34, dat.cy), "h", x - 3, role="seq")
    f.text(x - 40, dat.cy, "s0 指着正中间", 12, "t-seq", weight=650, anchor="end")
    f.line(x, dat.cy, x + w, dat.cy, role="seq", width=1.2, dash=True)
    # 右边：规矩
    rules = [("1", "一开始人人有值", "没写过的寄存器在 RTL 里是 x，\n两边没法比", 34),
             ("2", "只往前跳", "分支和 jal 的目标在后面几块里，\n跳来跳去总会走到 ebreak", 114),
             ("3", "往回跳要数着次数", "只出现在小循环里，s1 归它专用，\n别的指令不改", 194),
             ("4", "访存只碰数据区", "基址永远是 s0，偏移按宽度对齐，\n随机指令不改写 s0", 274)]
    for no, title, sub, y in rules:
        f.badge(468, y, no, "gold", 11)
        f.text(490, y, title, 13.5, weight=650, anchor="start")
        f.text(490, y + 32, sub, 12.5, "f-ink2", anchor="start")
    f.text(490, 358, "其余全部随机：哪条指令、哪几个寄存器、\n什么立即数、跳不跳、跳多远", 12.5, "f-ink", anchor="start", weight=600)
    return f


@fig("cpuverif_formal")
def formal():
    """处理器的形式验证环境。"""
    f = Fig(860, 372)
    f.group(14, 22, 150, 336, "求解器随便给", "gold")
    a1 = f.box(28, 48, 122, 46, "指令", "任意 32 位", role="gold", size=13)
    a2 = f.box(28, 108, 122, 46, "读到的数据", "任意 32 位", role="gold", size=13)
    a3 = f.box(28, 206, 122, 46, "盯哪个寄存器", "任选一个", role="gold", size=13)
    a4 = f.box(28, 286, 122, 46, "盯哪个字节", "任选一个", role="gold", size=13)
    core = f.box(216, 48, 128, 106, "处理器", "core_single", role="comb", size=15)
    f.wire(a1.r, "h", core.x, role="gold")
    f.wire(a2.r, "h", core.x, role="gold")
    f.wire((core.x2, 74), "h", 432, role="data")
    f.text(388, 62, "读到了什么", 12, "t-data", weight=650)
    f.wire((core.x2, 128), "h", 700, role="data")
    f.text(424, 141, "实际写出了什么", 12, "t-data", weight=650)
    spec = f.box(432, 48, 120, 52, "规范", "rv_spec", role="io", size=14)
    f.wire(spec.r, "h", 600, "v", 116, "h", 700, role="io")
    f.text(640, 62, "应该写出什么", 12, "f-ink2", weight=650)
    c1 = f.box(702, 100, 142, 44, "两边相等？", role="hot", size=13.5)
    # 寄存器、存储器：影子
    f.text(276, 176, "退休记录、总线", 12, "t-data", weight=650, anchor="start")
    f.wire((264, 154), "v", 229, "h", 316, role="data")
    s1 = f.reg(318, 204, 176, 50, "影子：最近写进去的值", size=12.5)
    f.wire(a3.r, "h", 236, "v", 240, "h", 316, role="gold")
    c2 = f.box(702, 207, 142, 44, "读到的就是它？", role="hot", size=13.5)
    f.wire(s1.r, "h", c2.x, role="seq")
    f.wire((264, 229), "v", 309, "h", 316, role="data")
    s2 = f.reg(318, 284, 176, 50, "影子：最近写进去的字节", size=12.5)
    f.wire(a4.r, "h", 236, "v", 320, "h", 316, role="gold")
    c3 = f.box(702, 287, 142, 44, "读到的就是它？", role="hot", size=13.5)
    f.wire(s2.r, "h", c3.x, role="seq")
    f.text(598, 218, "寄存器没有串、没有丢", 12, "f-ink2")
    f.text(598, 298, "存储器真的写到了", 12, "f-ink2")
    f.text(773, 84, "一条指令的效果", 12, "f-ink2")
    f.text(773, 160, "断言", 11.5, "t-hot", weight=650)
    return f


@fig("cpuverif_assume")
def assume():
    """前提写在哪一侧：排除掉的范围不同。"""
    f = Fig(860, 300)

    def panel(x, title, wrong):
        f.text(x + 200, 18, title, 14, weight=650)
        f.rect(x, 36, 400, 216, "f-paper", 12, 'stroke-width="1.4"')
        f.text(x + 14, 54, "所有可能的情形", 12, "f-dim", anchor="start")
        if wrong:
            f.rect(x + 20, 72, 360, 146, "f-io", 14, 'stroke-width="1.4" stroke-dasharray="6 5"')
            f.text(x + 200, 236, "处理器报告的下一个 PC 没有对齐：全部不看", 12, "f-ink2", weight=600)
        else:
            f.rect(x + 20, 84, 176, 122, "f-io", 14, 'stroke-width="1.4" stroke-dasharray="6 5"')
            f.text(x + 108, 224, "按规范算，目标没有对齐：不看", 12, "f-ink2", weight=600)
        f.text(x + 108, 134, "程序自己\n要跳到不对齐的地方", 12.5, "f-ink", weight=600)
        f.rect(x + 236, 104, 124, 82, "f-hot", 12, 'stroke-width="1.6"')
        f.text(x + 298, 134, "目标本来对齐", 12.5, "f-ink", weight=600)
        f.text(x + 298, 156, "处理器算错了", 12.5, "t-hot", weight=700)

    panel(12, "前提说的是程序", False)
    panel(448, "前提说的是处理器的报告", True)
    f.text(212, 276, "错误还在范围之内，求解器会找到它", 13, "t-mem", weight=650)
    f.text(648, 276, "错误跟着被排除，证明轻松通过", 13, "t-hot", weight=650)
    return f
