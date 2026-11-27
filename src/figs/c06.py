"""第 6 章的手绘图：状态转移图、Moore 与 Mealy、UART 帧与发送器结构。"""
from figlib import Fig
from reg import fig

R = 36


def _state(f, x, y, name, out, acc=False):
    f.raw(f'<g class="fsm-state{" acc" if acc else ""}" data-state="{name}"><circle cx="{x}" cy="{y}" r="{R}"/></g>')
    f.text(x, y - 8, name, 14, "f-ink", weight=700, mono=True)
    f.text(x, y + 12, out, 11, "f-ink2", mono=True)


def _edge(f, src, bit, d, lx, ly):
    f.raw(f'<g class="fsm-edge" data-edge="{src}:{bit}"><path d="{d}" marker-end="url(#ah-ink)"/></g>')
    f.pill(lx, ly, bit, role="ctl" if bit == "1" else "io", size=12, mono=True, solid=True)


@fig("c06_fsm")
def fsm():
    f = Fig(800, 330)
    xs = {"IDLE": 130, "S1": 310, "S10": 490, "S101": 670}
    y = 170
    f.text(400, 22, "圆圈是状态，箭头是“来了一位之后往哪里走”，箭头上的数字是输入 din", 12.5, "f-ink2")
    # 直行
    _edge(f, "IDLE", "1", f"M{xs['IDLE'] + R},{y} H{xs['S1'] - R - 3}", 220, y - 14)
    _edge(f, "S1", "0", f"M{xs['S1'] + R},{y} H{xs['S10'] - R - 3}", 400, y - 14)
    _edge(f, "S10", "1", f"M{xs['S10'] + R},{y} H{xs['S101'] - R - 3}", 580, y - 14)
    # 自环
    for s, bit in (("IDLE", "0"), ("S1", "1")):
        x = xs[s]
        _edge(f, s, bit, f"M{x - 16},{y - 32} C{x - 46},{y - 96} {x + 46},{y - 96} {x + 17},{y - 34}", x, y - 92)
    # 回退
    _edge(f, "S10", "0", f"M{xs['S10'] - 20},{y + 30} Q{310},{y + 150} {xs['IDLE'] + 22},{y + 31}", 310, y + 100)
    _edge(f, "S101", "0", f"M{xs['S101'] - 24},{y + 27} Q{580},{y + 84} {xs['S10'] + 26},{y + 27}", 580, y + 66)
    _edge(f, "S101", "1", f"M{xs['S101'] - 14},{y - 33} Q{490},{y - 150} {xs['S1'] + 30},{y - 23}", 520, y - 108)
    _state(f, xs["IDLE"], y, "IDLE", "hit=0")
    _state(f, xs["S1"], y, "S1", "hit=0")
    _state(f, xs["S10"], y, "S10", "hit=0")
    _state(f, xs["S101"], y, "S101", "hit=1", acc=True)
    f.wire((40, y), "h", xs["IDLE"] - R - 3, role="seq")
    f.text(58, y - 12, "rst", 12, "t-seq", mono=True, weight=700)
    for name, note in (("IDLE", "还没头绪"), ("S1", "最近是 1"), ("S10", "最近是 1 0"), ("S101", "最近是 1 0 1")):
        f.text(xs[name], y + 56 if name != "S10" else y - 54, note, 11.5, "f-ink2")
    return f


@fig("c06_moore_mealy")
def moore_mealy():
    f = Fig(800, 250)
    for col, (title, mealy) in enumerate((("Moore 型：输出只看状态", False), ("Mealy 型：输出还看当前输入", True))):
        x = 20 + col * 400
        f.text(x + 180, 20, title, 14.5, "f-ink", weight=700)
        nxt = f.box(x + 58, 60, 96, 56, "下一状态", "逻辑", role="comb", size=13)
        reg = f.reg(x + 190, 60, 70, 56, "状态", role="seq", size=13)
        out = f.box(x + 296, 60, 76, 56, "输出", "逻辑", role="comb", size=13)
        f.wire(nxt.r, "h", reg.x, role="data")
        f.wire(reg.r, "h", out.x, role="data")
        f.wire(out.r, "h", x + 386, role="data")
        f.text(x + 334, 132, "输出", 11.5, "f-ink2")
        f.dot(x + 276, 88, "data")
        f.wire((x + 276, 88), "v", 150, "h", x + 40, "v", 100, "h", nxt.x, role="data")
        f.text(x + 6, 76, "输入", 12.5, "f-ink", weight=650, anchor="start")
        f.wire((x + 36, 76), "h", nxt.x, role="ctl")
        if mealy:
            f.dot(x + 46, 76, "hot")
            f.wire((x + 46, 76), "v", 44, "h", x + 334, "v", out.y, role="hot", width=2.2)
            f.text(x + 190, 36, "输入直接通到输出", 11.5, "t-hot", weight=650)
        note = ("输入要先进状态寄存器，下一拍才影响输出：晚一拍，但输出干净" if not mealy
                else "同一拍就有输出：早一拍、状态更少，但输入上的毛刺会原样漏到输出")
        f.text(x + 190, 186, note[:note.index("：") + 1], 12, "f-ink", weight=650)
        f.text(x + 190, 206, note[note.index("：") + 1:], 12, "f-ink2")
    f.line(400, 10, 400, 232, role="line", width=1.2, dash=True)
    return f


