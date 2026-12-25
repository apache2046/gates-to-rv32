"""《分支预测》一章的生成器。时空图和“正文里写的数要和量到的一致”这两样，用的是 gens/mext.py 里的。"""
from __future__ import annotations

import json
import re
import shlex
from html import escape

import chart
import markup
from genlib import GenError, chart_figure, gen, table

from env import ROOT

from gens.mext import CORE, VIEW, ask, draw_view, said

HERE = "labs/bpred"
TRACE = [f"{HERE}/brtrace.py", "tools/rvsim.py", "iss/*.cpp", "iss/*.h", "cpu/bench/*", "cpu/bench/runtime/*", "cpu/bench/kernels/*"]
RTL = [f"{HERE}/rtl.py", f"{HERE}/front.py", *TRACE, "labs/mext/sysview.py", *CORE]


def measured():
    rows = ask("python3 -B rtl.py --json", RTL, HERE)
    return {(r["name"], r["kind"]): r for r in rows}, list(dict.fromkeys(r["name"] for r in rows))


def cpi(r) -> float:
    return r["cycles"] / r["instructions"]


@gen("bpred_debt")
def bpred_debt(pg, pos, kw, cap):
    """不猜的时候，CPI 花在哪里。coremark=1.49 lost=0.41：正文里写的 coremark 的 CPI，和其中赔给改向的部分"""
    got, names = measured()
    rows = {n: got[(n, 0)] for n in names if n != "divide"}
    said(kw, "coremark", f"{cpi(rows['coremark']):.2f}")
    said(kw, "lost", f"{rows['coremark']['why']['branch'] / rows['coremark']['instructions']:.2f}")
    bars, tab = [], []
    for n, r in rows.items():
        k = r["instructions"]
        lost = r["why"]["branch"] / k
        bars.append((n, [1.0, lost, cpi(r) - 1 - lost]))
        tab.append([escape(n), f"{k:,}", f"{r['branch_wrong'] + r['jump_wrong'] + r['ret_wrong']:,}", f"{lost:.2f}", f"{cpi(r):.2f}"])
    svg = chart.stack_hbar(bars, ["执行指令", "改向以后重新取指", "别的等待"], title="不猜的时候，平均一条指令花几个周期", unit="", w=640, digits=2)
    return chart_figure(pg, [svg], cap, ["程序", "指令数", "改向几次", "改向赔掉的 CPI", "CPI"], tab, ident="bpred_debt")


@gen("bpred_bias")
def bpred_bias(pg, pos, kw, cap):
    """ends=64：两头两格（少于 10%、多于 90%）合起来占百分之几"""
    v = ask("python3 -B brtrace.py bias --json", TRACE, HERE)
    said(kw, "ends", round(v[0] + v[9]))
    names = [f"{10 * k}–{10 * k + 10}" for k in range(10)]
    svg = chart.col_chart(v, names, title="分支有多偏心：占全部执行次数的百分之几", xlabel="这条分支成立的比例（%）", unit="%", pw=560, h=240)
    return chart_figure(pg, [svg], cap, ["成立的比例", "占执行次数"], [[f"{n}%", f"{x:.1f}%"] for n, x in zip(names, v)], ident="bpred_bias")


@gen("bpred_context")
def bpred_context(pg, pos, kw, cap):
    name, k = kw["prog"], kw.get("k", "4")
    rows = [r for r in ask(f"python3 -B brtrace.py context {name} {k} --json", TRACE, HERE) if r[1] >= 20]
    sure = sum(n for _, n, t in rows if t in (0, n))
    said(kw, "sure", round(100 * sure / sum(n for _, n, _ in rows)))
    said(kw, "cases", len(rows))
    said(kw, "fixed", sum(t in (0, n) for _, n, t in rows))
    svg = chart.hbar_chart([(p, 100 * t / n) for p, n, t in rows], title=f"{name} 的那条分支：前面 {k} 次是这样，这一次跳的有百分之几", unit="%", w=560, vmax=100, label_w=66)
    return chart_figure(pg, [svg], cap, [f"前面 {k} 次", "执行", "其中跳了"], [[f"<code>{p}</code>", f"{n:,}", f"{100 * t / n:.1f}%"] for p, n, t in rows], ident="bpred_context")


