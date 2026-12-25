"""《乱序执行》（ooo）按实测数据画的图和表。数据全部来自 cpu/ooo 的 make 目标：仿真和综合。

claim、measured、matrix_table 和双发射那一章共用：正文写了什么数，就在 must= 里再写一遍，和实测对不上，构建就报错。
"""
from __future__ import annotations

import json

import chart
import markup
from figlib import Fig, tw
from genlib import chart_figure, data_block, gen, run, table
from gens.dual import claim, drawn, geomean, matrix_table, measured, short
from gens.dual import spacetime as dual_chart

LAB = "cpu/ooo"
CORE = [f"{LAB}/*.sv", f"{LAB}/tb/*.sv", f"{LAB}/tb/*.cpp", "cpu/dual/*.sv", "cpu/dual/tb/sim_main.cpp"]
BENCH = CORE + [f"{LAB}/measure.py", f"{LAB}/view.py", f"{LAB}/prog/*.s", "cpu/dual/tb/machine.sv", "cpu/dual/measure.py"] + [f"cpu/bench/{x}" for x in ("build.py", "kernels", "coremark", "dhrystone", "runtime")]


# ─────────────────────────── 时空图 ───────────────────────────
def spacetime(rows: list[dict], t0: int, t1: int, zero: int = 0, notes: dict[int, str] | None = None, width: int = 860, cut: tuple[int, int] | None = None) -> Fig:
    """rows 是 view.py --json 的 rows。zero：图上的第 1 个周期是仿真的第几个。notes：{pc: 右边写的话}。cut：第几到第几个周期省略不画。"""
    notes = notes or {}
    lab_w = 46 + max(max(tw(short(r["text"]), 12, True) for r in rows) * 1.02, 96)
    note_w = max([tw(s, 12) for r in rows if (s := notes.get(r["pc"]))] + [0]) + (14 if notes else 0)
    c0, c1 = cut or (t1 + 1, t1)
    gap, hidden = (44 if cut else 0), c1 - c0 + 1
    n = t1 - t0 + 1 - hidden
    cw, rh = min(50.0, (width - 8 - lab_w - note_w - gap) / n), 28
    right = lab_w + cw * n + gap
    f = Fig(round(right + note_w + 8), 34 + rh * len(rows) + 6)

    def X(t: int) -> float:                                                                 # 第 t 个周期的左边
        if t < c0:
            return lab_w + (t - t0) * cw
        return lab_w + (t - t0 - hidden) * cw + gap if t > c1 else lab_w + (c0 - t0) * cw + gap * (t - c0) / hidden
    hole = lab_w + (c0 - t0) * cw + gap / 2                                                 # 口子的正中
    f.text(lab_w - 10, 12, "时钟周期", 11.5, "f-dim", anchor="end")
    step = 1 if cw >= 17 else 2 if cw >= 11 else 5
    for t in range(t0, t1 + 1):
        if c0 <= t <= c1:
            continue
        if (t - zero) % step == 0:
            f.text(X(t) + cw / 2, 12, str(t - zero), 12, "f-ink2", mono=True, weight=600)
        f.line(X(t), 24, X(t), 32 + rh * len(rows), role="io", width=.6)

    def bar(a: int, b: int, y: float, role: str, name: str, dead: bool) -> None:          # 从第 a 到第 b 个周期（含）的一条
        a, b = max(a, t0), min(b, t1)
        if a > b or c0 <= a and b <= c1:
            return
        x0, x1 = X(a) + 1.2, X(b + 1) - 1.2
        f.rect(x0, y, x1 - x0, rh - 6, f"f-{role}", 5, 'stroke-width="1.4"' + (' opacity=".5"' if dead else ""))
        if cut and x0 < hole < x1:                                                         # 名字写在口子两边宽的那一段里
            x0, x1 = (x0, hole - 9) if hole - x0 > x1 - hole else (hole + 9, x1)
        if name and tw(name, 11, True) <= x1 - x0 - .6:
            f.text((x0 + x1) / 2, y + (rh - 6) / 2, name, 11, f"t-{role}", mono=name.isascii(), weight=700)

    def line(a: int, b: int, y: float, cls: str, dash: str) -> None:                        # 等待
        a, b = max(a, t0), min(b, t1)
        if a <= b:
            f.raw(f'<path d="M{X(a) + 3:g},{y + 11:g} H{X(b + 1) - 3:g}" class="b-none {cls}" stroke-width="1.8" stroke-dasharray="{dash}"/>')
    for k, r in enumerate(rows):
        y, dead, end = 30 + k * rh, bool(r["dead"]), r["r"] or r["dead"]
        f.text(4, y + 11, f"{r['pc'] & 0xfff:02x}", 11, "f-dim", anchor="start", mono=True)
        f.text(40, y + 11, short(r["text"]), 12, "f-dim" if dead else "f-ink", anchor="start", mono=short(r["text"]).isascii(), weight=600)
        if not dead or r["f"] < r["d"]:
            bar(r["f"], r["f"], y, "io", "IF", dead)
            line(r["f"] + 1, r["d"] - 1, y, "s-dim", "2 5")
        bar(r["d"], r["d"], y, "ctl", "DI", dead)
        line(r["d"] + 1, (r["x"] or end) - 1, y, "s-gold", "5 4")
        if r["x"]:
            m, taken = max(r["m"], 0), r["m"] < 0                                         # 从第几个周期起在读存储器；值是从队列里拿的
            done = r["c"] or end - 1
            last = (m or done + 1) - 1                                                     # EX 到哪个周期为止
            if r["insn"] & 0x7F in (0x03, 0x23):                                           # 访存：算地址只要一个周期，后面是在队列里等
                line(r["x"] + 1, last - taken, y, "s-gold", "5 4")
                last = r["x"]
            bar(r["x"], last, y, "comb", "EX", dead)
            if m:
                bar(m, done, y, "mem", "MEM", dead)
            if taken:
                bar(done, done, y, "gold", "FW", dead)
            line(done + 1, end - 1, y, "s-dim", "none")
        if r["r"]:
            bar(r["r"], r["r"], y, "hot" if r["trap"] else "seq", "CM", dead)
        elif t0 <= r["dead"] <= t1:
            x, m = X(r["dead"]) + cw / 2, y + (rh - 6) / 2
            f.raw(f'<path d="M{x - 6:g},{m - 6:g} L{x + 6:g},{m + 6:g} M{x + 6:g},{m - 6:g} L{x - 6:g},{m + 6:g}" class="b-none s-hot" stroke-width="2.2"/>')
        if r["pc"] in notes:
            f.text(right + 10, y + 11, notes[r["pc"]], 12, "f-ink2", anchor="start", weight=600)
    if cut:                                                                                 # 一道波浪形的口子：中间的周期没有画
        top, bot = 24, 32 + rh * len(rows)
        wave = "".join(f" q{4 if i % 2 else -4},5 0,10" for i in range(round((bot - top) / 10)))
        f.raw(f'<rect x="{hole - 6:g}" y="{top}" width="12" height="{bot - top}" fill="var(--fig-bg)"/>')
        for dx in (-6, 6):
            f.raw(f'<path d="M{hole + dx:g},{top}{wave}" class="b-none s-dim" stroke-width="1.2"/>')
        f.text(hole, 12, "…", 13, "f-dim")
    return f


