"""断言（sva）一章的数据图和表。"""
import re

import chart
from genlib import chart_figure, code, gen, need, run, table

LAB = "labs/sva"


@gen("sva_early")
def early(pg, pos, kw, cap):
    out = run("make early", LAB).out
    bugs, zh = ["fifo_lap", "fifo_full32", "fifo_push", "fifo_elseif"], ["断言先", "同一个周期", "scoreboard 先"]
    rows, cols = [], [[], [], []]
    for b in bugs:
        m = re.search(rf"^{b}\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(-?[\d.]+)", out, re.M)
        nums = [int(m.group(k)) for k in range(1, 4)]
        for c, n in zip(cols, nums):
            c.append(n)
        rows.append([code(b), *map(str, nums), m.group(7)])
        if sum(int(m.group(k)) for k in range(4, 7)):
            pg.errors.append(f"sva_early：{b} 有种子只被一方发现，图注要改")
    svg = chart.group_col(bugs, list(zip(zh, cols)), title="40 个随机种子里，谁先报错", unit=" 个种子", pw=560, h=270)
    return chart_figure(pg, [svg], cap, ["错误版本", *zh, "断言平均早几个周期"], rows, ident="sva_early")


@gen("sva_cost")
def cost(pg, pos, kw, cap):
    out = run("make cost-show", LAB, deps=["labs/sva/cost.json"]).out
    data = [(m.group(3), float(m.group(1)), m.group(2)) for m in re.finditer(r"^\s+([\d.]+) ns\s+([\d.]+) 倍\s+(.+)$", out, re.M)]
    svg = chart.hbar_chart([(n, v) for n, v, _ in data], title="每仿真一个时钟周期用的处理器时间", unit=" ns", w=760)
    return chart_figure(pg, [svg], cap, ["配置", "ns / 周期", "倍数"], [[n, f"{v:.1f}", x] for n, v, x in data], ident="sva_cost")


@gen("sva_recipes")
def recipes(pg, pos, kw, cap):
    """从 recipes.sv 里取出每条规矩的中文说法和 SVA 写法，排成一张表；次数来自同一个文件的随机对照。"""
    src = pg.path("./recipes.sv").read_text(encoding="utf-8")
    out = run("make recipes", LAB).out
    need(out, r"(PASS  recipes)", cast=None)
    rows = []
    for m in re.finditer(r"^    // (\d+) (.+)\n    s\d+: assert property \((.+)\)\s+else ns", src, re.M):
        n = need(out, rf"第\s+{m.group(1)} 条\s+违反\s+(\d+) 次", cast=int)
        rows.append([m.group(1), m.group(2), code(m.group(3).replace("disable iff (1'b0) ", "")), f"{n:,}"])
    if len(rows) != 12:
        pg.errors.append(f"sva_recipes：只认出 {len(rows)} 条")
    return table(["", "规矩", "并发断言（时钟和复位写在 default 里）", "随机信号违反的次数"], rows, "r..r")
