"""第 stream 章的生成器：缓冲对照表、ready 链的频率、FIFO 的水位、名额和吞吐。数字全部来自 labs/stream 里的命令。"""
import re

import chart
from figlib import Fig
from genlib import chart_figure, code, gen, need, run, table

LAB = "labs/stream"


def res(name: str, p: str = "") -> dict[str, int]:
    out = run(f'make -s ice40-{name}' + (f' P="{p}"' if p else ""), LAB).out
    got = {k: int(v) for k, v in re.findall(r"^\s+(\S.*?)\s+(\d+)(?:\s+（.*）)?$", out, re.M)}
    if not got:
        raise RuntimeError(f"ice40-{name} 没有打印资源：{out[-400:]}")
    return {k: got.get(k, 0) for k in ("块 RAM", "触发器", "查找表")}


@gen("stream_bufs")
def stream_bufs(pg, pos, kw, cap):
    """五种缓冲接在同一个测试台上量出来的脾气。"""
    rows = []
    for name in ("halfbuf", "hsreg", "skid", "regslice", "fifo"):
        out = run(f"make -s sim-{name}", LAB)
        lat = need(out, r"延迟 (\d+)，吞吐", int)
        rate = need(out, r"吞吐 (\d+) %", int)
        room = need(out, r"容量 (\d+)；", int)
        thru = need(run(f"make -s through-{name}", LAB), r"组合直通：(.*)$", None)
        cut_f = "✗" if "out_valid" in thru else "✓"
        cut_b = "✗" if "→ in_ready" in thru else "✓"
        r = res(name)
        mark = {"✓": '<span class="t-mem">✓</span>', "✗": '<span class="t-hot">✗</span>'}
        rows.append([code(name), mark[cut_f], mark[cut_b], f"{rate} %", str(lat), str(room), str(r["触发器"]), str(r["查找表"])])
    return table(["8 位宽", "切断 valid、data", "切断 ready", "吞吐", "延迟", "装几个", "触发器", "查找表"], rows, ".ccrrrrr")


@gen("stream_chain")
def stream_chain(pg, pos, kw, cap):
    """级数越多，hsreg 链的频率掉得越快；regslice 基本不变。"""
    ns = [1, 2, 4, 8, 16, 32]
    f, lc = {}, {}
    for sl in (0, 1):
        for n in ns:
            out = run(f'make -s seeds-chain_top P="-set N {n} -set SLICE {sl}"', LAB)
            f[sl, n] = need(out, r"最高 (\d+) MHz", int)
            lc[sl, n] = need(out, r"(\d+) 个逻辑单元", int)
    c = chart.line_chart([("hsreg", [f[0, n] for n in ns]), ("regslice", [f[1, n] for n in ns])], [str(n) for n in ns],
                         title="首尾相接多少级，还能跑多快（MHz）", xlabel="级数", unit=" MHz", pw=430, h=280)
    rows = [[str(n), str(f[0, n]), str(f[1, n]), str(lc[0, n]), str(lc[1, n])] for n in ns]
    return chart_figure(pg, [c], cap, ["级数", "hsreg MHz", "regslice MHz", "hsreg 逻辑单元", "regslice 逻辑单元"], rows, ident="chain", align="rrrrr", src="nextpnr-ice40，5 个种子的中位数")


def _level(burst: int, take: int, every: int) -> tuple[list[int], int]:
    out = run(f"make -s level BURST={burst} TAKE={take} EVERY={every} PLUS=+trace", LAB).out
    ys = [int(v) for v in re.findall(r"^水位 \d+ (\d+)$", out, re.M)]
    top = need(out, r"深度要 (\d+)", int)
    if not ys or max(ys) != top:
        raise RuntimeError(f"水位对不上：{top}，{ys[:5]}")
    return [0] + ys, top


