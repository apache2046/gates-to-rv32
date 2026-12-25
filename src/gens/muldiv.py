"""《乘、除与小数》（muldiv）的数据图：加、乘、除各有多大多深；三种舍入的误差怎样累积。"""
import json
import re

import chart
from genlib import chart_figure, gen, run

LAB = "labs/muldiv"


@gen("muldiv_size")
def muldiv_size(pg, pos, kw, cap):
    """加、乘、除在 8、16、32 位时的级数和门数（make area-size）。"""
    rows = json.loads(run("make -s area-size JSON=1", LAB).out.splitlines()[-1])
    val = {(r["top"], r["params"]["N"]): r for r in rows}
    sizes = [8, 16, 32]
    depth = {k: [val[k, n]["depth"] for n in sizes] for k in ("add", "mul", "div")}
    gates = {k: [val[k, n]["gates"] for n in sizes] for k in ("add", "mul", "div")}
    # 正文说：位数翻倍，加法的门翻倍多一点，乘法和除法变成四倍上下；32 位时乘法是加法的二十多倍，除法和乘法差不多；除法的级数是乘法的十倍以上
    ok = (2 < gates["add"][2] / gates["add"][1] < 2.6 and all(3.8 < gates[k][2] / gates[k][1] < 4.7 for k in ("mul", "div"))
          and 24 < gates["mul"][2] / gates["add"][2] < 32 and 1 < gates["div"][2] / gates["mul"][2] < 1.6
          and 2 < depth["mul"][2] / depth["add"][2] < 3 and depth["div"][2] > 10 * depth["mul"][2] and depth["div"][2] > 500)
    if not ok:
        return pg.error(f"muldiv_size：级数 {depth}，门数 {gates}，和正文的说法对不上")
    zh = {"add": "加法", "mul": "乘法", "div": "除法"}
    xs = [str(n) for n in sizes]
    c1 = chart.line_chart([(zh[k], depth[k]) for k in zh], xs, title="最长的一条路要穿过几级门", xlabel="位数 N", unit=" 级", pw=190)
    c2 = chart.line_chart([(zh[k], gates[k]) for k in zh], xs, title="一共多少个门", xlabel="位数 N", unit=" 个", pw=190)
    table = [[f"{zh[k]}（<code>{k}.sv</code>）", *[f"{d} 级，{g} 个门" for d, g in zip(depth[k], gates[k])]] for k in zh]
    return chart_figure(pg, [c1, c2], cap, ["运算", *[f"{n} 位" for n in sizes]], table, ident="muldiv_size")


@gen("muldiv_drift")
def muldiv_drift(pg, pos, kw, cap):
    """1000 个结果加起来，三种舍入各偏了多少（make drift）。画的是绝对值，方向写在表里。"""
    out = run("make -s drift", LAB).out
    rows = [[float(x) for x in m] for m in re.findall(r"^\s+(\d+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s*$", out, re.M)]
    if len(rows) != 5 or not (rows[-1][1] < -300 and 80 < rows[-1][2] < 160 and abs(rows[-1][3]) < 40):
        return pg.error(f"muldiv_drift：没有读到五行数字，或者和正文的说法对不上\n{out[-500:]}")
    names = ["截断", "四舍五入", "向偶舍入"]
    xs = ["0"] + [f"{r[0]:.0f}" for r in rows]
    c = chart.line_chart([(n, [0.0] + [abs(r[k + 1]) for r in rows]) for k, n in enumerate(names)], xs, title="累计偏了多少格（绝对值）", xlabel="加了几个数", unit=" 格", pw=380)
    table = [[f"{r[0]:.0f}", *[f"{v:+.2f}".replace("-", "−") for v in r[1:]]] for r in rows]
    return chart_figure(pg, [c], cap, ["加了几个数", *names], table, ident="muldiv_drift", align="rrrr")
