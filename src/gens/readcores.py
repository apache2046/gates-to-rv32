"""readcores 一章的生成器：上游源代码的节选（带出处），以及由 cpu/others/compare.py 量出来的表和图。"""
from __future__ import annotations

import json
import re
import textwrap
from html import escape
from pathlib import Path

import chart
import markup
from genlib import GenError, chart_figure, code, gen, run, table

ROOT = Path(__file__).resolve().parents[2]
UP = ROOT / ".tools/cores"
LAB = "cpu/others"
DEPS = [f"{LAB}/*.py", f"{LAB}/adapters/*", f"{LAB}/tb/*", f"{LAB}/runtime/*"]

# 核: (仓库, 提交, 版权和许可, 制表符宽度)
FROM = {
    "picorv32": ("YosysHQ/picorv32", "ef203c2b0a3fb793280f5114941416c425c5b461", "© 2015 Claire Xenia Wolf，ISC", 4),
    "serv": ("olofk/serv", "7d9cde4e6ca4f4c84d7512a752a4c187537dd373", "© 2019 Olof Kindgren，ISC", 8),
    "hazard3": ("Wren6991/Hazard3", "8af992930f71a69b0e06c38734c1094f41a05ca0", "© 2021 – 2022 Luke Wren，Apache-2.0", 4),
    "ibex": ("lowRISC/ibex", "38c070939183cc10940b66c8e9e04eeca6b65470", "© lowRISC contributors，Apache-2.0", 4),
    "vexriscv": ("litex-hub/pythondata-cpu-vexriscv", "642ecfed1c84460555d6d803d660cc60cfc1ecb6", "© 2016 SpinalHDL contributors，MIT", 4),
}
SHORT = {"single": "core_single", "pipe": "core_pipe", "trap": "core_trap", "multi": "core_multi", "sys": "core_sys", "sys_c": "core_sys + cache", "serv": "SERV", "serv4": "SERV × 4",
         "pico": "PicoRV32", "vex": "VexRiscv", "hazard3": "Hazard3", "ibex": "Ibex", "pico_slow": "PicoRV32（不用 look-ahead）", "pico_m": "PicoRV32", "sys_m": "core_sys + cache",
         "hazard3_m": "Hazard3", "ibex_m": "Ibex"}
OURS = {"single", "pipe", "trap", "multi", "sys", "sys_c", "sys_m"}


@gen("readcores_quote")
def quote(pg, pos, kw, cap):
    """上游源代码的一小段。lines=a-b 指定行号，has= 是这几行里必须有的文字：上游的版本一变，构建就报错，不会悄悄引错地方。"""
    core, rel = kw["core"], kw["file"]
    path = UP / core / rel
    if not path.is_file():
        raise GenError(f"没有 {path}；先运行 python3 tools/setup_cores.py")
    a, b = (int(x) for x in kw["lines"].split("-"))
    repo, commit, who, tab = FROM[core]
    part = path.read_text(encoding="utf-8").splitlines()[a - 1:b]
    text = "\n".join(part)
    for want in kw["has"].split(";;"):
        if want not in text:
            raise GenError(f"{core}/{rel} 的 {a} – {b} 行里没有 {want!r}")
    src = textwrap.dedent("\n".join(t.expandtabs(tab) for t in part))
    hl = {i for i, t in enumerate(part, a) if kw.get("hl") and re.search(kw["hl"], t)}
    href = f"https://github.com/{repo}/blob/{commit}/{rel}#L{a}-L{b}"
    return markup.code_block(src, "sv", f"{Path(rel).name}，{a} – {b} 行", first=a, numbers=True, hl=hl, note=who, href=href, cap=markup.inline(cap, pg) if cap else cap)


def data(what: str, *more: str) -> dict:
    """compare.py 的 JSON。算过的它自己记着，这里只是取出来"""
    res = run(" ".join(["make", "-s", what, "JSON=1", *more]), LAB, deps=DEPS, timeout=14400)
    return json.loads(res.out.strip().splitlines()[-1])


def name_of(n: str) -> str:
    return f"<b>{escape(SHORT[n])}</b>" if n in OURS else escape(SHORT[n])


COST_ORDER = ["multi", "serv", "serv4", "pico", "vex", "sys", "hazard3", "ibex"]


@gen("readcores_cost")
def cost(pg, pos, kw, cap):
    d = data("cost", "CORE=" + '"' + " ".join(COST_ORDER) + '"')
    kinds, rows = d["kinds"], d["rows"]
    vals = [[rows[n][k] for n in COST_ORDER] for k in kinds]
    head = {"multi": "multi", "serv": "SERV", "serv4": "SERV×4", "pico": "PicoRV32", "vex": "VexRiscv", "sys": "sys", "hazard3": "Hazard3", "ibex": "Ibex"}
    svg = chart.heat(list(kinds.values()), [head[n] for n in COST_ORDER], vals, title="一条指令要几个周期（颜色到 8 为止）", cw=74, digits=0, vmax=8)
    return chart_figure(pg, [svg], cap, ["周期", *[SHORT[n] for n in COST_ORDER]],
                        [[escape(zh), *[f"{round(rows[n][k], 1):g}" for n in COST_ORDER]] for k, zh in kinds.items()], ident="readcores_cost")


