"""第一章（toolbox）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("toolbox_path")
def path():
    f = Fig(840, 214)
    steps = [("写", "mux2.sv", "9 行代码", "io"), ("仿真", "PASS", "给输入，看输出", "data"), ("检查", "没有警告", "只读代码，不运行", "ctl"),
             ("综合", "1 个选择器", "代码变成电路", "comb"), ("交作业", "已通过", "自动检查一道练习", "mem")]
    w, gap = 140, 28
    x0 = (840 - 5 * w - 4 * gap) / 2
    for i, (name, res, sub, role) in enumerate(steps):
        x = x0 + i * (w + gap)
        f.box(x, 52, w, 104, "", role=role, rx=12)
        f.badge(x + 20, 52, str(i + 1), role=role, r=12)
        f.text(x + w / 2, 84, name, 17, "f-ink", weight=700)
        f.text(x + w / 2, 112, sub, 12, "f-ink2")
        f.text(x + w / 2, 134, res, 13, f"t-{role}", weight=700, mono=res.isascii())
        if i < 4:
            f.wire((x + w + 3, 104), "h", x + w + gap - 3, width=2)
    f.text(420, 22, "同一个小电路，这一章走完的五步", 14, "f-ink", weight=700)
    f.text(420, 190, "以后每一章的每一个设计，走的都是同样的几步，只是电路越来越大", 12.5, "f-ink2")
    return f


@fig("toolbox_sw_hw")
def sw_hw():
    f = Fig(840, 304)
    f.text(210, 22, "程序：一次只做一步", 15, "f-ink", weight=700)
    f.rect(40, 44, 340, 200, "f-paper", 12)
    for i, s in enumerate(["t = a & ~sel;", "u = b & sel;", "y = t | u;"]):
        f.box(140, 64 + i * 56, 210, 42, s, role="gold" if i == 1 else "io", mono=True, size=13.5, weight=600)
    f.wire((66, 141), "h", 134, role="gold", width=2.2)
    f.text(92, 124, "执行到", 11.5, "t-gold", weight=650)
    f.text(92, 159, "这一行", 11.5, "t-gold", weight=650)
    f.text(210, 266, "同一时刻只有一条语句在起作用", 13, "f-ink2")
    f.text(210, 287, "调换两条语句的次序，结果可能就变了", 13, "f-ink2")
    f.text(630, 22, "电路：所有元件同时在工作", 15, "f-ink", weight=700)
    f.rect(460, 44, 340, 200, "f-paper", 12)
    a1, a2 = f.gate("and", 624, 70), f.gate("and", 624, 172)
    orr, inv = f.gate("or", 712, 121), f.gate("not", 540, 96, s=0.72)
    ya, ys, yb = a1["a"][1], 151, a2["b"][1]
    for name, yy in (("a", ya), ("sel", ys), ("b", yb)):
        f.text(486, yy, name, 14, "f-ink", weight=700, mono=True)
    f.wire((498, ya), "h", a1["a"][0], role="data", arrow=False)
    f.wire((506, ys), "h", 524, "v", inv["a"][1], "h", inv["a"][0], role="data", arrow=False)
    f.dot(524, ys, "data")
    f.wire((524, ys), "v", a2["a"][1], "h", a2["a"][0], role="data", arrow=False)
    f.wire(inv["o"], "h", 598, "v", a1["b"][1], "h", a1["b"][0], role="data", arrow=False)
    f.wire((498, yb), "h", a2["b"][0], role="data", arrow=False)
    f.wire(a1["o"], "h", 690, "v", orr["a"][1], "h", orr["a"][0], role="data", arrow=False)
    f.wire(a2["o"], "h", 690, "v", orr["b"][1], "h", orr["b"][0], role="data", arrow=False)
    f.wire(orr["o"], "h", 782, role="data")
    f.text(774, orr["o"][1] - 14, "y", 14, "f-ink", weight=700, mono=True)
    f.text(681, 74, "t", 12, "t-data", mono=True, weight=700)
    f.text(681, 203, "u", 12, "t-data", mono=True, weight=700)
    f.text(630, 266, "三行代码是一直通着电的几个元件", 13, "f-ink2")
    f.text(630, 287, "谁先写、谁后写，电路都一样", 13, "f-ink2")
    return f


@fig("toolbox_module")
def module():
    f = Fig(840, 272)
    code = ["module mux2 (", "    input  logic a,", "    input  logic b,", "    input  logic sel,", "    output logic y", ");", "    assign y = sel ? b : a;", "endmodule"]
    x0, y0, lh = 38, 42, 25
    f.rect(20, 18, 326, 236, "f-paper", 12)
    f.rect(28, y0 - 12, 310, lh, "f-ctl", 5, 'stroke="none"')
    f.rect(28, y0 + lh - 12, 310, lh * 4, "f-io", 5, 'stroke="none"')
    f.rect(28, y0 + lh * 6 - 12, 310, lh, "f-comb", 5, 'stroke="none"')
    for i, s in enumerate(code):
        f.text(x0, y0 + i * lh, s, 13.5, "f-ink", anchor="start", mono=True, weight=500, extra='xml:space="preserve"')
    for row, role, head, sub in [(0, "ctl", "模块名", "这种电路的“型号”"), (2.5, "io", "端口", "方向 · 类型 · 名字：对外的引脚"), (6, "comb", "模块体", "内部怎么连：y 由谁驱动")]:
        y = y0 + row * lh
        f.wire((340, y), "h", 376, role=role, arrow=False, width=1.4)
        f.dot(376, y, role)
        f.text(388, y - 9, head, 14, f"t-{role}", anchor="start", weight=700)
        f.text(388, y + 10, sub, 12, "f-ink2", anchor="start")
    f.box(678, 76, 104, 122, "", role="comb", rx=10)
    f.text(730, 137, "mux2", 15, "f-ink", weight=700, mono=True)
    for i, name in enumerate(["a", "b", "sel"]):
        py = 101 + i * 36
        f.wire((640, py), "h", 678, role="io", width=1.8)
        f.text(632, py, name, 13, "f-ink", anchor="end", mono=True, weight=600)
    f.wire((782, 137), "h", 820, role="io", width=1.8)
    f.text(802, 122, "y", 13, "f-ink", mono=True, weight=600)
    f.text(730, 220, "别的模块只看得到这个外壳", 11.5, "f-ink2")
    return f


@fig("toolbox_tb")
def testbench():
    f = Fig(840, 306)
    f.group(18, 26, 804, 214, "tb_mux2：测试台。它没有端口，因为它就是 mux2 的整个外部世界", role="io")
    f.box(52, 86, 180, 100, "", role="ctl")
    f.text(142, 114, "出题", 15, "f-ink", weight=700)
    f.text(142, 138, "initial 块按时间顺序", 11.5, "f-ink2")
    f.text(142, 156, "给 a、b、sel 赋值", 11.5, "f-ink2")
    f.box(346, 76, 152, 120, "", role="comb")
    f.text(422, 122, "mux2", 16, "f-ink", weight=700, mono=True)
    f.text(422, 146, "实例名 dut", 11.5, "f-ink2")
    f.text(422, 164, "被测的电路", 11.5, "f-ink2")
    f.box(612, 86, 176, 100, "", role="mem")
    f.text(700, 114, "对答案", 15, "f-ink", weight=700)
    f.text(700, 138, "y !== 应当的值", 11.5, "t-mem", weight=600)
    f.text(700, 156, "就报 FAIL 并停下", 11.5, "f-ink2")
    for i, name in enumerate(["a", "b", "sel"]):
        y = 106 + i * 30
        f.wire((232, y), "h", 346, role="ctl")
        f.text(289, y - 9, name, 12.5, "t-ctl", mono=True, weight=700)
    f.wire((498, 136), "h", 612, role="comb")
    f.text(555, 126, "y", 12.5, "t-comb", mono=True, weight=700)
    f.wire((142, 86), "v", 60, "h", 700, "v", 86, role="mem", dash=True)
    f.text(422, 50, "出题的人自己知道标准答案", 11.5, "t-mem", weight=600)
    f.wire((422, 196), "v", 266, role="io", dash=True)
    f.pill(422, 282, "$dumpvars → build/mux2.vcd", role="io", mono=True, size=12)
    f.text(584, 282, "每根信号的每次变化都记进波形文件", 12, "f-ink2", anchor="start")
    return f


@fig("toolbox_flow")
def flow():
    f = Fig(840, 156)
    a = f.box(14, 42, 132, 66, "", role="io")
    f.text(80, 64, "mux2.sv", 12.5, "f-ink", mono=True, weight=650)
    f.text(80, 85, "tb_mux2.sv", 12.5, "f-ink", mono=True, weight=650)
    b = f.box(190, 34, 160, 82, "", role="data")
    f.text(270, 57, "iverilog", 14, "f-ink", mono=True, weight=700)
    f.text(270, 78, "查语法，展开各层模块", 11.5, "f-ink2")
    f.text(270, 96, "把端口都连上", 11.5, "f-ink2")
    c = f.box(394, 47, 130, 56, "", role="io")
    f.text(459, 66, "tb_mux2.vvp", 12.5, "f-ink", mono=True, weight=650)
    f.text(459, 86, "编译好的仿真模型", 11, "f-ink2")
    d = f.box(568, 34, 112, 82, "", role="data")
    f.text(624, 57, "vvp", 14, "f-ink", mono=True, weight=700)
    f.text(624, 78, "推进时间", 11.5, "f-ink2")
    f.text(624, 96, "算每次变化", 11.5, "f-ink2")
    e1 = f.box(722, 24, 106, 44, "PASS / FAIL", role="mem", size=12.5, mono=True)
    e2 = f.box(722, 84, 106, 44, "mux2.vcd", role="seq", size=12.5, mono=True)
    f.wire(a.r, "h", b.x)
    f.wire(b.r, "h", c.x)
    f.wire(c.r, "h", d.x)
    f.wire(d.r, "h", 701, "v", e1.cy, "h", e1.x)
    f.wire(d.r, "h", 701, "v", e2.cy, "h", e2.x)
    f.text(270, 138, "① 编译", 12.5, "t-data", weight=650)
    f.text(624, 138, "② 仿真", 12.5, "t-data", weight=650)
    return f


@fig("toolbox_tools")
def tools():
    f = Fig(840, 470)
    src = f.box(18, 176, 140, 112, "", role="io")
    f.text(88, 206, "mux2.sv", 13.5, "f-ink", weight=700, mono=True)
    f.text(88, 229, "tb_mux2.sv", 13.5, "f-ink", weight=700, mono=True)
    f.text(88, 260, "你写的设计和测试台", 11.5, "f-ink2")
    rows = [("Icarus Verilog", "iverilog · vvp", "data", "给这组输入，输出是什么？", "波形、PASS / FAIL", "这一章"),
            ("Verilator", "verilator", "ctl", "代码里有没有可疑的写法？", "警告；也能高速仿真", "这一章"),
            ("Yosys", "yosys · netlistsvg", "comb", "这段代码到底是什么电路？", "网表、原理图、单元数", "这一章"),
            ("SymbiYosys", "sby · 求解器", "gold", "有没有任何输入会让它出错？", "证明，或者一个反例", "第四篇"),
            ("nextpnr", "nextpnr-ice40 …", "seq", "在 FPGA 上能跑多快？", "布局布线、最高频率", "第三、八篇"),
            ("OpenROAD 等", "librelane · sta …", "mem", "做成芯片是什么样子？", "版图、签核报告", "第十篇")]
    for i, (name, cmd, role, ask, out, when) in enumerate(rows):
        y = 12 + i * 76
        b = f.box(246, y, 190, 60, "", role=role)
        f.text(341, y + 21, name, 14.5, "f-ink", weight=700)
        f.text(341, y + 42, cmd, 11.5, f"t-{role}", mono=cmd.isascii(), weight=600)
        f.wire(src.r, "h", 202, "v", b.cy, "h", b.x, role=role)
        f.text(456, y + 20, ask, 14, "f-ink", anchor="start", weight=650)
        f.text(456, y + 42, out, 12.2, "f-ink2", anchor="start")
        f.pill(824, y + 30, when, role=role, anchor="end", size=11.5)
    return f


@fig("toolbox_viewer")
def viewer():
    f = Fig(840, 352)
    f.rect(20, 14, 800, 296, "f-paper", 12)
    f.rect(20, 14, 800, 28, "f-box", 12)
    for i, r in enumerate(("hot", "gold", "mem")):
        f.dot(40 + i * 18, 28, r, 5)
    f.text(420, 28, "build/mux2.vcd", 12, "f-ink2", mono=True)
    f.rect(34, 54, 168, 104, "f-io", 8)                                  # 左上：模块的层次
    f.text(48, 72, "模块", 12, "t-io", anchor="start", weight=700)
    f.text(48, 98, "▾ tb_mux2", 13, "f-ink", anchor="start", mono=True)
    f.rect(62, 112, 128, 26, "f-hot", 6)
    f.text(76, 125, "dut", 13, "f-ink", anchor="start", mono=True, weight=700)
    f.rect(34, 170, 168, 128, "f-io", 8)                                 # 左下：选中模块的信号
    f.text(48, 188, "它的信号", 12, "t-io", anchor="start", weight=700)
    for i, n in enumerate(("a", "b", "sel", "y")):
        f.text(62, 212 + i * 22, n, 13, "f-ink", anchor="start", mono=True, weight=600)
    f.rect(250, 54, 556, 244, "f-box", 8)                                # 右边：名字、数值、波形
    f.line(352, 54, 352, 298, "io", 1)
    x0, cell = 368, 53
    for i in range(9):
        f.line(x0 + i * cell, 80, x0 + i * cell, 292, cls="s-line", width=1)
        f.text(x0 + i * cell, 69, str(i * 10), 11, "f-ink2", mono=True)
    waves = [("a", "01010101", "data"), ("b", "00110011", "data"), ("sel", "00001111", "ctl"), ("y", "01010011", "comb")]
    for r, (n, bits, role) in enumerate(waves):
        y = 98 + r * 49
        f.text(264, y + 13, n, 13, "f-ink", anchor="start", mono=True, weight=700)
        f.text(338, y + 13, bits[5], 13, "t-hot", anchor="end", mono=True, weight=700)
        d, last = "", None
        for i, b in enumerate(bits):
            yy = y if b == "1" else y + 26
            d += (f"M{x0},{yy}" if last is None else f"L{x0 + i * cell},{yy}") + f"L{x0 + (i + 1) * cell},{yy}"
            last = b
        f.raw(f'<path d="{d}" class="s-{role}" fill="none" stroke-width="2.2"/>')
    cx = x0 + 5.5 * cell
    f.line(cx, 76, cx, 294, "hot", 2)
    f.badge(202, 125, "1", "hot")
    f.badge(202, 234, "2", "hot")
    f.badge(806, 298, "3", "hot")
    f.badge(cx, 294, "4", "hot")
    f.wire((213, 234), "h", 248, role="hot")
    f.text(420, 334, "① 先选模块　② 把它的信号加到右边　③ 缩放，直到看见全程　④ 点一下放光标，左边就是那一刻的值", 12.5, "f-ink")
    return f

