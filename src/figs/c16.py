"""第 16 章的手绘图：从 RTL 到位流、触发器并进块 RAM、一条时序路径。"""
from figlib import Fig
from reg import fig


@fig("c16_flow")
def flow():
    f = Fig(800, 210)
    items = [("*.sv", "RTL", "comb", 20, 84), ("yosys", "综合", "ctl", 132, 92), ("top.json", "网表", "mem", 252, 92), ("nextpnr", "布局布线", "ctl", 372, 100),
             ("top.config", "每个单元的配置", "mem", 500, 108), ("ecppack", "打包", "ctl", 636, 76), ("top.bit", "位流", "seq", 728, 60)]
    boxes = []
    for name, sub, role, x, w in items:
        boxes.append(f.box(x, 60, w, 52, name, sub, role=role, size=12.5, mono=True))
    for a, b in zip(boxes, boxes[1:]):
        f.wire(a.r, "h", b.x, role="ink")
    f.text(298, 36, "LUT4、触发器、进位链、块 RAM\n以及它们之间怎么连", 10.5, "f-ink2")
    lpf = f.box(350, 150, 144, 44, "ulx3s.lpf", "端口接哪个引脚", role="gold", size=12.5, mono=True)
    f.wire(lpf.t, "v", boxes[3].y2, role="ink")
    rep = f.box(534, 150, 150, 44, "时序报告", "最高频率、最慢的路径", role="io", size=12.5)
    f.wire((boxes[3].x + 86, boxes[3].y2), "v", 132, "h", rep.cx, "v", rep.y, role="ink")
    f.text(76, 150, "和工艺无关的描述", 10.5, "f-ink2")
    f.text(76, 168, "→ 这块芯片上有的东西", 10.5, "f-ink2")
    return f


@fig("c16_merge")
def merge():
    f = Fig(800, 330)
    f.text(190, 18, "我们写的", 13, "f-ink", weight=700)
    f.text(600, 18, "Yosys 做出来的", 13, "f-ink", weight=700)
    f.line(400, 8, 400, 322, role="line", width=1)
    # ── 取指口 ──
    f.text(20, 50, "取指", 12, "f-ink2", anchor="start", weight=650)
    pc = f.reg(60, 64, 56, 46, "PC", size=13, mono=True)
    ram = f.box(156, 60, 96, 54, "RAM", "异步读", role="mem", size=13)
    ifid = f.reg(292, 64, 72, 46, "if_id", "insn", size=12.5, mono=True)
    f.wire(pc.r, "h", ram.x, role="ink")
    f.wire(ram.r, "h", ifid.x, role="ink")
    pc2 = f.reg(440, 64, 56, 46, "PC", size=13, mono=True)
    f.rect(532, 48, 236, 78, "f-mem", 9, 'stroke-width="1.5"')
    f.text(650, 60, "块 RAM", 11.5, "t-mem", weight=700)
    f.box(546, 72, 92, 44, "存储阵列", role="paper", size=12)
    out = f.reg(676, 72, 78, 44, "输出寄存器", "= if_id.insn", size=11)
    f.wire(pc2.r, "h", 546, role="ink")
    f.wire((638, 94), "h", out.x, role="ink")
    f.text(650, 140, "if_id.insn 这组触发器搬进了块 RAM 里面", 11, "t-mem", weight=650)
    # ── 访存口 ──
    f.text(20, 188, "访存", 12, "f-ink2", anchor="start", weight=650)
    alu = f.box(40, 204, 56, 46, "ALU", role="comb", size=13)
    exm = f.reg(124, 204, 76, 46, "ex_mem", "result", size=12, mono=True)
    ram2 = f.box(228, 200, 86, 54, "RAM", "异步读", role="mem", size=13)
    lsu = f.box(338, 204, 44, 46, "lsu", role="comb", size=12, mono=True)
    f.wire(alu.r, "h", exm.x, role="ink")
    f.wire(exm.r, "h", ram2.x, role="ink")
    f.wire(ram2.r, "h", lsu.x, role="ink")
    alu2 = f.box(420, 204, 56, 46, "ALU", role="comb", size=13)
    f.rect(532, 188, 190, 78, "f-mem", 9, 'stroke-width="1.5"')
    f.text(627, 200, "块 RAM", 11.5, "t-mem", weight=700)
    adr = f.reg(542, 212, 84, 44, "地址寄存器", size=11.5)
    f.box(644, 212, 68, 44, "存储阵列", role="paper", size=11.5)
    f.wire(alu2.r, "h", adr.x, role="ink")
    f.wire(adr.r, "h", 644, role="ink")
    lsu2 = f.box(744, 204, 44, 46, "lsu", role="comb", size=12, mono=True)
    f.wire((712, 234), "h", lsu2.x, role="ink")
    exm2 = f.reg(470, 278, 60, 36, "ex_mem", size=11, mono=True)
    f.dot(498, 227, "ink")
    f.wire((498, 227), "v", exm2.y, role="ink")
    f.text(650, 290, "地址在 EX 段就送进了块 RAM；\nex_mem 自己还留着，别处要用", 11, "t-mem", weight=650)
    return f


@fig("c16_path")
def path():
    f = Fig(800, 214)
    ff1 = f.reg(30, 60, 64, 50, "触发器", size=12)
    ff2 = f.reg(706, 60, 64, 50, "触发器", size=12)
    xs = [150, 300, 450, 600]
    prev = ff1.r
    for k, x in enumerate(xs):
        b = f.box(x, 66, 56, 38, "LUT", role="comb", size=12, mono=True)
        f.wire(prev, "h", b.x, role="ink")
        prev = b.r
    f.wire(prev, "h", ff2.x, role="ink")
    # 时间轴
    y = 150
    segs = [(30, 94, "seq", "时钟到输出"), (94, 150, "io", "连线"), (150, 206, "comb", "逻辑"), (206, 300, "io", "连线"), (300, 356, "comb", "逻辑"),
            (356, 450, "io", ""), (450, 506, "comb", ""), (506, 600, "io", ""), (600, 656, "comb", ""), (656, 700, "io", ""), (700, 716, "gold", "")]
    for a, b, role, name in segs:
        f.rect(a, y, b - a - 1.5, 18, f"f-{role}", 3, 'stroke-width="1.1"')
        if name:
            f.text((a + b) / 2, y + 32, name, 10.5, "f-ink2")
    f.text(708, y + 32, "建立时间", 10.5, "f-ink2")
    f.line(30, 126, 30, 196, role="hot", width=1.6, dash=True)
    f.line(780, 126, 780, 196, role="hot", width=1.6, dash=True)
    f.text(30, 206, "发出数据的时钟沿", 11, "t-hot", anchor="start", weight=650)
    f.text(780, 206, "下一个时钟沿", 11, "t-hot", anchor="end", weight=650)
    f.raw(f'<path d="M718,{y + 9} H778" class="f-wire s-mem" marker-end="url(#ah-mem)" marker-start="url(#ah-mem)" style="stroke-width:1.6"/>')
    f.text(748, y - 8, "余量", 11, "t-mem", weight=700)
    f.text(400, 30, "数据必须在下一个时钟沿之前到达，还要提前一个“建立时间”站稳", 12, "f-ink", weight=650)
    return f
