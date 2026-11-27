"""第二轮“基础部分加厚”新增的手绘图：乘法的竖式、时钟使能、流水切一刀、状态机 + 数据通路、串口回显。"""
from figlib import Fig
from reg import fig


@fig("c04_mul")
def mul():
    """13 × 11 = 143 written out the way it is done by hand: one shifted copy of a per 1 bit of b."""
    f = Fig(800, 338)
    cw, x0 = 44, 300                                    # 8 列，最右一列是第 0 位
    a, b = "1101", "1011"

    def row(y, bits, first_col, dim=False):
        vals = [(ch, "io" if dim or ch == "0" else "data") for ch in bits]
        return f.cells(x0 + first_col * cw, y, vals, cw=cw, h=30, size=15)

    f.text(x0 + 4 * cw - 18, 35, "a = 13", 13, "f-ink", anchor="end", mono=True, weight=700)
    row(20, a, 4)
    f.text(x0 + 4 * cw - 18, 71, "× b = 11", 13, "f-ink", anchor="end", mono=True, weight=700)
    row(56, b, 4)
    f.line(x0, 96, x0 + 8 * cw, 96, role="ink", width=1.6)
    ys = [108, 146, 184, 222]
    for i in range(4):
        bit = b[3 - i]
        row(ys[i], a if bit == "1" else "0000", 4 - i, dim=bit == "0")
        what = f"加上 a 左移 {i} 位" if bit == "1" and i else "加上 a" if bit == "1" else "这一行全是 0"
        f.text(x0 - 18, ys[i] + 9, f"b[{i}] = {bit}", 12.5, "t-seq" if bit == "1" else "f-dim", anchor="end", mono=True, weight=700)
        f.text(x0 - 18, ys[i] + 25, what, 11.5, "f-ink2", anchor="end")
    f.line(x0, 262, x0 + 8 * cw, 262, role="ink", width=1.6)
    f.text(x0 - 18, 291, "积 = 143", 13, "f-ink", anchor="end", mono=True, weight=700)
    row(276, "10001111", 0)
    f.note(728, 132, "每一行：a 的每一位\n和 b 的一位相与\n4 个与门", role="gold", size=12)
    f.note(728, 222, "行与行相加：\n3 个加法器", role="gold", size=12)
    f.text(x0 + 4 * cw, 326, "N 位乘 N 位：N 行、每行 N 个与门，再把 N 行加起来。门数随 N 的平方增长", 12.5, "f-ink2")
    return f


@fig("c05_enable")
def enable():
    """Doing something every N cycles: a tick used as an enable (one clock) vs a divided signal used as a clock (two clocks)."""
    f = Fig(800, 250)
    for k, (x, title, role) in enumerate(((24, "用使能：全设计只有一个时钟", "mem"), (414, "把分频出来的信号当时钟：多出一个时钟", "hot"))):
        f.group(x, 34, 362, 168, title, role=role)
        div = f.reg(x + 40, 84, 104, 58, "数拍子", "div", role="seq", size=13)
        cnt = f.reg(x + 226, 84, 96, 58, "count", role="seq", mono=True, size=13)
        f.pill(x + 40, 178, "clk", role="seq", mono=True, anchor="start")
        f.wire((x + 78, 178), "h", div.cx, "v", div.y2 + 2, role="seq", width=1.3)
        if k == 0:
            f.wire(div.r, "h", cnt.x, role="data")
            f.text((div.x2 + cnt.x) / 2, div.cy - 12, "tick", 11.5, "t-data", mono=True, weight=650)
            f.text((div.x2 + cnt.x) / 2, div.cy + 13, "当使能", 11, "t-data", weight=650)
            f.wire((div.cx, 178), "h", cnt.cx, "v", cnt.y2 + 2, role="seq", width=1.3)
            f.text(cnt.cx + 24, 166, "同一个 clk", 11, "t-seq", anchor="start")
        else:
            f.wire(div.r, "h", div.x2 + 30, "v", 178, "h", cnt.cx, "v", cnt.y2 + 2, role="hot", width=1.6)
            f.text((div.x2 + 30 + cnt.cx) / 2, 191, "slow_clk 当时钟", 11.5, "t-hot", weight=650)
    f.text(205, 226, "两只寄存器同一个时钟：时序分析、复位、仿真都和以前一样", 11.5, "f-ink2")
    f.text(595, 226, "count 换了时钟：别的寄存器读它，就是跨时钟域（第 20 章）", 11.5, "f-ink2")
    return f


