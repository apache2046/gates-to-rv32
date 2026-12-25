"""simulator 一章的生成器：编译加运行一共要多久。数字来自 labs/simulator/speed 的 make total。"""
import re

import chart
from genlib import GenError, chart_figure, gen, run

LAB = "labs/simulator/speed"
DEPS = ["labs/simulator/lab.py", "labs/simulator/minisim.py"]


@gen("simulator_total")
def total(pg, pos, kw, cap):
    res = run("make -s total", LAB, deps=DEPS)
    rows = re.findall(r"^\s*(\d+)\s+([\d.]+)\s+([\d.]+)\s*$", res.out, re.M)
    if len(rows) != 4:
        raise GenError(f"make total 的输出认不出来：\n{res.out[-600:]}")
    pts = [(int(c), float(a), float(b)) for c, a, b in rows]
    slope = (pts[-1][1] - pts[0][1]) / pts[-1][0]
    cross = (pts[-1][2] - pts[0][1]) / slope                    # 两条线在多少个周期处相交；正文说“不到十万”
    if not 50_000 < cross < 100_000:
        raise GenError(f"两条线相交在 {cross:.0f} 个周期，和正文说的不符：\n{res.out}")
    xs = ["0" if c == "0" else f"{int(c) // 10000} 万" for c, _, _ in rows]
    series = [("Icarus", [float(a) for _, a, _ in rows]), ("Verilator", [float(b) for _, _, b in rows])]
    svg = chart.line_chart(series, xs, title="编译加运行，一共花多少 CPU 时间（64 路，每个周期都在变）", xlabel="仿真多少个周期", unit=" 秒", pw=420, h=290)
    return chart_figure(pg, [svg], cap, ["周期数", "Icarus（秒）", "Verilator（秒）"], [[x, a, b] for x, (_, a, b) in zip(xs, rows)], ident="simulator_total")