@fig("c06_uart_frame")
def uart_frame():
    f = Fig(800, 208)
    bits = [("空闲", 1), ("起始位", 0)] + [(f"b{i}", int(b)) for i, b in enumerate("01001010")] + [("停止位", 1), ("空闲", 1)]
    x0, w, hi, lo = 34, 61, 60, 104
    d, y = [f"M{x0},{hi}"], hi
    for i, (name, v) in enumerate(bits):
        x = x0 + i * w
        ny = hi if v else lo
        if ny != y:
            d.append(f"V{ny}")
        d.append(f"H{x + w}")
        y = ny
        role = "seq" if name in ("起始位", "停止位") else "io" if name == "空闲" else "data"
        if name != "空闲":
            f.rect(x + 1, 118, w - 2, 24, f"f-{role}", 5, 'stroke-width="1.2"')
            f.text(x + w / 2, 130, name, 11.5, "f-ink", weight=650, mono=name.startswith("b"))
            f.text(x + w / 2, 156, str(v), 13, "f-ink", mono=True, weight=700)
            f.line(x, 44, x, 142, role="line", width=1)
        else:
            f.text(x + w / 2, 130, name, 11.5, "f-dim")
    f.line(x0 + 11 * w, 44, x0 + 11 * w, 142, role="line", width=1)
    f.raw(f'<path d="{" ".join(d)}" class="f-wire s-data" style="stroke-width:2.4"/>')
    f.text(20, hi, "1", 12, "f-dim", mono=True)
    f.text(20, lo, "0", 12, "f-dim", mono=True)
    f.text(x0 + 6 * w, 22, "发送字节 0x52（字符 'R'，二进制 0101_0010）：数据位从最低位 b0 开始发", 13, "f-ink", weight=650)
    f.brace(x0 + w, x0 + 2 * w, 172, "每一位持续 CLKS_PER_BIT 个时钟周期", up=False, role="seq", size=11.5)
    f.text(x0 + 9 * w, 196, "下降沿标志一帧的开始；停止位让线回到 1，为下一帧做准备", 11.5, "f-ink2")
    return f


@fig("c06_uart_blocks")
def uart_blocks():
    f = Fig(800, 290)
    fsm_ = f.box(300, 30, 190, 66, "状态机", "IDLE → START → DATA → STOP", role="ctl", size=14.5)
    cnt = f.reg(96, 142, 150, 60, "clk_cnt", "一位之内数时钟", role="seq", size=13.5, mono=True)
    idx = f.reg(320, 142, 150, 60, "bit_idx", "发到第几个数据位", role="seq", size=13.5, mono=True)
    shr = f.reg(96, 218, 150, 56, "shreg", "8 位移位寄存器", role="seq", size=13.5, mono=True)
    txr = f.reg(600, 218, 96, 56, "tx", role="seq", size=14, mono=True)
    f.wire((171, 142), "v", 112, "h", 330, "v", 96, role="comb")
    f.text(236, 102, "bit_done", 11.5, "t-comb", mono=True, weight=700)
    f.wire((395, 142), "v", 96, role="comb", both=True)
    f.wire((246, 246), "h", 600, role="data")
    f.text(420, 236, "shreg[0]：下一个要发的位", 11.5, "t-data", weight=650)
    f.wire((460, 96), "v", 122, "h", 648, "v", 218, role="ctl", dash=True)
    f.text(640, 112, "起始位发 0，停止位发 1", 11.5, "t-ctl", weight=650)
    f.wire(txr.r, "h", 760, role="data", width=2.2)
    f.text(770, 246, "tx", 14, "f-ink", mono=True, weight=700, anchor="start")
    # 握手
    f.text(26, 46, "valid", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((72, 46), "h", 300, role="ctl")
    f.text(26, 78, "ready", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((300, 78), "h", 72, role="ctl")
    f.text(22, 246, "data", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((62, 246), "h", 96, role="data", bus=True)
    f.text(186, 34, "握手成功时装入 data", 11, "f-ink2")
    return f