@gen("ooo_view")
def ooo_view(pg, pos, kw, cap):
    """@gen ooo_view prog=wrong plus="+lat=8" flags="WIDTH=1" t0=1 t1=30 zero=0 cut=12-38 from=1c rows=12 notes="1c:说明" （from、notes 里的 pc 是十六进制）"""
    prog, flags = kw["prog"], (f" {kw['flags']}" if "flags" in kw else "") + (f" 'PLUS={kw['plus']}'" if "plus" in kw else "")
    d = json.loads(run(f"make -s pipe-{prog} VIEW=--json{flags}", LAB).out.strip().split("\n")[-1])
    t0, t1, zero = int(kw.get("t0", 1)), int(kw["t1"]), int(kw.get("zero", 0))
    rows = [r for r in d["rows"] if r["d"] and r["d"] <= t1 and (r["r"] or r["dead"]) >= t0]
    if "from" in kw:
        rows = rows[next(k for k, r in enumerate(rows) if r["pc"] == int(kw["from"], 16) and r["d"] >= t0):]
    rows = rows[:int(kw["rows"])] if "rows" in kw else rows
    notes = {int(k, 16): v for k, _, v in (x.partition(":") for x in filter(None, kw.get("notes", "").split(";")))}
    cut = tuple(map(int, kw["cut"].split("-"))) if "cut" in kw else None
    return drawn(pg, spacetime(rows, t0, t1, zero, notes, cut=cut), "ooo_view", cap, kw.get("id", f"view_{prog}"), f"make pipe-{prog}{flags}")