@gen("bpred_heat")
def bpred_heat(pg, pos, kw, cap):
    """mean=36.0,64.0,…：正文里写的六个平均数"""
    rows = ask("python3 -B predict.py --json", [f"{HERE}/predict.py", *TRACE], HERE)
    kinds = list(rows[0]["wrong"])
    right = [[100 - 100 * r["wrong"][k] / r["branches"] for k in kinds] for r in rows]
    mean = [sum(col) / len(rows) for col in zip(*right)]
    said(kw, "mean", ",".join(f"{m:.1f}" for m in mean))
    names = ["总猜不跳", "总猜跳", "静态", "一位", "两位", "gshare"]
    svg = chart.heat([r["name"] for r in rows] + ["平均"], names, right + [mean], title="条件分支猜对的百分比", cw=78, vmax=100)
    tab = [[escape(r["name"]), f"{r['branches']:,}", *(f"{1000 * r['wrong'][k] / r['insns']:.1f}" for k in kinds)] for r in rows]
    return chart_figure(pg, [svg], cap, ["程序（右边是 MPKI）", "分支次数", *names], tab, ident="bpred_heat")


@gen("bpred_sizes")
def bpred_sizes(pg, pos, kw, cap):
    d = ask("python3 -B predict.py --sizes --programs coremark --json", [f"{HERE}/predict.py", *TRACE], HERE)
    for k in ("twobit", "gshare"):                                # twobit="4:31.5 256:13.9"
        for item in kw.get(k, "").split():
            s, v = item.split(":")
            said({s: v}, s, f"{d[k][d['sizes'].index(int(s))]:.1f}")
    xs = [f"{s // 1024}K" if s >= 1024 else str(s) for s in d["sizes"]]
    svg = chart.line_chart([("两位计数器", d["twobit"]), ("gshare", d["gshare"])], xs, title="coremark：每千条指令猜错几次分支", xlabel="表里有几个计数器", pw=440, h=270)
    return chart_figure(pg, [svg], cap, ["计数器", "两位计数器：MPKI", "gshare：MPKI"], [[f"{s:,}", f"{a:.1f}", f"{b:.1f}"] for s, a, b in zip(d["sizes"], d["twobit"], d["gshare"])], ident="bpred_sizes")


@gen("bpred_tables")
def bpred_tables(pg, pos, kw, cap):
    """@gen bpred_tables btb coremark dhrystone  或  stack fib dhrystone"""
    what, names = pos[0], pos[1:]
    data = [ask(f"python3 -B front.py {what} {n} --json", [f"{HERE}/front.py", *TRACE], HERE) for n in names]
    total = [[1000 * sum(w for _, w in r.values()) / d["insns"] for r in d["runs"]] for d in data]
    ends = " ".join(f"{t[0]:.1f}→{t[-1]:.1f}" for t in total)
    said(kw, "ends", ends.replace(" ", ","))
    xs = [str(s) for s in data[0]["sizes"]]
    word = "BTB 有几项" if what == "btb" else "返回地址栈有几项"
    svg = chart.line_chart([(d["name"], t) for d, t in zip(data, total)], xs, title="每千条指令猜错几次（分支、跳转、返回合在一起）", xlabel=word, pw=400, h=260)
    tab = [[s, *(f"{t[i]:.1f}" for t in total)] for i, s in enumerate(xs)]
    return chart_figure(pg, [svg], cap, [word, *(f"{d['name']}：MPKI" for d in data)], tab, ident=f"bpred_{what}")


