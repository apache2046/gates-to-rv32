"""第 1 章的手绘图。"""
from figlib import Fig
from reg import fig


@fig("c01_sw_hw")
def sw_hw():
    f = Fig(800, 300)
    # ── 左：程序 ──
    f.text(200, 24, "程序：一次只做一步", 15, "f-ink", weight=700)
    f.rect(40, 46, 320, 196, "f-paper", 12)
    lines = ["t = a & ~sel;", "u = b & sel;", "y = t | u;"]
    for i, s in enumerate(lines):
        y = 66 + i * 54
        role = "gold" if i == 1 else "io"
        f.box(130, y, 200, 40, s, role=role, mono=True, size=13.5, weight=600)
    f.wire((62, 140), "h", 124, role="gold", width=2.2)
    f.text(84, 124, "执行到", 11.5, "t-gold", weight=650)
    f.text(84, 158, "这一行", 11.5, "t-gold", weight=650)
    f.wire((346, 86), "h", 352, "v", 194, "h", 338, role="io", dash=True, radius=6)
    f.text(200, 262, "同一时刻只有一条语句在起作用", 13, "f-ink2")
    f.text(200, 282, "调换语句顺序，结果可能就变了", 13, "f-ink2")
    # ── 右：电路 ──
    f.text(600, 24, "电路：所有元件同时在工作", 15, "f-ink", weight=700)
    f.rect(440, 46, 320, 196, "f-paper", 12)
    a1 = f.gate("and", 590, 70)
    a2 = f.gate("and", 590, 172)
    orr = f.gate("or", 676, 121)
    inv = f.gate("not", 508, 96, s=0.72)
    ya, ys, yb = a1["a"][1], 151, a2["b"][1]
    f.text(462, ya, "a", 14, "f-ink", weight=700, mono=True)
    f.text(462, ys, "sel", 14, "f-ink", weight=700, mono=True)
    f.text(462, yb, "b", 14, "f-ink", weight=700, mono=True)
    f.wire((474, ya), "h", a1["a"][0], role="data", arrow=False)
    f.wire((480, ys), "h", 494, "v", inv["a"][1], "h", inv["a"][0], role="data", arrow=False)
    f.dot(494, ys, "data")
    f.wire((494, ys), "v", a2["a"][1], "h", a2["a"][0], role="data", arrow=False)
    f.wire(inv["o"], "h", 566, "v", a1["b"][1], "h", a1["b"][0], role="data", arrow=False)
    f.wire((474, yb), "h", a2["b"][0], role="data", arrow=False)
    f.wire(a1["o"], "h", 654, "v", orr["a"][1], "h", orr["a"][0], role="data", arrow=False)
    f.wire(a2["o"], "h", 654, "v", orr["b"][1], "h", orr["b"][0], role="data", arrow=False)
    f.wire(orr["o"], "h", 742, role="data")
    f.text(750, orr["o"][1] - 14, "y", 14, "f-ink", weight=700, mono=True)
    f.text(625, 62, "t", 12, "t-data", mono=True, weight=700)
    f.text(625, 212, "u", 12, "t-data", mono=True, weight=700)
    f.text(600, 262, "三条语句是三个一直通着电的元件", 13, "f-ink2")
    f.text(600, 282, "谁先写谁后写，电路都一样", 13, "f-ink2")
    return f