@gen("ooo_dual")
def ooo_dual(pg, pos, kw, cap):
    """双发射的核跑 cpu/ooo/prog 里的程序：prog=gather plus="+lat=6" t0=62 t1=84 from=18 rows=9 notes=…"""
    prog, flags, zero = kw["prog"], f" 'PLUS={kw['plus']}'" if "plus" in kw else "", int(kw.get("zero", 0))
    d = json.loads(run(f"make -s dualpipe-{prog} VIEW=--json{flags}", LAB).out.strip().split("\n")[-1])
    t0, t1 = int(kw["t0"]), int(kw["t1"])
    for r in d["rows"]:                                  # 换成从 zero 数起；0 的意思是“没有到过”，正好落在 0 上的挪开一格
        r |= {k: (r[k] - zero or -1) if r[k] else 0 for k in ("f", "d", "x", "m", "w", "dead")}
    rows = [r for r in d["rows"] if r["d"] and t0 <= r["d"] <= t1]
    rows = rows[next(k for k, r in enumerate(rows) if r["pc"] == int(kw["from"], 16)):][:int(kw["rows"])]
    notes = {int(k, 16): v for k, _, v in (x.partition(":") for x in filter(None, kw.get("notes", "").split(";")))}
    return drawn(pg, dual_chart(rows, t0, t1, notes), "ooo_dual", cap, kw.get("id", f"dual_{prog}"), f"make dualpipe-{prog}{flags}")


# ─────────────────────────── 手算的例子 ───────────────────────────
@gen("ooo_steps")
def ooo_steps(pg, pos, kw, cap):
    """一个周期一行：这个周期发生了什么。"""
    d = measured("python3 -B labdata.py hand", CORE + [f"{LAB}/labdata.py", f"{LAB}/view.py", f"{LAB}/prog/tomasulo.s"], cwd=LAB)
    claim(kw, {"total": str(d["total"]), "single": str(d["single"])} | {f"{x['no']}.{c}": str(t) for x in d["insns"] for c, t in zip("dxcr", x["t"])})
    rows = [[str(c["t"]), "<br>".join(markup.inline(e[2], pg) for e in c["ev"]) or "大家都在等"] for c in d["cycles"]]
    return table(["周期", "这个周期里发生的事"], rows, align="r.") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


@gen("ooo_hand")
def ooo_hand(pg, pos, kw, cap):
    """六条指令的四个时刻。must="1.x=2;3.r=11"：第几条、哪一列（d x c r）、第几个周期。"""
    d = measured("python3 -B labdata.py hand", CORE + [f"{LAB}/labdata.py", f"{LAB}/view.py", f"{LAB}/prog/tomasulo.s"], cwd=LAB)
    claim(kw, {f"{x['no']}.{c}": str(t) for x in d["insns"] for c, t in zip("dxcr", x["t"])})
    rows = [[f"#{x['no']}", f"<code>{x['text']}</code>", *map(str, x["t"])] for x in d["insns"]]
    return table(["", "指令", "派遣", "开始算", "结果上总线", "提交"], rows, align="..rrrr") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


@gen("ooo_data")
def ooo_data(pg, pos, kw, cap):
    """两个部件要的数据，放进页面里。"""
    deps = CORE + [f"{LAB}/labdata.py", f"{LAB}/view.py", f"{LAB}/prog/*.s", "cpu/dual/tb/machine.sv", "cpu/dual/tb/pipelog.sv", "cpu/dual/pipeview.py"]
    return data_block("ooo-hand", measured("python3 -B labdata.py hand", CORE + [f"{LAB}/labdata.py", f"{LAB}/view.py", f"{LAB}/prog/tomasulo.s"], cwd=LAB)) \
        + data_block("ooo-lab", measured("python3 -B labdata.py lab", deps, cwd=LAB))


# ─────────────────────────── 实测 ───────────────────────────
SHOWN = {"gather": "gather：一圈和一圈没有关系", "chase": "chase：每一步都等上一步", "copy4": "copy4：一圈抄四个字"}