@gen("stream_level")
def stream_level(pg, pos, kw, cap):
    """两道例题的水位图：FIFO 里每个周期有几个。"""
    f = Fig(860, 250)
    rows = []
    for x0, (burst, take, every), name in ((44, (64, 3, 4), "连着来 64 个，每 4 个周期收 3 个"), (480, (160, 8, 10), "连着来 160 个，每 10 个周期收 8 个")):
        ys, top = _level(burst, take, every)
        w, h, y1 = 336, 150, 206
        sx, sy = w / (len(ys) - 1), h / (top * 1.12)
        f.text(x0 + w / 2, 16, name, 13.5, "f-ink", weight=700)
        pts = " ".join(f"L{x0 + i * sx:.1f},{y1 - v * sy:.1f}" for i, v in enumerate(ys))
        f.raw(f'<path d="M{x0},{y1} {pts} L{x0 + w},{y1} Z" class="f-data" stroke-width="0" fill-opacity=".5"/>')
        f.raw(f'<path d="M{x0},{y1} {pts}" class="b-none s-data" stroke-width="1.8"/>')
        f.line(x0, y1, x0 + w, y1, role="line", width=1.4)
        f.line(x0, y1 - top * sy, x0 + w, y1 - top * sy, role="hot", width=1.4, dash=True)
        f.text(x0 + w, y1 - top * sy - 11, f"最高 {top}", 13, "t-hot", weight=700, anchor="end")
        bx = x0 + burst * sx
        f.line(bx, y1 - top * sy, bx, y1 + 6, role="ctl", width=1.3, dash=True)
        f.text(bx, y1 + 18, f"第 {burst} 个周期，来完了", 12, "t-ctl", weight=650)
        f.text(x0 - 8, y1, "0", 11.5, "f-ink2", anchor="end")
        rows.append([str(burst), f"{take} / {every}", f"{burst} − {burst} × {take}/{every} = {burst - burst * take // every}", str(top), str(len(ys) - 1)])
    return chart_figure(pg, [f.svg()], cap, ["连着来几个", "下游的节奏", "手算", "实测最高", "多少个周期之后清空"], rows, ident="level", align="rrrrr", src="make level 实测")


@gen("stream_credits")
def stream_credits(pg, pos, kw, cap):
    """名额数和吞吐：往返几个周期，就要几个名额。"""
    out = run("make -s sim-credits", LAB).out
    got = {int(k): [int(v) for v in vs.split()] for k, vs in re.findall(r"^路上 (\d) 级((?:\s+\d+){14})$", out, re.M)}
    if sorted(got) != [1, 2, 4]:
        raise RuntimeError(out[-500:])
    xs = [str(c) for c in range(1, 15)]
    c = chart.line_chart([(f"单程 {k} 级寄存器", [round(v / 10) for v in got[k]]) for k in (1, 2, 4)], xs,
                         title="给几个名额，线能用上百分之几", xlabel="名额", unit=" %", pw=520, h=280)
    rows = [[x] + [str(got[k][i]) for k in (1, 2, 4)] for i, x in enumerate(xs)]
    return chart_figure(pg, [c], cap, ["名额"] + [f"单程 {k} 级：每 1000 个周期过几个" for k in (1, 2, 4)], rows, ident="credits", align="rrrr", src="Icarus 实测")


@gen("stream_fifos")
def stream_fifos(pg, pos, kw, cap):
    """同样的深度，三种 FIFO 各用多少。"""
    rows = []
    for name, note, depth in (("fifo", "指针多一位", 16), ("fifo_cnt", "计数器", 16), ("fifo_bram", "块 RAM", 16), ("fifo", "指针多一位", 64), ("fifo_cnt", "计数器", 64), ("fifo_bram", "块 RAM", 64), ("fifo_bram", "块 RAM", 512)):
        r = res(name, f"-set DEPTH {depth}")
        rows.append([str(depth), f"{code(name)}（{note}）", str(r["触发器"]), str(r["查找表"]), str(r["块 RAM"])])
    return table(["深度（8 位宽）", "写法", "触发器", "查找表", "块 RAM"], rows, "r.rrr")