@fig("c01_tools")
def tools():
    f = Fig(800, 404)
    src = f.box(18, 150, 132, 104, "", role="io")
    f.text(84, 180, "mux2.sv", 13.5, "f-ink", weight=700, mono=True)
    f.text(84, 202, "tb_mux2.sv", 13.5, "f-ink", weight=700, mono=True)
    f.text(84, 230, "你写的 RTL 与测试台", 11.5, "f-ink2")
    rows = [
        ("Icarus Verilog", "iverilog · vvp", "data", "把电路“跑”起来", "波形、PASS / FAIL", "第 1 章起"),
        ("Verilator", "verilator", "ctl", "不运行就挑毛病；高速仿真", "警告清单、覆盖率", "第 1 章起"),
        ("Yosys", "yosys · netlistsvg", "comb", "把代码变成门和触发器", "原理图、单元数量", "第 1 章起"),
        ("SymbiYosys", "sby · SMT 求解器", "gold", "穷尽所有输入去找反例", "证明，或一条反例波形", "第 8 章起"),
        ("nextpnr", "nextpnr · icestorm", "seq", "把门摆进 FPGA 并连线", "最高频率、位流", "第 16 章"),
    ]
    for i, (name, cmd, role, verb, out, when) in enumerate(rows):
        y = 12 + i * 78
        b = f.box(232, y, 196, 62, "", role=role)
        f.text(330, y + 22, name, 14.5, "f-ink", weight=700)
        f.text(330, y + 43, cmd, 11.5, f"t-{role}", mono=True, weight=600)
        f.wire(src.r, "h", 192, "v", b.cy, "h", b.x, role=role)
        f.wire(b.r, "h", 500, role=role)
        f.text(464, b.cy - 11, "", 10, "f-dim")
        f.text(512, y + 20, out, 14, "f-ink", anchor="start", weight=650)
        f.text(512, y + 42, verb, 12, "f-ink2", anchor="start")
        f.pill(782, y + 20, when, role=role, anchor="end", size=11)
    return f


@fig("c01_module")
def module():
    f = Fig(800, 268)
    code = ["module mux2 (", "    input  logic a,", "    input  logic b,", "    input  logic sel,", "    output logic y", ");",
            "    assign y = sel ? b : a;", "endmodule"]
    x0, y0, lh = 34, 40, 25
    f.rect(18, 18, 318, 232, "f-paper", 12)
    f.rect(26, y0 - 12, 302, lh, "f-ctl", 5, 'stroke="none"')
    f.rect(26, y0 + lh - 12, 302, lh * 4, "f-io", 5, 'stroke="none"')
    f.rect(26, y0 + lh * 6 - 12, 302, lh, "f-comb", 5, 'stroke="none"')
    for i, s in enumerate(code):
        f.text(x0, y0 + i * lh, s, 13.5, "f-ink", anchor="start", mono=True, weight=500, extra='xml:space="preserve"')
    notes = [(0, "ctl", "模块名", "这种电路的“型号”"), (2.5, "io", "端口", "方向 · 类型 · 名字，对外的引脚"),
             (6, "comb", "模块体", "内部怎么连：y 由谁驱动")]
    for row, role, head, sub in notes:
        y = y0 + row * lh
        f.wire((330, y), "h", 362, role=role, arrow=False, width=1.4)
        f.dot(362, y, role)
        f.text(374, y - 9, head, 14, f"t-{role}", anchor="start", weight=700)
        f.text(374, y + 10, sub, 12, "f-ink2", anchor="start")
    # 芯片视图
    chip = f.box(646, 74, 100, 120, "", role="comb", rx=10)
    f.text(696, 134, "mux2", 15, "f-ink", weight=700, mono=True)
    for i, name in enumerate(["a", "b", "sel"]):
        py = 98 + i * 36
        f.wire((606, py), "h", 646, role="io", width=1.8)
        f.text(596, py, name, 13, "f-ink", anchor="end", mono=True, weight=600)
    f.wire((746, 134), "h", 784, role="io", width=1.8)
    f.text(766, 119, "y", 13, "f-ink", mono=True, weight=600)
    f.text(696, 214, "别的模块只看得到这个外壳", 11.5, "f-ink2")
    f.text(696, 56, "实例化之后", 11.5, "f-dim")
    return f