@gen("bpred_worth")
def bpred_worth(pg, pos, kw, cap):
    got, names = measured()
    show = [n for n in names if n != "divide"]
    series = ["不猜", "静态", "BTB + 两位计数器", "再加历史和返回栈"]
    svg = chart.group_col(show, [(s, [cpi(got[(n, k)]) for n in show]) for k, s in enumerate(series)], title="core_sys 实测的 CPI", pw=680, h=280, digits=2, ref=(1.0, "一条一个周期"))
    tab = []
    for n in names:
        row = [escape(n)]
        for k in range(4):
            r = got[(n, k)]
            row.append(f"{1000 * (r['branch_wrong'] + r['jump_wrong'] + r['ret_wrong']) / r['instructions']:.1f} · {cpi(r):.3f}")
        tab.append(row)
    said(kw, "fastest", f"{max(got[(n, 0)]['cycles'] / got[(n, 3)]['cycles'] for n in names):.2f}")
    return chart_figure(pg, [svg], cap, ["程序", *(f"{s}：MPKI · CPI" for s in series)], tab, ident="bpred_worth")


@gen("bpred_full")
def bpred_full(pg, pos, kw, cap):
    """整颗核都打开、十二个程序的平均：读 cpu/sys/results/bpred.json（cpu/sys/flow.py 量出来的）。cpi= mpki= 按 BTB 256、gshare 1024、gshare 4096 的次序写"""
    rows = json.loads((ROOT / "cpu/sys/results/bpred.json").read_text(encoding="utf-8"))
    kinds = list(dict.fromkeys(r["kind"] for r in rows))
    out = {}
    for k in kinds:
        mine = [r for r in rows if r["kind"] == k]
        bad = [1000 * (r["branch_wrong"] + r["jump_wrong"] + r["ret_wrong"]) / r["instructions"] for r in mine]
        out[k] = (len(mine), sum(bad) / len(mine), sum(r["cpi"] for r in mine) / len(mine))
    if {v[0] for v in out.values()} != {12} or {r["lat"] for r in rows} != {10}:
        raise GenError(f"正文说是十二个程序、latency 10：{out}")
    pick = ("BTB 256", "gshare 1024", "gshare 4096")
    said(kw, "mpki", ",".join(f"{out[k][1]:.1f}" for k in pick))
    said(kw, "cpi", ",".join(f"{out[k][2]:.2f}" for k in pick))
    div = {r["kind"]: 1000 * (r["branch_wrong"] + r["jump_wrong"] + r["ret_wrong"]) / r["instructions"] for r in rows if r["program"] == "divide"}
    said(kw, "divide", f"{div['gshare 1024']:.1f},{div['gshare 4096']:.1f}")
    names = {"不预测": "不猜", "静态": "静态"}
    tab = [[names.get(k) or (f"BTB {k.split()[1]} 项 + 两位计数器" if k.startswith("BTB") else f"gshare，{k.split()[1]} 个计数器"), f"{m:.1f}", f"{c:.2f}"] for k, (_, m, c) in out.items()]
    return table(["预测器", "平均 MPKI", "平均 CPI"], tab, ".rr")