@gen("ooo_latency")
def ooo_latency(pg, pos, kw, cap):
    d = measured("make -s latency MEASUREFLAGS=--json", BENCH, cwd=LAB)
    ids = ("dual", "ooo16", "ooo64")
    got = {f"{n}.{c}.{t}": f"{v:.1f}" for n, rows in d["rows"].items() for c, xs in zip(ids, rows) for t, v in zip(d["latency"], xs)}
    got |= {f"{n}.{c}.x{t}": f"{rows[0][k] / rows[i][k]:.1f}" for n, rows in d["rows"].items() for i, c in enumerate(ids) for k, t in enumerate(d["latency"])}
    claim(kw, got)
    show = kw.get("show", "gather,chase").split(",")
    charts = [chart.line_chart(list(zip([c.replace(" 项", "") for c in d["cores"]], d["rows"][n])), [str(t) for t in d["latency"]], title=SHOWN[n], xlabel="取数的回信晚几个周期", unit="", pw=212, h=290) for n in show]
    rows = [[f"<code>{n}</code>", z] + [f"{v:.1f}" for v in xs] for n in d["rows"] for z, xs in zip(d["cores"], d["rows"][n])]
    return chart_figure(pg, charts, cap, ["每圈几个周期", ""] + [f"晚 {t}" for t in d["latency"]], rows, ident="ooo_latency", src="make latency")


def overlapping(flags: str) -> int:
    """gather 最多有几条取数同时在外面等回信。"""
    rows = [r for r in json.loads(run(f"make -s pipe-gather VIEW=--json PLUS=+lat=20{flags}", LAB).out.strip().split("\n")[-1])["rows"] if r["m"] > 0]
    return max(sum(r["m"] <= t < r["c"] for r in rows) for t in range(max(r["c"] for r in rows)))


@gen("ooo_window")
def ooo_window(pg, pos, kw, cap):
    d = measured("make -s window MEASUREFLAGS=--json", BENCH, cwd=LAB)
    claim(kw, {f"{n}.{r}": f"{v:.2f}" for n, xs in d["rows"].items() for r, v in zip(d["rob"], xs)} | {f"{n}.{k}": f"{v:.2f}" for n, xs in d["one"].items() for k, v in zip(("inorder1", "ooo1"), xs)} | {f"copy4.q{q}": f"{v:.1f}" for q, v in zip((8, 16), d["queue"])}
          | {"gather.out16": str(overlapping("")), "gather.out64": str(overlapping(" ROB=64 RS=32 LSQ=16"))})
    show = kw.get("show", "gather,copy4,matmul,coremark,chase").split(",")
    rows = [[f"<code>{n}</code>"] + [f"{v:.2f}" for v in xs + d["one"][n]] for n, xs in d["rows"].items()]
    return chart_figure(pg, [chart.line_chart([(n, d["rows"][n]) for n in show], [str(r) for r in d["rob"]], title="IPC 随 ROB 的大小怎样变", xlabel="ROB 有几项（别的队列跟着一起变）", unit="", pw=540, h=300)], cap,
                        ["IPC"] + [f"ROB {r}" for r in d["rob"]] + ["按序，一次一条", "乱序，一次一条"], rows, ident="ooo_window", src="make window")


@gen("ooo_race")
def ooo_race(pg, pos, kw, cap):
    d = measured("make -s race MEASUREFLAGS=--json", BENCH, cwd=LAB)
    names, R = d["names"], d["rows"]
    got = {f"{n}.{k}": f"{R[n]['dual' + k]['cycles'] / R[n]['ooo' + k]['cycles']:.2f}" for n in names for k in ("", "_miss")}
    got = {k.rstrip("."): v for k, v in got.items()} | {"mean": f"{geomean([R[n]['dual']['cycles'] / R[n]['ooo']['cycles'] for n in names]):.2f}", "mean_miss": f"{geomean([R[n]['dual_miss']['cycles'] / R[n]['ooo_miss']['cycles'] for n in names]):.2f}"}
    got |= {f"{n}.squashed": f"{100 * R[n]['ooo']['squashed'] / (R[n]['ooo']['squashed'] + R[n]['ooo']['insns']):.0f}" for n in names} | {f"cm.{k}": f"{2e6 / R['coremark'][k]['cycles']:.2f}" for k in ("dual", "ooo")}               # 跑两圈
    claim(kw, got)

    def ipc(n: str, k: str) -> float:
        return R[n][k]["insns"] / R[n][k]["cycles"]
    rows = [[f"<code>{n}</code>", f"{R[n]['dual']['cycles']:,}", f"{R[n]['ooo']['cycles']:,}", f"{got[n]} 倍", f"{R[n]['dual_miss']['cycles']:,}", f"{R[n]['ooo_miss']['cycles']:,}", f"{got[n + '._miss']} 倍"] for n in names]
    return chart_figure(pg, [chart.group_col(names, [("双发射，按序", [ipc(n, "dual") for n in names]), ("乱序，ROB 16 项", [ipc(n, "ooo") for n in names])], title="每个周期完成几条指令（存储器一个周期就给数据）", pw=790, h=290, digits=2)], cap,
                        ["程序", "双发射", "乱序", "乱序是双发射的", "miss 等 20：双发射", "乱序", "乱序是双发射的"], rows, ident="ooo_race", src="make race")


