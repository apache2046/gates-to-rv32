"""项目 uartcalc 的生成器：每个实例占多少。数字来自 labs/uartcalc 的 make size。"""
import re

import chart
from genlib import chart_figure, code, gen, run

SAY = {"顶层自己": "顶层自己", "u_rx": "uart_rx", "u_in": "收的 fifo", "u_parse": "parse", "u_compute": "compute 自己", "u_mul": "　mulseq", "u_div": "　divseq", "u_print": "print", "u_out": "发的 fifo", "u_tx": "uart_tx"}


@gen("uartcalc_parts")
def uartcalc_parts(pg, pos, kw, cap):
    """参考设计的每个实例在 iCE40 里用多少查找表、触发器、进位单元。"""
    out = run("make -s size SOL=1", "labs/uartcalc").out
    got = {m[0]: [int(v) for v in m[1:]] for m in re.findall(r"^\s+(顶层自己|u_\w+)\S*\s+(\d+)\s+(\d+)\s+(\d+)$", out, re.M)}
    if set(got) != set(SAY):
        raise RuntimeError(f"实例对不上：{sorted(got)}\n{out[-800:]}")
    order = [k for k in SAY if k != "顶层自己"]
    if max(order, key=lambda k: got[k][0]) != "u_print" or max(order, key=lambda k: got[k][1]) != "u_print":
        raise RuntimeError(f"正文说 print 最大，实测不是：{got}")
    if 2 * max(got["u_mul"][0], got["u_div"][0]) >= got["u_print"][0]:
        raise RuntimeError(f"图注说乘法器、除法器各自不到 print 的一半，实测不是：{got}")
    c = chart.hbar_chart([(SAY[k], got[k][0]) for k in order], title="每一块用了多少个查找表", unit=" 个", w=600)
    rows = [[code(SAY[k].strip("　")) if SAY[k].strip("　").isascii() else SAY[k], *map(str, got[k])] for k in SAY]
    return chart_figure(pg, [c], cap, ["实例", "查找表", "触发器", "进位单元"], rows, ident="parts", align=".rrr", src="make size 实测")
