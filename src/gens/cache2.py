"""cache（下）的数据图。labs/cache2 里的数来自 make 的输出（有缓存），处理器上的数取自 cpu/sys/results（那边 make numbers 写出来的）。"""
import json
import math
import re
from pathlib import Path

import chart
from genlib import GenError, chart_figure, gen, need, run, table

LAB = "labs/cache2"
RESULTS = Path(__file__).resolve().parents[2] / "cpu/sys/results"
CORE = "cpu/sys · make numbers"
LATS = (1, 10, 30)
ZH = {"coremark": "CoreMark", "dhrystone": "Dhrystone", "sort": "快速排序", "matmul_ikj": "矩阵乘法 ikj", "copy": "抄内存", "list": "打乱的链表"}


def core(name: str):
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def geomean(v) -> float:
    v = list(v)
    return math.exp(sum(map(math.log, v)) / len(v))


def claim(ok: bool, what: str) -> None:
    """正文说了这句话，数字就得支持它；对不上就让构建失败"""
    if not ok:
        raise GenError(f"正文的说法和现在的数对不上：{what}")


@gen("cache2_bus")
def bus(pg, pos, kw, cap):
    """同一个程序，写穿和写回各用几次总线、搬几个字"""
    rows, thru, back, names = [], [], [], []
    for p in ("sort", "dhrystone", "coremark", "matmul_ikj", "copy"):
        out = run(f"make -s writes P={p} SIZE=4K WAYS=2", LAB).out
        n = need(out, r"：(\d+) 条指令", int)
        got = {k: tuple(map(int, re.search(rf"{k}：.*总线请求 +(\d+) 次，搬 +(\d+) 个字", out).groups())) for k in ("写穿", "写回")}
        names.append(ZH[p])
        thru.append(1000 * got["写穿"][0] / n)
        back.append(1000 * got["写回"][0] / n)
        rows.append([ZH[p], f"{got['写穿'][0]:,}", f"{got['写回'][0]:,}", f"{got['写穿'][1]:,}", f"{got['写回'][1]:,}"])
        if p == "dhrystone":
            claim(got["写穿"][0] > 30000 and got["写回"][0] < 60, "Dhrystone 三万多次对几十次")
        if p == "copy":
            claim(1.9 < got["写回"][1] / got["写穿"][1] < 2.2 and got["写回"][0] < 0.6 * got["写穿"][0], "抄内存：请求少一半，字多一倍")
    fig = chart.group_col(names, [("写穿", thru), ("写回", back)], title="每千条指令用几次总线（4 KB，2 路）", digits=0, pw=600)
    return chart_figure(pg, [fig], cap, ["", "请求，写穿", "请求，写回", "搬的字，写穿", "搬的字，写回"], rows, ident="cache2_bus")


@gen("cache2_kinds")
def kinds(pg, pos, kw, cap):
    got = {(r["kind"], r["program"], r["lat"]): r["cpi"] for r in core("write")}
    progs, names = ("coremark", "dhrystone", "sort", "matmul_ikj", "copy"), ("写穿", "写穿+缓冲", "写回")
    claim(got["写穿+缓冲", "copy", 1] < 1.2 and got["写回", "copy", 1] > 1.5, "latency 1 时抄内存，写穿加缓冲更快")
    claim(4.5 < got["写穿+缓冲", "dhrystone", 30] < 5.2 and got["写回", "dhrystone", 30] < 1.2, "latency 30 时 Dhrystone")
    charts = [chart.group_col([ZH[p] for p in progs], [(k, [got[k, p, lat] for p in progs]) for k in names], title=f"latency = {lat}，CPI", digits=2 if lat == 1 else 1, pw=640, h=240) for lat in (1, 30)]
    rows = [[f"{ZH[p]}，{k}"] + [f"{got[k, p, lat]:.2f}" for lat in LATS] for p in progs for k in names]
    return chart_figure(pg, charts, cap, ["CPI", *[f"latency {lat}" for lat in LATS]], rows, ident="cache2_kinds", src=CORE)


