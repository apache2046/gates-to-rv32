"""附录《工具命令与支持矩阵》的手绘图。"""
from figlib import Fig, tw
from reg import fig


def _lane(f: Fig, x: float, y: float, items, role: str, gap: float = 25) -> None:
    """一条流水线：t 工具（方框）、f 文件（圆角小签）、e 最后得到的东西（只有字）。从 x 开始，从左往右排。"""
    for kind, text in items:
        mono = kind != "e" and all(ord(c) < 0x2e80 for c in text)
        size = 13 if kind == "t" else 12.5
        w = tw(text, size, mono) + (22 if kind == "t" else 20 if kind == "f" else 6)
        f.line(x, y, x + gap - 3, y, role=role, arrow=True, width=1.6)
        x += gap
        if kind == "t":
            f.box(x, y - 17, w, 34, text, role=role, size=size, mono=mono, rx=7)
        elif kind == "f":
            f.rect(x, y - 13, w, 26, "f-box", 13)
            f.text(x + w / 2, y, text, size, "f-ink", mono=mono)
        else:
            f.text(x + 2, y, text, size, "f-ink2", anchor="start")
        x += w


@fig("toolref_map")
def tools():
    """每件工具读什么文件，写什么文件。"""
    f = Fig(870, 452)
    top, step = 44, 52
    lanes = [
        ("仿真", "comb", [("t", "iverilog"), ("f", ".vvp"), ("t", "vvp"), ("f", ".vcd"), ("t", "gtkwave"), ("e", "看波形")]),
        ("仿真，快", "comb", [("t", "verilator"), ("f", "一个程序"), ("e", "直接运行，也写 .vcd，还能写覆盖率 .dat")]),
        ("证明", "ctl", [("t", "sby"), ("f", "trace.vcd"), ("e", "有反例才有；没有就是 PASS")]),
        ("上 FPGA", "seq", [("t", "yosys"), ("f", ".json"), ("t", "nextpnr"), ("f", ".asc"), ("t", "icepack"), ("f", ".bin"), ("t", "openFPGALoader")]),
        ("看时序", "data", [("t", "yosys"), ("f", "门级网表 .v"), ("t", "sta"), ("e", "slack：每条路径还剩多少时间")]),
        ("做芯片", "data", [("t", "LibreLane"), ("f", ".gds"), ("e", "一步到底，中间调用好几件工具")]),
    ]
    h = step * (len(lanes) - 1) + 40
    f.box(16, top - 20, 92, h, "你的电路\n和测试台", role="gold", size=14)
    f.text(62, top - 20 + h - 22, ".sv", 13, "f-ink2", mono=True)
    for i, (name, role, items) in enumerate(lanes):
        y = top + i * step
        f.text(120, y - 11, name, 12, f"t-{role}", anchor="start", weight=650)
        f.line(108, y, 176, y, role=role, arrow=False, width=1.6)
        _lane(f, 174, y, items, role)
    y = top + len(lanes) * step + 26
    f.box(16, y - 26, 92, 52, "你的程序", ".c .S", role="gold", size=14)
    f.text(120, y - 11, "软件", 12, "t-mem", anchor="start", weight=650)
    f.line(108, y, 176, y, role="mem", arrow=False, width=1.6)
    _lane(f, 174, y, [("t", "gcc"), ("f", ".elf"), ("t", "objcopy"), ("f", ".hex"), ("e", "用 $readmemh 装进仿真里的存储器")], "mem")
    return f