@gen("bpred_view")
def bpred_view(pg, pos, kw, cap):
    config = kw.get("config", "ideal")
    d = ask(f"python3 -B sysview.py ../bpred/prog/{kw['prog']}.s --config {config} --n {kw.get('n', '16')} --json --at {kw['at']}", [f"{HERE}/prog/{kw['prog']}.s", *VIEW])
    f = draw_view(d, skip=tuple(s.replace("_", " ") for s in kw.get("skip", "").split(";") if s), label_w=float(kw.get("label", 178)))
    for w in f.lint():
        pg.warns.append(f"时空图 {kw.get('id')}：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=kw.get("id"), src=f"core_sys 仿真 · make view-{kw['prog']} C={shlex.quote(config)} AT={kw['at']} T={kw.get('n', '16')}")


IDEAL = "off_fastmul,IC_BYTES=16384,DC_BYTES=16384"                   # 量 CPI 用的 ideal 就是它，见 labs/mext/sysview.py


@gen("bpred_cost")
def bpred_cost(pg, pos, kw, cap):
    """四种预测器在 ECP5 上各要多少资源，表里一共存多少位（按 RTL 里写的宽度算），coremark 每秒跑多少条指令（频率 ÷ CPI，两样来自同一颗核）。
    正文里写的数：static= table= full= 查找表多百分之几，ram= 多几块块 RAM，entry= BTB 一项几位，btb= pht= 两张表各多少位，mhz= 四种的频率，rate= 四种每秒百万条指令，small= 没有 cache 的核上，不猜和 gshare 的频率"""
    if f'"ideal": "{IDEAL}"' not in (ROOT / "labs/mext/sysview.py").read_text(encoding="utf-8"):
        raise GenError("量 CPI 的和量频率的不再是同一颗核")
    got = ask(f"python3 -B fpga.py --core {' '.join(f'{IDEAL},BPRED={k}' for k in range(4))} --seeds 7 --json", ["labs/mext/fpga.py", "cpu/sys/rtl", "cpu/sys/tb/synth_sys.sv", "cpu/sys/flow.py"], "labs/mext")
    runs, _ = measured()
    pkg, src = ((ROOT / f"cpu/sys/rtl/{f}.sv").read_text(encoding="utf-8") for f in ("sys_pkg", "bpred"))
    hist, ras = (int(re.search(rf"localparam int {n}\s*=\s*(\d+);", pkg)[1]) for n in ("HIST_W", "RAS_W"))
    if any(s not in src for s in ("TW = 30 - BI;", ".WIDTH(TW + 35)", ".DEPTH(PHT_ENTRIES), .WIDTH(2)", "BTB_ENTRIES = 256,", "PHT_ENTRIES = 1024", "logic [31:1]   stack [2**RW];")):
        raise GenError("bpred.sv 里表的宽度变了，这里算的位数也要改")
    entry = 30 - 8 + 35                                                # tag 22，目标 31，有效 1，前半还是后半 1，类别 2
    btb, pht = 256 * entry, 1024 * 2
    more = [round(100 * (r["LUT"] / got[0]["LUT"] - 1)) for r in got]
    rate = [r["mhz"] / cpi(runs[("coremark", k)]) for k, r in enumerate(got)]
    speed = [r["mhz"] for r in got]
    if max(speed) / min(speed) >= min(r["all"][-1] / r["all"][0] for r in got):
        raise GenError(f"正文说四种的频率之差比换一个布线种子的差别还小：{[r['all'] for r in got]}")
    little = ask(f"python3 -B fpga.py --core off_fastmul {' '.join(f'off_fastmul,BPRED={k}' for k in (1, 2, 3))} --seeds 3 --json", ["labs/mext/fpga.py", "cpu/sys/rtl", "cpu/sys/tb/synth_sys.sv", "cpu/sys/flow.py"], "labs/mext")
    said(kw, "small", f"{little[0]['mhz']:.0f},{little[3]['mhz']:.0f}")
    for key, value in (("static", more[1]), ("table", more[2]), ("full", more[3]), ("ram", got[3]["BRAM"] - got[0]["BRAM"]), ("entry", entry), ("btb", f"{btb:,}"), ("pht", f"{pht:,}"),
                       ("mhz", ",".join(f"{r['mhz']:.0f}" for r in got)), ("rate", ",".join(f"{v:.0f}" for v in rate))):
        said(kw, key, value)
    bits = ["—", "—", f"{btb + pht:,}", f"{btb + pht + hist + 31 * 2 ** ras:,}"]
    rows = [[n, bits[k], f"{r['LUT']:,}" + (f"（{more[k]:+d}%）" if k else ""), str(r["BRAM"]), f"{r['mhz']:.0f}（{r['all'][0]:.0f} – {r['all'][-1]:.0f}）", f"{100 * rate[k]:,.0f}"]
            for k, (n, r) in enumerate(zip(("不猜", "静态", "BTB + 两位计数器", "再加历史和返回栈"), got))]
    return table(["预测器", "表里存多少位", "ECP5 查找表", "块 RAM", "最高频率 MHz（7 个种子）", "<code>coremark</code> 每秒多少万条"], rows, "." + "r" * 5)