@fig("c05_pipe")
def pipe():
    """One long piece of logic between two registers vs the same logic cut in two by an extra register."""
    f = Fig(800, 284)
    # 上：不切
    a = f.reg(60, 40, 64, 52, "", role="seq")
    lg = f.box(176, 44, 448, 44, "一整段组合逻辑", role="comb", size=13)
    b = f.reg(676, 40, 64, 52, "", role="seq")
    f.wire(a.r, "h", lg.x, role="data")
    f.wire(lg.r, "h", b.x, role="data")
    f.brace(a.cx, b.cx, 110, "一个周期要装下这一整段", up=False, role="hot")
    # 下：切一刀
    y = 186
    a2 = f.reg(60, y, 64, 52, "", role="seq")
    l1 = f.box(176, y + 4, 190, 44, "前一半", role="comb", size=13)
    m = f.reg(418, y, 64, 52, "", role="gold")
    l2 = f.box(534, y + 4, 90, 44, "后一半", role="comb", size=13)
    b2 = f.reg(676, y, 64, 52, "", role="seq")
    f.wire(a2.r, "h", l1.x, role="data")
    f.wire(l1.r, "h", m.x, role="data")
    f.wire(m.r, "h", l2.x, role="data")
    f.wire(l2.r, "h", b2.x, role="data")
    f.text(m.cx, y - 14, "多插的一级寄存器", 11.5, "t-gold", weight=650)
    f.brace(a2.cx, m.cx, y + 66, "周期只要装下较长的那一段", up=False, role="mem")
    f.brace(m.cx, b2.cx, y + 66, "这一段有富余", up=False, role="io")
    return f


@fig("c06_fsmd")
def fsmd():
    """The multi-cycle multiplier as a controller (state machine) driving a datapath (three registers and one adder)."""
    f = Fig(800, 318)
    ctl = f.box(286, 28, 228, 62, "控制器（状态机）", "IDLE → RUN 共 16 拍 → IDLE", role="ctl", size=13.5)
    f.wire((150, ctl.cy), "h", ctl.x, role="ink")
    f.text(214, ctl.cy - 12, "start", 11.5, "f-ink", mono=True, weight=650)
    f.wire(ctl.r, "h", 660, role="ink")
    f.text(590, ctl.cy - 12, "busy、done", 11.5, "f-ink", mono=True, weight=650)
    f.group(34, 150, 732, 138, "数据通路", role="comb")
    mp = f.reg(64, 188, 160, 60, "mplier", "乘数：每拍右移一位", role="seq", mono=True, size=13)
    mc = f.reg(284, 188, 160, 60, "mcand", "被乘数：每拍左移一位", role="seq", mono=True, size=13)
    add = f.box(498, 196, 44, 44, "+", role="comb", size=18)
    acc = f.reg(596, 188, 140, 60, "acc", "累加和，最后是积", role="seq", mono=True, size=13)
    f.wire(mc.r, "h", add.x, role="data", bus=True)
    f.wire(add.r, "h", acc.x, role="data", bus=True)
    f.wire((acc.cx, acc.y), "v", 168, "h", add.cx, "v", add.y, role="data", bus=True)
    # 控制器 → 数据通路：命令
    f.wire((ctl.cx + 50, ctl.y2), "v", 150, role="ctl")
    f.text(ctl.cx + 60, 114, "命令：装入、移位、这一拍加不加", 11.5, "t-ctl", anchor="start", weight=650)
    # 数据通路 → 控制器：状况
    f.wire((mp.cx, mp.y), "v", 120, "h", ctl.cx - 50, "v", ctl.y2, role="hot")
    f.text(mp.cx + 10, 135, "状况：mplier[0] 是不是 1；数满 16 拍没有", 11.5, "t-hot", anchor="start", weight=650)
    f.text(400, 304, "控制器不碰数据，只发命令；数据通路不做决定，只执行、并把状况报上去", 11.5, "f-ink2")
    return f


@fig("c08_echo")
def echo():
    """The serial echo project: receiver → FIFO → transmitter, and which of the two links can make its upstream wait."""
    f = Fig(800, 250)
    rx = f.box(110, 70, 130, 64, "uart_rx", "接收器 · 第 6 章", role="ctl", mono=True, size=13.5)
    ff = f.box(336, 70, 130, 64, "fifo", "缓冲 · 第 7 章", role="mem", mono=True, size=13.5)
    tx = f.box(562, 70, 130, 64, "uart_tx", "发送器 · 第 6 章", role="ctl", mono=True, size=13.5)
    f.wire((30, rx.cy), "h", rx.x, role="ink")
    f.text(58, rx.cy - 12, "rx", 12, "f-ink", mono=True, weight=700)
    f.wire(tx.r, "h", 770, role="ink")
    f.text(738, tx.cy - 12, "tx", 12, "f-ink", mono=True, weight=700)
    f.wire(rx.r, "h", ff.x, role="hot", bus=True)
    f.wire(ff.r, "h", tx.x, role="data", bus=True)
    f.text((rx.x2 + ff.x) / 2, 46, "只有 valid", 11.5, "t-hot", weight=650)
    f.text((rx.x2 + ff.x) / 2, 154, "不能让对方等", 11, "t-hot")
    f.text((ff.x2 + tx.x) / 2, 46, "valid / ready", 11.5, "t-data", weight=650)
    f.text((ff.x2 + tx.x) / 2, 154, "发送器忙，数据就等着", 11, "t-data")
    f.wire((ff.x + 20, ff.y2), "v", 200, "h", 770, role="hot", width=1.3)
    f.text(700, 188, "overflow", 11.5, "t-hot", mono=True, weight=650)
    f.text(330, 216, "FIFO 满的时候又来了一个字节：只能丢掉，但要报告", 11.5, "f-ink2")
    return f