@gen("readcores_cycles")
def cycles(pg, pos, kw, cap):
    d = data("cycles")
    order = ["single", "pipe", "multi", "sys", "sys_c", "serv", "serv4", "pico", "vex", "hazard3", "ibex"]
    show = ["coremark", "dhrystone", "sort", "crc", "list", "fib", "copy"]
    rows = [[name_of(n) + ("（理想存储器）" if n in ("single", "pipe") else ""), *[f"{d['rows'][n]['cpi'][p]:.2f}" for p in show], f"<b>{d['rows'][n]['mean']:.2f}</b>"] for n in order]
    return table(["CPI", *[code(p) for p in show], "平均"], rows, "." + "r" * (len(show) + 1)) + (f'<p class="cap">{markup.inline(cap, pg)}</p>' if cap else "")


@gen("readcores_latency")
def latency(pg, pos, kw, cap):
    d = data("latency")
    pick = [("SERV", "serv"), ("PicoRV32", "pico"), ("Ibex", "ibex"), ("Hazard3", "hazard3")]
    xs = [str(x) for x in d["latency"]]
    svg = chart.line_chart([(zh, [v / d["rows"][n][0] for v in d["rows"][n]]) for zh, n in pick], xs, title="比 latency 1 的时候慢几倍（CoreMark 的程序）", xlabel="存储器的 latency（周期）", unit="×", pw=420, h=300)
    order = [n for n in ("multi", "sys", "sys_c", "serv", "serv4", "pico", "vex", "hazard3", "ibex") if n in d["rows"]]
    return chart_figure(pg, [svg], cap, ["CPI", *[f"latency {x}" for x in xs]], [[name_of(n), *[f"{v:.2f}" for v in d["rows"][n]]] for n in order], ident="readcores_latency")


@gen("readcores_size")
def size(pg, pos, kw, cap):
    s, c = data("size")["rows"], data("cycles")["rows"]
    order = ["serv", "serv4", "pico", "vex", "ibex", "hazard3", "multi", "sys", "sys_c"]
    rows = [[name_of(n), f"{s[n]['lut']:,}", f"{s[n]['ff']:,}", str(s[n]["bram"] or "—"), f"{c[n]['mean']:.2f}", f"{1e6 / c[n]['mean'] / s[n]['lut']:,.0f}"] for n in order]
    return table(["", "查找表", "触发器", "块 RAM", "平均 CPI", "每 MHz 每个查找表，<br>每秒几条指令"], rows, ".rrrrr") + (f'<p class="cap">{markup.inline(cap, pg)}</p>' if cap else "")


@gen("readcores_map")
def area_map(pg, pos, kw, cap):
    s, c = data("size")["rows"], data("cycles")["rows"]
    theirs = ["serv", "serv4", "pico", "vex", "ibex", "hazard3"]
    ours = ["multi", "sys", "sys_c"]
    pts = [(SHORT[n], s[n]["lut"], 1 / c[n]["mean"], 0) for n in theirs] + [(SHORT[n], s[n]["lut"], 1 / c[n]["mean"], 1) for n in ours]
    svg = chart.scatter(pts, ["开源的核", "我们自己的"], title="面积和每个周期完成的指令", xlabel="ECP5 的查找表", ylabel="每个周期几条指令（IPC）", w=680, h=380)
    return chart_figure(pg, [svg], cap, ["", "查找表", "IPC"], [[name_of(n), f"{s[n]['lut']:,}", f"{1 / c[n]['mean']:.3f}"] for n in theirs + ours], ident="readcores_map")


@gen("readcores_mhz")
def mhz(pg, pos, kw, cap):
    order = ["serv", "serv4", "pico", "vex", "ibex", "hazard3", "multi", "sys", "sys_c"]
    f, c, s = data("mhz", 'CORE="' + " ".join(order) + '"')["rows"], data("cycles")["rows"], data("size")["rows"]
    mips = {n: f[n]["mhz"] / c[n]["mean"] for n in order}
    rows = [[name_of(n), f"{f[n]['mhz']:.0f}", "、".join(f"{x:.0f}" for x in f[n]["all"]), f"{c[n]['mean']:.2f}", f"<b>{mips[n]:.1f}</b>", f"{s[n]['lut']:,}"] for n in order]
    fast, best = max(order, key=lambda n: f[n]["mhz"]), max(order, key=mips.get)
    say = f"频率最高的是 {SHORT[fast]}，{f[fast]['mhz']:.0f} MHz；每秒执行指令最多的是 {SHORT[best]}，{mips[best]:.0f} 百万条，是 SERV 的 {mips[best] / mips['serv']:.0f} 倍，面积是它的 {s[best]['lut'] / s['serv']['lut']:.0f} 倍。"
    return table(["", "MHz", "三个种子", "平均 CPI", "每秒百万条", "查找表"], rows, ".rrrrr") + (f'<p class="cap">{markup.inline(cap, pg)}</p>' if cap else "") + f"<p>{escape(say)}</p>"


@gen("readcores_m")
def with_m(pg, pos, kw, cap):
    d = data("cycles", "OPTS=\"--isa rv32im\"")["rows"]
    said = {"hazard3_m": "4.15（带位操作扩展）", "ibex_m": "3.13（带压缩指令）"}
    rows = [[name_of(n), f"{d[n]['mean']:.2f}", f"{d[n]['coremark_per_mhz']:.2f}", said.get(n, "—")] for n in ("pico_m", "ibex_m", "hazard3_m", "sys_m")]
    return table(["RV32IM", "平均 CPI", "CoreMark / MHz", "作者公布的"], rows, ".rrr") + (f'<p class="cap">{markup.inline(cap, pg)}</p>' if cap else "")
