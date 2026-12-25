"""“总线与互连”那一章的数据图。数字全部来自 soc/bus 里的 make scan。"""
import re

import chart
from genlib import chart_figure, gen, run

LAB = "soc/bus"


def scan():
    """返回 (burst 长度表, outstanding 表)，每个是 (横轴, {LAT: [周期数]})。"""
    out = run("make -s scan", LAB).out
    parts = out.split("改变同时在路上的个数")
    if len(parts) != 2:
        raise RuntimeError("make scan 的输出变了：\n" + out)
    res = []
    for p in parts:
        xs = re.findall(r"(\d+)[拍个](?=\s)", p.split("LAT = ")[0].split("第一拍等几个周期")[1] + " ")
        rows = {int(m[1]): [int(x) for x in m[2].split()] for m in re.finditer(r"LAT = (\d+)\s+([\d ]+)", p)}
        if not xs or any(len(v) != len(xs) for v in rows.values()):
            raise RuntimeError("make scan 的表格对不上：\n" + p)
        res.append((xs, rows))
    return res


@gen("bus_scan")
def bus_scan(pg, pos, kw, cap):
    """pos[0]：burst 或 outstanding。纵轴是数据通道有百分之几的周期在搬数据。"""
    which = pos[0]
    xs, rows = scan()[0 if which == "burst" else 1]
    pct = {lat: [51200 / c for c in cyc] for lat, cyc in rows.items()}
    title = "一次一个 burst：越长越划算" if which == "burst" else "burst 固定 16 拍：同时在路上的越多越满"
    c = chart.line_chart([(f"第一拍等 {lat} 个周期", v) for lat, v in pct.items()], xs, title=title,
                         xlabel="每次 burst 几拍" if which == "burst" else "最多同时有几次 burst 在路上", unit="%")
    head = ["每次几拍" if which == "burst" else "同时几个"] + [f"第一拍等 {lat} 个周期" for lat in rows]
    body = [[x] + [f"{cyc[i]} 个周期，{pct[lat][i]:.0f}%" for lat, cyc in rows.items()] for i, x in enumerate(xs)]
    return chart_figure(pg, [c], cap, head, body, ident="scan_" + which, src="soc/bus 实测：读 512 个字")