@gen("ooo_misses")
def ooo_misses(pg, pos, kw, cap):
    """只列会 miss 的程序：速度是双发射的几倍。names= 正文说是哪几个。"""
    d = measured("make -s misses MEASUREFLAGS=--json", BENCH, cwd=LAB)
    names = [n for n in d["names"] if d["extra"][n] > 0.01]
    got = {"names": ",".join(sorted(names)), "rest": f"{100 * max(v for n, v in d['extra'].items() if n not in names):.1f}"}
    got |= {f"{n}.{k}": f"{d['rows'][n][0] / d['rows'][n][i]:.2f}" for n in names for i, k in ((1, "16"), (2, "64"), (3, "64md"))} | {f"{n}.rs{k}": f"{d['rs'][n][i]:.1f}" for n in names for i, k in ((1, "16"), (2, "64"), (3, "64md"))}
    claim(kw, got)
    rows = [[f"<code>{n}</code>", f"{d['rows'][n][0]:,}"] + [f"{x:,}　{d['rows'][n][0] / x:.2f} 倍" for x in d["rows"][n][1:]] for n in names]
    return table(["周期数"] + d["cores"], rows, align=".rrrr") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


@gen("ooo_recover")
def ooo_recover(pg, pos, kw, cap):
    d = measured("make -s recover MEASUREFLAGS=--json", BENCH, cwd=LAB)
    got, rows = {}, []
    for n in d["names"]:
        xs = d["rows"][n]
        mean = sum(xs) / len(xs)
        got[n] = f"{mean:.1f}"
        rows.append([f"<code>{n}</code>", f"{len(xs):,}", f"{mean:.1f}", f"{mean + 2:.1f}", "2"])
    claim(kw, got)
    return table(["", "看了几条猜错的分支", "从算出方向到提交", "到对的指令派遣", "双发射：到对的指令离开 ID 段"], rows, align=".rrrr") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


GROUPS = [("提交了", ("ok",)), ("派遣以后作废了", ("squashed",)), ("取指跟不上", ("refill", "fetch")), ("队列满了", ("rob", "rs", "lsq")), ("必须单独走", ("drain", "alone", "late"))]


HEADS = {"late": "等操作数", "refill": "等对的取来", "fetch": "取来的不够", "rob": "ROB 满", "rs": "station 满", "lsq": "访存队列满"}


@gen("ooo_why")
def ooo_why(pg, pos, kw, cap):
    d = measured("make -s why MEASUREFLAGS=--json", BENCH, cwd=LAB)
    names, W = d["names"], ["ok", "squashed"] + [k for k, _ in d["whys"]]
    pct = {n: {k: 100 * d["rows"][n][k] / d["rows"][n]["slots"] for k in W} for n in names}
    claim(kw, {f"{n}.{k}": f"{v:.1f}" for n in names for k, v in pct[n].items()})
    bars = [(n, [sum(pct[n].get(k, 0.0) for k in ks) for _, ks in GROUPS]) for n in names]
    show = [k for k in W if k not in ("drain", "alone")]                                    # 这两样几乎是 0，合成一列
    rows = [[f"<code>{n}</code>"] + [f"{pct[n][k]:.1f}" for k in show] + [f"{sum(pct[n].get(k, 0.0) for k in ('drain', 'alone')):.1f}"] for n in names]
    return chart_figure(pg, [chart.stack_hbar(bars, [z for z, _ in GROUPS], title="每个程序的派遣机会用在了哪里（每个周期两次，占全部的百分比）", unit=" %", w=850, digits=0, vmax=100)], cap,
                        ["程序（单位 %）", "提交了", "后来作废"] + [HEADS[k] for k in show[2:]] + ["单独走"], rows, ident="ooo_why", src="make why")


COST = CORE + [f"{LAB}/cost.py", f"{LAB}/fpga/depth_top.sv", f"{LAB}/fpga/fpga.py", "cpu/dual/cost.py", "cpu/dual/tb/fpga.py", "cpu/dual/tb/depth_top.sv"]