@fig("c01_tb")
def testbench():
    f = Fig(800, 306)
    f.group(16, 26, 768, 214, "tb_mux2 · 测试台（没有端口：它就是 mux2 的整个外部世界）", role="io")
    stim = f.box(48, 86, 168, 100, "", role="ctl")
    f.text(132, 114, "激励", 15, "f-ink", weight=700)
    f.text(132, 138, "initial 块按时间顺序", 11.5, "f-ink2")
    f.text(132, 156, "给 a、b、sel 赋值", 11.5, "f-ink2")
    dut = f.box(326, 76, 148, 120, "", role="comb")
    f.text(400, 122, "mux2", 16, "f-ink", weight=700, mono=True)
    f.text(400, 146, "实例名 dut", 11.5, "f-ink2")
    f.text(400, 164, "被测电路", 11.5, "f-ink2")
    chk = f.box(584, 86, 168, 100, "", role="mem")
    f.text(668, 114, "检查", 15, "f-ink", weight=700)
    f.text(668, 138, "y !== 期望值", 11.5, "t-mem", mono=True, weight=600)
    f.text(668, 156, "就报 FAIL 并停止", 11.5, "f-ink2")
    for i, name in enumerate(["a", "b", "sel"]):
        y = 106 + i * 30
        f.wire((216, y), "h", 326, role="ctl")
        f.text(271, y - 9, name, 12.5, "t-ctl", mono=True, weight=700)
    f.wire((474, 136), "h", 584, role="comb")
    f.text(529, 126, "y", 12.5, "t-comb", mono=True, weight=700)
    f.wire((132, 86), "v", 56, "h", 668, "v", 86, role="mem", dash=True)
    f.text(400, 47, "同一个测试台既出题，也知道答案", 11.5, "t-mem", weight=600)
    f.wire((400, 196), "v", 268, role="io", dash=True)
    f.pill(400, 284, "$dumpvars → build/mux2.vcd", role="io", mono=True, size=12)
    f.text(558, 284, "所有信号的变化都记进波形文件", 12, "f-ink2", anchor="start")
    return f


@fig("c01_flow")
def flow():
    f = Fig(800, 150)
    a = f.box(14, 40, 128, 66, "", role="io")
    f.text(78, 62, "mux2.sv", 12.5, "f-ink", mono=True, weight=650)
    f.text(78, 82, "tb_mux2.sv", 12.5, "f-ink", mono=True, weight=650)
    b = f.box(182, 34, 150, 78, "", role="data")
    f.text(257, 56, "iverilog", 14, "f-ink", mono=True, weight=700)
    f.text(257, 77, "查语法、展开层次", 11.5, "f-ink2")
    f.text(257, 94, "把端口连成网表", 11.5, "f-ink2")
    c = f.box(372, 46, 122, 54, "", role="io")
    f.text(433, 64, "tb_mux2.vvp", 12.5, "f-ink", mono=True, weight=650)
    f.text(433, 83, "可执行的仿真模型", 11, "f-ink2")
    d = f.box(534, 34, 112, 78, "", role="data")
    f.text(590, 56, "vvp", 14, "f-ink", mono=True, weight=700)
    f.text(590, 77, "按时间推进", 11.5, "f-ink2")
    f.text(590, 94, "逐个处理事件", 11.5, "f-ink2")
    e1 = f.box(686, 22, 100, 44, "PASS / FAIL", role="mem", size=12.5, mono=True)
    e2 = f.box(686, 82, 100, 44, "mux2.vcd", role="seq", size=12.5, mono=True)
    f.wire(a.r, "h", b.x)
    f.wire(b.r, "h", c.x)
    f.wire(c.r, "h", d.x)
    f.wire(d.r, "h", 666, "v", e1.cy, "h", e1.x)
    f.wire(d.r, "h", 666, "v", e2.cy, "h", e2.x)
    f.text(257, 134, "① 编译（elaboration）", 12, "t-data", weight=650)
    f.text(590, 134, "② 仿真", 12, "t-data", weight=650)
    f.text(736, 140, "终端 · 波形", 11.5, "f-ink2")
    return f