@gen("cache2_traffic")
def traffic(pg, pos, kw, cap):
    out = run("make -s traffic", LAB).out
    got = {(m, n.strip()): (int(a), int(b)) for m, n, a, b in re.findall(r"^\s*(MSI|MESI)\s+(.+?)：读写 (\d+) 次，总线 (\d+) 次", out, re.M)}
    names = [n for m, n in got if m == "MSI"]
    claim(len(names) == 5 and got["MSI", "各一个计数器，在同一行"][1] == 256 and got["MSI", "各一个计数器，在两行"][1] == 4 and got["MESI", "各一个计数器，在两行"][1] == 2, "五种共享方式的总线次数")
    return table(["两个核在做什么", "读写", "总线，MSI", "总线，MESI"], [[n, str(got["MSI", n][0]), str(got["MSI", n][1]), str(got["MESI", n][1])] for n in names], ".rrr")


@gen("cache2_ladder")
def ladder(pg, pos, kw, cap):
    """在已经有 I-cache 和分支预测的处理器上，一步步加 D-cache"""
    lad = {(r["step"], r["program"], r["lat"]): r for r in core("ladder")}
    progs = sorted({p for _, p, _ in lad})
    steps = [("+gshare", ""), ("+D-cache", "加 D-cache，写穿，每个 store 都等"), ("+写缓冲", "store 放进写缓冲就算做完"), ("+写回", "改成写回")]
    rows = []
    for (a, _), (b, zh) in zip(steps, steps[1:]):
        rows.append([zh] + [f"{geomean(lad[a, p, lat]['cycles'] / lad[b, p, lat]['cycles'] for p in progs):.2f} 倍" for lat in LATS])
    rows.append(["三步合起来"] + [f"{geomean(lad['+gshare', p, lat]['cycles'] / lad['+写回', p, lat]['cycles'] for p in progs):.2f} 倍" for lat in LATS])
    claim(lad["+gshare", "list", 1]["cpi"] < 1.45 and lad["+D-cache", "list", 1]["cpi"] > 2.15, "latency 1 时链表加了 D-cache 反而慢")
    x = core("linux")
    claim(76 < 1000 * x["dc_miss"] / x["instructions"] < 80 and 21 < x["why"]["data"] / x["dc_miss"] < 22 and 0.65 < x["dc_writeback"] / x["dc_miss"] < 0.7 and 1.67 < x["why"]["data"] / x["instructions"] < 1.69 and x["why"]["data"] > 1.2 * x["why"]["fetch"], "启动 Linux 的读写")
    return table(["比上一步快几倍（12 个程序的几何平均）", *[f"latency {lat}" for lat in LATS]], rows, ".rrr")


@gen("cache2_matmul")
def matmul(pg, pos, kw, cap):
    data = {(r["program"], r["shape"]): r for r in core("dcache")}
    sizes, orders = (1, 2, 4, 8, 16), (("matmul", "i j k"), ("matmul_ikj", "i k j"), ("matmul_blk", "分块"))
    k = {(p, s): data[p, f"{s} KiB 2 路 16B"] for p, _ in orders for s in sizes}
    claim(k["matmul_blk", 2]["cycles"] < k["matmul_ikj", 2]["cycles"] < 0.55 * k["matmul", 2]["cycles"] and k["matmul_ikj", 4]["cycles"] < k["matmul_blk", 4]["cycles"], "2 KB 时分块最快，4 KB 时 ikj 最快")
    charts = [chart.line_chart([(zh, [k[p, s]["cycles"] / 1000 for s in sizes]) for p, zh in orders], [f"{s} KB" for s in sizes], title="算完一共要几千个周期", xlabel="D-cache 的容量", pw=600, h=280)]
    rows = [[f"{zh}，{s} KB", f"{k[p, s]['instructions']:,}", f"{k[p, s]['dc_miss']:,}", f"{k[p, s]['cycles']:,}"] for p, zh in orders for s in sizes]
    return chart_figure(pg, charts, cap, ["32 × 32 的矩阵乘法", "指令", "miss", "周期"], rows, ident="cache2_matmul", src=CORE)


@gen("cache2_combine")
def combine(pg, pos, kw, cap):
    rows = []
    for p in ("copy", "dhrystone", "sort", "matmul_ikj"):
        out = run(f"make -s combine P={p} SOL=1", LAB).out
        m = re.search(r"store +(\d+) 个；.*各送 (\d+)、(\d+)、(\d+)、(\d+) 次", out)
        if not m:
            raise GenError(out[-400:])
        rows.append([ZH[p], *[f"{int(x):,}" for x in m.groups()]])
    return table(["写总线几次", "不合并", "1 项", "2 项", "4 项", "8 项"], rows, ".rrrrr")