@gen("ooo_fpga")
def ooo_fpga(pg, pos, kw, cap):
    """两颗核放进同一块 FPGA：大小、频率，再乘上十个程序的平均 IPC。"""
    d = measured("make -s cost COSTFLAGS=--json", COST, cwd=LAB)["fpga"]
    race = measured("make -s race MEASUREFLAGS=--json", BENCH, cwd=LAB)
    gain = geomean([race["rows"][n]["dual"]["cycles"] / race["rows"][n]["ooo"]["cycles"] for n in race["names"]])
    a, b = d["dual"], d["ooo"]
    clock = b["mhz"] / a["mhz"]
    claim(kw, {f"{k}{i}": f"{x[k]:.1f}" if k == "mhz" else str(x[k]) for i, x in ((1, a), (2, b)) for k in ("lut", "ff", "mhz")}
          | {"lutx": f"{b['lut'] / a['lut']:.1f}", "ffx": f"{b['ff'] / a['ff']:.1f}", "clock": f"{clock:.2f}", "gain": f"{gain:.2f}", "net": f"{gain * clock:.2f}",
             "ns": f"{b['paths'][1]['ns']:.0f}", "pick": "、".join(f"{100 * p['pick'] / p['ns']:.0f}" for p in b["paths"])})
    rows = [[zh, f"{x['lut']:,}", f"{x['ff']:,}", f"{x['mhz']:.1f} MHz", g, n] for zh, x, g, n in (("双发射，按序", a, "1", "1"), ("乱序，ROB 16 项", b, f"{gain:.2f}", f"{gain * clock:.2f}"))]
    return table(["放进 ECP5-85", "查找表", "触发器", "最高频率", "平均 IPC", "IPC × 频率"], rows, align=".rrrrr") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


@gen("ooo_size")
def ooo_size(pg, pos, kw, cap):
    """整颗核：双发射，和三种大小的乱序。chain.N：整数 station 单独综合，N 格，最长的路有几级门。"""
    d = measured("make -s cost COSTFLAGS=--json", COST, cwd=LAB)
    base = d["rows"][0]
    claim(kw, {f"{i}.t": str(r["t"]) for i, r in enumerate(d["rows"])} | {f"{i}.x": f"{r['t'] / base['t']:.1f}" for i, r in enumerate(d["rows"])}
          | {f"{i}.levels": str(r["levels"]) for i, r in enumerate(d["rows"])} | {f"chain.{r['n']}": str(r["levels"]) for r in d["chain"]})
    rows = [[r["name"], f"{r['t']:,}", f"{r['t'] / base['t']:.1f} 倍", f"{r['ff']:,}", str(r["levels"])] for r in d["rows"]]
    return table(["整颗核", "晶体管", "是双发射的", "触发器", "最长的路有几级门"], rows, align=".rrrr") + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


@gen("ooo_cost")
def ooo_cost(pg, pos, kw, cap):
    """默认大小的乱序核，晶体管花在哪几块。"""
    d = measured("make -s cost COSTFLAGS=--json", COST, cwd=LAB)
    parts = sorted(d["parts"].items(), key=lambda x: -x[1])
    total = sum(v for _, v in parts)
    got = {f"%{zh}": f"{100 * v / total:.0f}" for zh, v in parts}
    got["books"] = f"{sum(100 * v / total for zh, v in parts if zh.startswith('ROB') or 'station' in zh or zh in ('访存队列', '重命名表')):.0f}"        # 只管记账的几块
    claim(kw, got)
    rows = [[zh, f"{v:,}", f"{100 * v / total:.1f} %"] for zh, v in parts]
    return chart_figure(pg, [chart.hbar_chart([(zh, 100 * v / total) for zh, v in parts], title="乱序的核，晶体管花在哪里（ROB 16 项）", unit=" %", w=740)], cap,
                        ["部分", "晶体管", "占"], rows, ident="ooo_cost", src="make cost")


@gen("ooo_matrix")
def ooo_matrix(pg, pos, kw, cap):
    scope = CORE + [f"{LAB}/{x}" for x in ("matrix.py", "bugs/*.sv", "tb/*.py", "perf.json", "measure.py", "prog/*.s")] + ["cpu/dual/matrix.py", "cpu/dual/cachekey.py", "tools/rvgen.py", "tools/rvasm.py"]
    return matrix_table(pg, kw, cap, measured("make -s matrix MATRIXFLAGS=--json", scope, cwd=LAB), "ooo_matrix")
