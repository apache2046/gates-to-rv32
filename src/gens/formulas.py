"""附录“公式与数量级”。公式的数据、求值和核对在 labs/formulas/，这里管排版和“本书实测”的数字。

    @gen formulas_ten                    值得背下来的几个数
    @gen formulas_ruler :: 图注          对数尺：从一级反相器到一帧画面
    @gen formulas_ruler length :: 图注   同样的尺子，量长度：从一个原子到一片晶圆
    @gen formulas_scale time             数量级表的一段：time length area size energy freq perf mem long
    @gen formulas_group timing           一组公式，每条一张卡片，右边是可以改数字的小计算器（部件 formcalc）

“实测”的数在每次构建时从各章的实验里取（和那一章共用命令缓存）。实验还不存在、还没跑成，那一行就不出现，不会留下旧数字。
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
from html import escape
from pathlib import Path

import markup
import runner
from figlib import Fig, tw
from genlib import gen, table

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("lab_formulas", ROOT / "labs" / "formulas" / "formulas.py")      # 不进 sys.path，免得名字撞上
F = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(F)

# 命令和范围的写法，与各章自己的 @run、与 src/gens/stdcell.py、trap.py 一字不差：这样共用同一份缓存，也不会和那一章的数对不上
SPICE = ["asic/spice/spicelib.py", "asic/spice/cells.py", "asic/spice/Makefile"]
ASIC = ["asic/Makefile", "asic/designs.txt", "asic/rtl/*.sv", "asic/cells/*.sv", "cpu/common/*.sv"]
CORES = ["cpu/tb/synth_top.sv", "cpu/single/*.sv", "cpu/multi/*.sv", "cpu/pipe/*.sv", "cpu/trap/*.sv"]
BIG = ["cpu/sys/rtl/*.sv", "cpu/dual/*.sv", "cpu/ooo/*.sv"]
FPGA = ["cpu/common", "cpu/tb/area.py", "cpu/tb/depth_top.sv", "cpu/tb/fpga.py", "tools/ltpsum.py"]


def _alu(d) -> dict:
    return {"area": d["area"], "ps": d["delay_ps"], "levels": d["levels"]}


def _num(s: str) -> float | str:
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return s


# 名字 → (目录, 命令, 缓存范围, 必须存在的文件, 怎样取数：{名字: 正则}，或者一个从 JSON 里取数的函数)
MEASURE = {
    "dff": ("asic", "make corners C=dfxtp_1", ["asic/Makefile"], "tools/libview.py",
            {"up": r"输出上升（ns）\s+([\d.]+)", "down": r"输出下降（ns）\s+([\d.]+)", "su1": r"建立时间，D 上升（ns）\s+([\d.]+)", "su0": r"建立时间，D 下降（ns）\s+([\d.]+)", "area": r"面积（µm²）\s+([\d.]+)"}),
    "nand": ("asic", "make census", ["asic/Makefile"], "tools/libview.py", {"area": r"nand2_1 的面积 = ([\d.]+) µm²"}),
    "alu": ("asic", "python3 -B ../tools/asic.py synth alu --json", ASIC, "cpu/common/alu.sv", _alu),
    "alu_fast": ("asic", "python3 -B ../tools/asic.py synth alu --recipe speed --json", ASIC, "cpu/common/alu.sv", _alu),
    "regfile": ("asic", "python3 -B ../tools/asic.py synth regfile --json", ASIC, "cpu/common/regfile.sv", _alu),
    "cores": ("asic", "python3 -B ../tools/asic.py compare core_single core_multi core_pipe core_trap core_sys core_dual core_ooo --json", ASIC + CORES + BIG, "cpu/single/core_single.sv",
              lambda rows: {r["name"]: r for r in rows if "area" in r}),
    "fast": ("asic", "python3 -B ../tools/asic.py corners core_trap --recipe speed --json", ASIC + CORES, "cpu/trap/core_trap.sv", lambda d: {c: d[c]["mhz"] for c in ("ss", "tt", "ff")}),
    "fo4": ("asic/spice", "make fo4", ["asic/spice/chain.py", *SPICE], "asic/spice/chain.py", {"ps": r"仿真.*平均（FO4）\s+([\d.]+) ps"}),
    "ring": ("asic/spice", "make ring N=11", ["asic/spice/chain.py", *SPICE], "asic/spice/chain.py", {"ps": r"每级平均 ([\d.]+) ps"}),
    "energy": ("asic/spice", "make energy", ["asic/spice/energy.py", *SPICE], "asic/spice/energy.py", {"fj": r"^\s+10\s+[\d.]+\s+-?[\d.]+\s+([\d.]+)"}),
    "ice_reg": ("labs/timing", "make parts-regonly", None, "labs/timing/Makefile", {"ns": r"最慢的路\s+([\d.]+) ns"}),
    "ice_cnt": ("labs/timing", "make fmax-counter P='-set W 32'", None, "labs/timing/Makefile", {"mhz": r"Max frequency for clock.*?: ([\d.]+) MHz"}),
    "ice_mul": ("labs/timing", "make parts-mulreg", None, "labs/timing/Makefile", {"mhz": r"([\d.]+) MHz  最慢的路", "ns": r"最慢的路\s+([\d.]+) ns"}),
    "ice_tiny": ("labs/tinycpu", "make -s fmax-tiny_top", None, "labs/tinycpu/Makefile", {"mhz": r"Max frequency for clock.*?: ([\d.]+) MHz"}),
    "ecp_single": ("cpu/single", "make fpga-ecp5", None, "cpu/single/core_single.sv", {"mhz": r"最高频率：([\d.]+) MHz", "lut": r"查找表 (\d+) /", "all": r"查找表 \d+ / (\d+)"}),
    "ecp_pipe": ("cpu/pipe", "make -s fpga-ecp5", ["cpu/pipe/core_pipe.sv", *FPGA], "cpu/pipe/core_pipe.sv", {"mhz": r"最高频率：([\d.]+) MHz", "lut": r"查找表 (\d+) /", "all": r"查找表 \d+ / (\d+)"}),
    "ecp_trap": ("cpu/trap", "make -s fpga-ecp5", ["cpu/trap/core_trap.sv", "cpu/trap/csr.sv", *FPGA], "cpu/trap/core_trap.sv", {"mhz": r"最高频率：([\d.]+) MHz", "lut": r"查找表 (\d+) /", "all": r"查找表 \d+ / (\d+)"}),
    "cpi": ("cpu/pipe", 'make cpi CPIPROGS="sum fib sort sieve official"', None, "cpu/pipe/core_pipe.sv",
            {"sort": r"^\s*sort\s.*\s([\d.]+)$", "sieve": r"^\s*sieve\s.*\s([\d.]+)$", "official": r"^\s*官方测试\s.*\s([\d.]+)$"}),
    # 版图要跑完一整遍才有。metrics.json 写进范围里：重新跑过一遍，这里的数就跟着换
    "gds": ("asic/gds", "make report D=rv32", ["asic/gds/Makefile", "asic/gds/build/rv32/run/final/metrics.json"], "asic/gds/build/rv32/run/final/spef/nom/*.spef",
            {"ns": r"时钟周期 ([\d.]+) ns", "mm2": r"= ([\d.]+) mm²", "mw": r"^功耗 ([\d.]+) mW", "cells": r"标准单元 ([\d,]+) 个"}),
    "gds_time": ("asic/gds", "make steps D=rv32", ["asic/gds/Makefile", "asic/gds/build/rv32/run/*/runtime.txt"], "asic/gds/build/rv32/run/final/spef/nom/*.spef", {"took": r"步，合计 (\S.*)$"}),
}
_got: dict[str, dict | None] = {}


def measured(pg, key: str) -> dict | None:
    """一项实测；取不到就返回 None（实验不存在时不出声，跑坏了会在构建日志里留一句）。"""
    if key not in _got:
        cwd, cmd, scope, need, take = MEASURE[key]
        _got[key] = None
        if any(ROOT.glob(need)):
            res = runner.run(cmd, cwd, scope=scope)
            try:
                if res.rc:
                    raise ValueError(res.out[-200:])
                if callable(take):
                    _got[key] = take(json.loads(res.out[min(i for i in (res.out.find("["), res.out.find("{")) if i >= 0):]))
                else:
                    _got[key] = {k: _num(re.search(rx, res.out, re.M).group(1)) for k, rx in take.items()}
            except (ValueError, AttributeError, KeyError, TypeError):
                res.forget()
                pg.warns.append(f"数量级表：`{cmd}`（{cwd}）没有给出需要的数，这几行先不出现")
    return _got[key]


def derived(pg) -> dict[str, dict[str, float]]:
    """公式里的例子尽量用实测的数。没有实测，就用 formulas.py 里写的默认值。"""
    out: dict[str, dict[str, float]] = {}
    d, a, s, r, g, n = (measured(pg, k) for k in ("dff", "alu", "cores", "ring", "gds", "nand"))
    if d and a:
        out["setup"] = {"tcq": max(d["up"], d["down"]), "tsu": max(d["su0"], d["su1"]), "tl": round(a["ps"] / 1000, 2)}
    tau = ROOT / "labs/cdc/tau.json"                                       # cdc 那一章用 ngspice 量的，make tau 重新量
    if tau.exists():
        ss = json.loads(tau.read_text(encoding="utf-8")).get("ss", {})
        if {"tau", "tw", "tcq", "tsu"} <= set(ss):
            out["mtbf"] = {"tau": ss["tau"], "tw": ss["tw"], "ov": ss["tcq"] + ss["tsu"]}
        else:
            pg.warns.append("labs/cdc/tau.json 的格式变了，MTBF 的例子用的是 formulas.py 里的默认值")
    if a and n:
        out["ge"] = {"a": round(a["area"]), "g": n["area"]}
    if s and "core_single" in s:
        out["side"] = {"a": round(s["core_single"]["area"])}
    if r:
        out["ring"] = {"tp": r["ps"]}
    if g:
        out["epc"] = {"p": g["mw"], "fr": round(1000 / g["ns"], 1)}
    return out


FROM = {"setup": "触发器的两个数和 {tl} ns 都是实测：sky130 的 dfxtp_1，和按面积综合的 32 位 ALU（[[tapeout]]、[[stdcell]]）。",
        "mtbf": "τ、T_W 和 {ov} ps 是[[cdc]]里量出来的：sky130 的触发器，慢角。", "ge": "这是书里 32 位 ALU 的实测面积（[[stdcell]]）。",
        "side": "这是书里单周期处理器的实测面积（[[stdcell]]）。", "ring": "每级延迟是[[spice]]里的实测。", "epc": "功耗和频率取自书里做成版图的处理器（[[gds]]），CPI 是假设的。"}


# ───────────────────────── 式子的排版 ─────────────────────────
def _mate(s: str, i: int) -> int:
    """和 s[i] 这个左括号配对的右括号在哪里。"""
    depth = 0
    for k in range(i, len(s)):
        depth += {"(": 1, ")": -1}.get(s[k], 0)
        if depth == 0:
            return k
    raise ValueError(f"括号不成对：{s}")


def typeset(s: str) -> str:
    """formulas.py 里 tex 的写法 → HTML。x{…} 下标，^{…} 上标，<<a||b>> 分数，单个拉丁或希腊字母用斜体。"""
    out, i = [], 0

    def close(j: int) -> int:
        depth = 0
        for k in range(j, len(s)):
            depth += {"{": 1, "}": -1}.get(s[k], 0)
            if depth == 0:
                return k
        raise ValueError(f"花括号不成对：{s}")
    while i < len(s):
        if s.startswith("<<", i):
            depth, j, bar = 0, i, None
            while True:
                if s.startswith("<<", j):
                    depth, j = depth + 1, j + 2
                elif s.startswith(">>", j):
                    depth, j = depth - 1, j + 2
                    if depth == 0:
                        break
                elif s.startswith("||", j) and depth == 1:
                    bar, j = j, j + 2
                else:
                    j += 1
            out.append(f'<span class="fr"><span>{typeset(s[i + 2:bar])}</span><span>{typeset(s[bar + 2:j - 2])}</span></span>')
            i = j
        elif s[i] == "(" and "<<" in s[i:_mate(s, i)]:                     # 括号里有分数，括号就画高一些
            k = _mate(s, i)
            out.append(f'<span class="pp">(</span>{typeset(s[i + 1:k])}<span class="pp">)</span>')
            i = k + 1
        elif s.startswith("^{", i):
            k = close(i + 1)
            out.append(f"<sup>{typeset(s[i + 2:k])}</sup>")
            i = k + 1
        elif s[i] == "{":
            k = close(i)
            out.append(f"<sub>{escape(s[i + 1:k])}</sub>")
            i = k + 1
        else:
            alone = s[i].isalpha() and ord(s[i]) < 0x3000 and s[i] not in "Ωµ" and not (i and s[i - 1].isalpha() and ord(s[i - 1]) < 0x3000) \
                and not (i + 1 < len(s) and s[i + 1].isalpha() and ord(s[i + 1]) < 0x3000)
            out.append(f"<i>{s[i]}</i>" if alone else escape(s[i]))
            i += 1
    return "".join(out)


def pretty(s: str) -> str:
    """结果里的 10^9 写成上标；正文里的 t_r、D_0 写成下标。"""
    s = re.sub(r"10\^(−?\d+)", r"10<sup>\1</sup>", s)
    return re.sub(r"\b([A-Za-zθτ])_([A-Za-z0-9]+)\b", r"<i>\1</i><sub>\2</sub>", s)


CSS = """<style>
.fx{display:grid;grid-template-columns:minmax(0,1fr) 286px;border:1px solid var(--line);border-radius:14px;background:var(--paper);margin:14px 0;overflow:hidden}
.fx>.l{padding:14px 22px 14px} .fx h3{font-size:16.5px;margin:0 0 8px} .fx .eq{font:500 18px/1.9 "STIX Two Text","Cambria Math",Cambria,"Times New Roman",serif;padding:6px 0 8px;color:var(--ink);overflow-x:auto}
.fx .eq i{font-style:italic} .fx .eq sub,.fx .eq sup{font-size:.7em;font-style:normal} .fx .fr{display:inline-flex;flex-direction:column;vertical-align:middle;text-align:center;line-height:1.45;margin:0 4px}
.fx .fr>span:first-child{border-bottom:1.3px solid currentColor;padding:0 5px 1px} .fx .fr>span:last-child{padding:1px 5px 0} .fx .pp{font-size:1.95em;font-weight:300;line-height:1;vertical-align:middle;position:relative;top:-.06em} .fx .pp+sup{position:relative;top:-.95em}
.fx p{font-size:14.6px;line-height:1.75;margin:5px 0} .fx p>b:first-child{font-size:12.6px;font-weight:700;color:var(--ink3);margin-right:8px} .fx p.eg{color:var(--ink)} .fx p.cond{color:var(--ink2)} .fx p.ch{font-size:13.4px;color:var(--ink3)}
.fx>.r{background:var(--paper2);border-left:1px solid var(--line);padding:14px 16px;font-size:13.6px} .fx .r label{display:flex;align-items:center;gap:6px;margin:5px 0;color:var(--ink2)} .fx .r label>span{flex:1}
.fx .r input{width:86px;text-align:right;font:600 13.4px var(--mono);padding:3px 7px;border:1px solid var(--line);border-radius:7px;background:var(--paper);color:var(--ink)} .fx .r input:focus{outline:2px solid var(--accent-line);border-color:var(--accent)}
.fx .r input.bad{border-color:var(--hot)} .fx .r label>i{font-style:normal;color:var(--ink3);min-width:46px;font-size:12.6px} .fx .r .out{border-top:1px solid var(--line);margin-top:9px;padding-top:7px}
.fx .r .out div{display:flex;justify-content:space-between;gap:10px;margin:5px 0;align-items:baseline} .fx .r .out b{font:700 14.4px var(--mono);color:var(--accent-ink);text-align:right;white-space:nowrap} .fx .r .out b.neg{color:var(--hot)}
.fx .r button{border:0;background:none;color:var(--accent-ink);font:500 12.6px var(--font);cursor:pointer;padding:2px 0;visibility:hidden} .fx.touched .r button{visibility:visible}
.fx-tag{display:inline-block;font-size:12px;font-weight:650;color:var(--mem);background:var(--mem-bg);border-radius:6px;padding:0 7px;line-height:1.7;margin-right:7px}
@media(max-width:900px){.fx{grid-template-columns:1fr}.fx>.r{border-left:0;border-top:1px solid var(--line)}}
</style>"""


def _css(pg) -> str:
    if getattr(pg, "_fx_css", False):
        return ""
    pg._fx_css = True
    return CSS


@gen("formulas_group")
def formulas_group(pg, pos, kw, cap):
    over, cards = derived(pg), []
    for x in (y for y in F.FORMULAS if y["group"] == pos[0]):
        vals = over.get(x["id"], {})
        inputs = [(k, name, vals.get(k, v), unit) for k, name, v, unit in x["inputs"]]
        res = F.results(x, vals)
        neg = [v < 0 and len(o) > 4 for o, v in zip(x["outputs"], F.evaluate(x, vals))]
        data = {"in": [[k, v] for k, _, v, _ in inputs], "out": [list(o[1:]) for o in x["outputs"]]}
        origin = FROM[x["id"]].format(**{k: F.number(v) for k, _, v, _ in inputs}) if vals else ""
        links = "、".join(pg.book.xref(pg, c, "", None) for c in x["ch"])
        left = (f'<h3 id="fx-{x["id"]}">{escape(x["name"])}</h3><div class="eq">{typeset(x["tex"])}</div>'
                f'<p class="cond"><b>条件</b>{pretty(markup.inline(x["cond"], pg))}</p>'
                f'<p class="eg"><b>例子</b>{pretty(escape(F.example(x, vals)))}{pretty(markup.inline(origin, pg))}</p><p class="ch">细讲在 {links}</p>')
        rows = "".join(f'<label><span>{pretty(escape(n))}</span><input type="number" step="any" data-k="{k}" value="{v:.12g}" aria-label="{escape(n)}"><i>{escape(u)}</i></label>' for k, n, v, u in inputs)
        outs = "".join(f'<div><span>{pretty(escape(o[0]))}</span><b{" class=neg" if bad else ""}>{pretty(escape(s))}</b></div>' for o, s, bad in zip(x["outputs"], res, neg))
        cards.append(f'<div class="fx" data-fx="{escape(json.dumps(data, ensure_ascii=False, separators=(",", ":")))}"><div class="l">{left}</div>'
                     f'<div class="r">{rows}<div class="out">{outs}</div><button type="button">还原例子里的数</button></div></div>')
    head = _css(pg)
    if not getattr(pg, "_fx_js", False):
        pg._fx_js = True
        pg.widgets.add("formcalc")
        head += '<div class="widget" data-w="formcalc" data-args="{}" hidden><div class="w-body"></div></div>'
    return head + "\n".join(cards)


# ───────────────────────── 数量级 ─────────────────────────
def _n(v: float, digits: int = 3) -> str:
    return pretty(F.sig(v, digits))


def _rows(pg, group: str) -> list[tuple[str, str, str, bool]]:
    """(是什么, 大约多少, 条件和来源, 是不是本书实测)"""
    out: list[tuple[str, str, str, bool]] = []

    def m(key: str, name: str, value, note: str) -> None:
        d = measured(pg, key)
        if d:
            out.append((name, value(d), note(d) if callable(note) else note, True))

    def p(name: str, value: str, note: str) -> None:
        out.append((name, value, note, False))
    if group == "time":
        m("ring", "环形振荡器里的一级反相器", lambda d: f'{_n(d["ps"])} ps', "sky130，1.8 V，晶体管级仿真（[[spice]]）")
        m("fo4", "带四个同样负载的反相器（FO4）", lambda d: f'{_n(d["ps"])} ps', "同上。常拿它当“一级门”的尺子")
        m("dff", "触发器：时钟到输出，加建立时间", lambda d: f'{_n(max(d["up"], d["down"]))} + {_n(max(d["su0"], d["su1"]))} ns', "sky130 的 dfxtp_1，典型角（[[tapeout]]）")
        m("alu_fast", "32 位 ALU，按速度综合", lambda d: f'{_n(d["ps"] / 1000)} ns', "sky130，没有算连线（[[stdcell]]）")
        m("alu", "同一个 ALU，按面积综合", lambda d: f'{_n(d["ps"] / 1000)} ns', "同上，RTL 一个字没有改")
        m("ice_reg", "iCE40 里从寄存器直接到寄存器", lambda d: f'{_n(d["ns"])} ns', "中间一个查找表都没有，三分之一以上是连线（[[timing]]）")
        m("ice_mul", "iCE40 上一个周期做完的乘法", lambda d: f'{_n(d["ns"])} ns', "用查找表搭的，没有用 DSP（[[timing]]）")
        p("L1、L2 cache 命中", "2.5 ns、22 ns", "一颗真的 RISC-V 芯片：[SiFive U74，1.2 GHz](https://www.7-cpu.com/cpu/SiFive_U74.html)，3 个和 26 个周期")
        p("一次随机的 DRAM 读", "60 – 170 ns", "[桌面处理器](https://www.7-cpu.com/cpu/Skylake.html)约 62 ns，上面那颗 U74 约 167 ns")
        p("串口上的一位，115200 波特", "8.68 µs", "1 ÷ 115200")
        p("每秒 60 帧时的一帧", "16.7 ms", "1 ÷ 60")
    elif group == "length":
        p("硅的晶格", "0.543 nm", "八个原子围成的小方块，边长是 [NIST 给的常数](https://physics.nist.gov/cgi-bin/cuu/Value?asil)")
        p("SKY130 的栅氧", "4.15 nm", "晶体管模型里的电学厚度，约二十层原子（[[silicon]]）")
        p("FinFET 的一片鳍", "6.5 nm", "ASAP7 的鳍厚（[[node]]）")
        p("极紫外、深紫外光的波长", "13.5 nm、193 nm", "光刻用的两种光（[[fab]]）")
        p("SKY130 最短的沟道", "0.15 µm", "名字叫 130 纳米，沟道是 150（[[silicon]]）")
        p("一行标准单元的高", "2.72 µm", "sky130 的高密度库（[[tapeout]]）")
        p("键合线", "20 µm", "从焊盘连到引脚的铜线，直径（[[package]]）")
        p("头发丝", "75 µm", "因人而异，17 – 181 µm 都有（[[package]]）")
        p("板子上最细的线", "0.15 mm", "书里那块四层板（[[pcb]]）")
        m("gds", "五级流水处理器做成版图", lambda d: f'{math.sqrt(d["mm2"]):.2f} mm', "正方形，边长（[[gds]]）")
        p("48 脚的 QFN 封装", "7 mm", "书里那块板子上的芯片（[[package]]）")
        p("晶圆", "200 mm、300 mm", "130 nm 多用小的，先进工艺用大的（[[fab]]）")
    elif group == "area":
        m("nand", "二输入与非门，也就是 1 GE", lambda d: f'{_n(d["area"])} µm²', "sky130 里最小的那一种（[[tapeout]]）")
        d, n = measured(pg, "dff"), measured(pg, "nand")
        if d and n:
            out.append(("一只触发器", f'{_n(d["area"])} µm²，{_n(d["area"] / n["area"], 2)} GE', "所以存储别用触发器搭（[[tapeout]]）", True))
        if n:
            kge = lambda a: f"{F.sig(a, 3)} µm²，{a / n['area'] / 1000:.1f} kGE"
            m("alu", "32 位 ALU", lambda d: kge(round(d["area"])), "sky130，按面积综合，不算连线（[[stdcell]]）")
            m("regfile", "32 × 32 的寄存器堆", lambda d: kge(round(d["area"])), "同上，用触发器搭，两读一写")
            for key, name in (("core_single", "单周期处理器，RV32I"), ("core_pipe", "五级流水"), ("core_trap", "五级流水，加上异常和中断"), ("core_sys", "RV32IMAC，带 cache 和分支预测"),
                              ("core_dual", "双发射，RV32IM"), ("core_ooo", "乱序执行")):
                c = (measured(pg, "cores") or {}).get(key)
                if c:
                    out.append((name, kge(round(c["area"])), "同上。大存储器另算" if c.get("mem_bits") else "同上，含寄存器堆", True))
        m("gds", "五级流水，加上异常和中断，做成版图", lambda d: f'{_n(d["mm2"])} mm²', "整颗裸片，包含连线和空隙（[[gds]]）")
        p("GF180 的一块 1024 × 8 SRAM", "155414 µm²", "每位 19 µm²，[wafer.space](https://wafer.space/news/srams-on-open-source-silicon)")
        p("一个周期只算一位的 RISC-V 核", "2.1 kGE", "[SERV](https://serv.readthedocs.io/en/latest/datasheet.html)，不含寄存器堆")
        p("为省面积设计的 RV32I 整数核", "10 kGE", "[Snitch](https://arxiv.org/abs/2002.10143)，22 nm")
        p("工业用的两级流水，RV32IMC", "26.6 kGE", "[Ibex](https://github.com/lowRISC/ibex)，他们自己用 Yosys 综合的数")
        p("能跑 Linux 的 64 位 SoC", "2.7 MGE，34 mm²", "[Basilisk](https://arxiv.org/abs/2505.10060)，IHP 130 nm")
    elif group == "size":
        m("ecp_single", "单周期处理器，RV32I", lambda d: f'{d["lut"]:.0f} 个查找表', lambda d: f'ECP5-25，占掉 {100 * d["lut"] / d["all"]:.0f}%（[[single]]）')
        m("ecp_pipe", "五级流水", lambda d: f'{d["lut"]:.0f} 个', "同上（[[pipe2]]）")
        m("ecp_trap", "五级流水，加上异常和中断", lambda d: f'{d["lut"]:.0f} 个', "同上（[[trap]]）")
        p("一个周期只算一位的核", "198 个", "iCE40，[SERV](https://serv.readthedocs.io/en/latest/datasheet.html)，不含寄存器堆")
        p("别人的小核，按配置从小到大", "504、1840、2883 个", "Artix-7，[VexRiscv](https://github.com/SpinalHDL/VexRiscv)：只有整数指令、加上 cache、能跑 Linux")
        p("双发射、乱序，能跑 Linux", "13300 个", "Artix-7，[NaxRiscv](https://github.com/SpinalHDL/NaxRiscv)")
    elif group == "energy":
        m("energy", "反相器推 10 fF，来回一次", lambda d: f'{_n(d["fj"])} fJ', "sky130，1.8 V，晶体管级仿真（[[spice]]）")
        m("gds", "五级流水，加上异常和中断，每个周期", lambda d: f'{_n(d["mw"] * d["ns"])} pJ', "sky130 版图，工具默认的翻转率（[[gds]]）")
        eie = "45 nm，[EIE 论文的表一](https://arxiv.org/abs/1602.01528)"
        p("32 位整数加法", "0.1 pJ", eie)
        p("32 位整数乘法", "3.1 pJ", "同上，加法的 31 倍")
        p("从 32 KB 的 SRAM 读 32 位", "5 pJ", "同上，加法的 50 倍")
        p("从 DRAM 读 32 位", "640 pJ", "同上，加法的 6400 倍。算得快不难，搬数据才贵")
    elif group == "freq":
        m("ice_cnt", "iCE40 上的 32 位计数器", lambda d: f'{_n(d["mhz"])} MHz', "HX8K，nextpnr 报告（[[timing]]）")
        m("ice_tiny", "iCE40 上四条指令的小处理器", lambda d: f'{_n(d["mhz"])} MHz', "同上（[[tinycpu]]）")
        m("ecp_single", "单周期处理器，ECP5", lambda d: f'{_n(d["mhz"])} MHz', "nextpnr，三个种子的中位数（[[single]]）")
        m("ecp_pipe", "五级流水，ECP5", lambda d: f'{_n(d["mhz"])} MHz', "同上（[[pipe2]]）")
        m("ecp_trap", "加上异常和中断，ECP5", lambda d: f'{_n(d["mhz"])} MHz', "同上（[[trap]]）")
        m("fast", "同一颗，sky130，按速度综合", lambda d: f'{_n(d["ss"])}、{_n(d["tt"])}、{_n(d["ff"])} MHz', "慢角、典型、快角。没有算连线和时钟树，做成版图还会低一截（[[stdcell]]）")
        p("别人的小核在 iCE40、Artix-7 上", "63 – 92、180 – 243 MHz", "[VexRiscv 的说明](https://github.com/SpinalHDL/VexRiscv)，不同配置")
        p("带 cache、能跑 Linux 的 SoC，ECP5", "50 – 64 MHz", "[LiteX](https://github.com/litex-hub/litex-boards) 各块板子的默认时钟")
        p("学生做的 130 nm 教学芯片", "80 MHz", "[MLEM](http://asic.ee.ethz.ch/2024/MLEM.html)，1.2 V，约 350 kGE")
        p("22 nm 的 64 位处理器", "1.7 GHz", "[CVA6 / Ariane](https://arxiv.org/abs/1904.05442)")
    elif group == "perf":
        m("cpi", "CPI：书里的五级流水", lambda d: f'{d["official"]:.2f}、{d["sort"]:.2f}、{d["sieve"]:.2f}', "官方测试（几乎不跳转）、冒泡排序、筛法（[[pipe2]]）")
        fem = "[另一颗核，一步步改出来的](https://github.com/BrunoLevy/learn-fpga/blob/master/FemtoRV/TUTORIALS/FROM_BLINKER_TO_RISCV/PIPELINE.md)"
        p("CPI：多周期，3 – 4 个状态", "3.0", f"{fem}，光线追踪程序")
        p("CPI：五级流水，只会 stall 和 flush", "2.2", "同上")
        p("CPI：加上 forwarding", "1.4", "同上")
        p("CPI：再加 gshare 和返回地址栈", "1.1", "同上")
        p("CoreMark/MHz：多周期", "1 以下", "各项目自己公布的数，[NEORV32](https://github.com/stnolting/neorv32) 是 0.95")
        p("CoreMark/MHz：单发射流水线", "2.3 – 3.3", "[VexRiscv](https://github.com/SpinalHDL/VexRiscv)、[Ibex](https://github.com/lowRISC/ibex)；[Hazard3](https://github.com/Wren6991/Hazard3) 用位操作指令和调过的编译选项做到 4.15")
        p("CoreMark/MHz：超标量、乱序", "4 – 5.3、5 – 6.2", "[CVA6](https://github.com/openhwgroup/cva6)、[NaxRiscv](https://github.com/SpinalHDL/NaxRiscv)、[BOOM](https://github.com/riscv-boom/riscv-boom)")
    elif group == "mem":
        mc = "[McFarling 1993](https://www.ece.ucdavis.edu/~akella/270W05/mcfarling93combining.pdf)，SPEC’89"
        p("两位计数器猜分支，表 256 字节", "92.6%", mc)
        p("表加到 1 KB", "93.2%", "同上。再大，最多到 93.5%")
        p("两种预测器合起来用", "98.1%", "同上")
        ch = "[Cantin 与 Hill](https://research.cs.wisc.edu/multifacet/misc/spec2000cache-data/new_tables/specint_64-amean.tab)，SPECint2000，64 字节的行"
        p("每千条指令 miss 几次：4 KB 直接映射 D-cache", "48.0 次", ch)
        p("16 KB、4 路 D-cache", "21.1 次", "同上")
        p("32 KB、4 路 I-cache", "0.9 次", "同上。指令比数据听话得多")
    elif group == "long":
        m("gds_time", "从 RTL 到版图跑一遍，五级流水", lambda d: str(d["took"]), "在写这本书的笔记本电脑上，用 4 个核（[[gds]]）")
        p("网表级仿真启动一次 Linux", "一个月", "[KianV](https://wafer.space/news/kianv-riscv-soc) 流片以前真的跑完了一次")
        p("从提问的方法学到自己的处理器", "约 300 小时", "[一生一芯](https://ysyx.oscc.cc/docs/)五个阶段的时间加起来；零基础按 2 到 3 倍算")
        p("交出版图到拿到芯片", "6 – 9 个月", "[Tiny Tapeout](https://tinytapeout.com/chips/) 从截止到寄出")
    return out


@gen("formulas_scale")
def formulas_scale(pg, pos, kw, cap):
    rows = [[markup.inline(name, pg), "<b>" + val.replace(" ", "\u00a0") + "</b>", ('<span class="fx-tag">实测</span>' if own else "") + markup.inline(note, pg)] for name, val, note, own in _rows(pg, pos[0])]
    return _css(pg) + table(["是什么", "大约", "条件与来源"], rows)


@gen("formulas_ten")
def formulas_ten(pg, pos, kw, cap):
    """背下来就能心算的几个数；带实测的那几条取不到数时不出现。"""
    fo4, d, n, s, q, a = (measured(pg, k) for k in ("fo4", "dff", "nand", "ecp_single", "ecp_pipe", "alu"))
    items = ["**1 GHz 的一个周期是 1 ns**，光在真空里走 30 cm。"]
    if fo4 and a:
        items.append(f"**130 nm 里，一级反相器不到 {math.ceil(fo4['ps'] / 10) * 10:.0f} ps，真实电路平均每级约 {round(a['ps'] / a['levels'], -1):.0f} ps**："
                     f"书里的 ALU 有 {a['levels']:.0f} 级，走了 {a['ps'] / 1000:.1f} ns。所以 10 ns 的周期里，大约放得下五十级。")
    if d:
        items.append(f"**触发器自己要收走将近半个 ns**：时钟到输出 {max(d['up'], d['down']):.2f}，建立时间 {max(d['su0'], d['su1']):.2f}。")
    if d and n:
        items.append(f"**一只触发器比 {math.floor(d['area'] / n['area'])} 个与非门还大**。面积报告突然变大，先找有没有存储器被做成了触发器。")
    if s and q:
        items.append(f"**学习用的处理器在 FPGA 上跑几十 MHz**：书里的单周期 {s['mhz']:.0f}，五级流水 {q['mhz']:.0f}。写着 200 MHz 的，先看是哪种芯片、有没有 cache。")
    items += ["**五级流水的 CPI 在 1.1 到 1.6 之间**。明显更大，去找 stall；正好等于 1，去找哪里没有数进去。",
              "**从 L1 取数 3、4 个周期，从 L2 十几到二十几个，从 DRAM 两百个上下**。程序慢，多半慢在最后一项。",
              "**从 DRAM 搬一个数的能量，够做几千次加法**。所以加速器先想怎样少搬数据，再想怎样多放乘法器。",
              "**电压降一成，动态功耗降两成**；频率降一成，只降一成，而且要多跑一会儿。",
              "**跑了 n 次随机测试都没错，只有 95% 的把握说出错的机会不到 3/n**，还得激励真的碰得到那个角落。"]
    return "<ol>" + "".join(f"<li>{markup.inline(t, pg)}</li>" for t in items) + "</ol>"


def _lengths() -> tuple[list, list]:
    """长度尺上的名字：上面一排是芯片里的，下面一排是芯片外面的和光。"""
    return ([(0.543e-9, "硅的晶格", "mem", "0.543 nm"), (4.15e-9, "栅氧", "comb", "4.15 nm"), (0.15e-6, "SKY130 的沟道", "seq", "0.15 µm"), (2.72e-6, "一行标准单元的高", "seq", "2.72 µm"),
             (75e-6, "头发丝", "data", "75 µm"), (7e-3, "QFN 封装", "ctl", "7 mm")],
            [(6.5e-9, "一片鳍", "comb", "6.5 nm"), (193e-9, "深紫外光", "hot", "193 nm"), (20e-6, "键合线", "ctl", "20 µm"), (0.36e-3, "五级流水处理器", "seq", ""), (0.2, "晶圆", "mem", "200 mm")])


@gen("formulas_ruler")
def formulas_ruler(pg, pos, kw, cap):
    """对数尺：每一格是十倍。名字写在尺子里面，引线从上下两边出去；挨得近的，左边的站得高，引线就不会穿过别人的字。"""
    length = pos[:1] == ["length"]
    x0, dec, lo, y1, y2 = 36, 78.0, -10 if length else -11, 150, 176
    f = Fig(852, 312)
    f.rect(x0, y1, 10 * dec, y2 - y1, cls="f-box", rx=6)
    for k, s in enumerate(["0.1 nm", "1 nm", "10 nm", "100 nm", "1 µm", "10 µm", "100 µm", "1 mm", "10 mm", "100 mm"] if length else
                          ["10 ps", "100 ps", "1 ns", "10 ns", "100 ns", "1 µs", "10 µs", "100 µs", "1 ms", "10 ms"]):
        if k:
            f.line(x0 + k * dec, y1, x0 + k * dec, y2, width=1.2)
        f.text(x0 + k * dec + 7, (y1 + y2) / 2, s, size=11.5, anchor="start", mono=True)
    got = {k: measured(pg, k) for k in ("fo4", "dff", "ice_reg", "alu", "ecp_pipe")}
    up, down = [(1e-9, "桌面处理器的 L1", "mem"), (62e-9, "DRAM 随机读", "mem"), (1 / 115200, "串口的一位", "data"), (1 / 60, "屏幕的一帧", "data")], []
    if got["fo4"]:
        up.append((got["fo4"]["ps"] * 1e-12, "一级门（FO4）", "comb"))
    if got["dff"]:
        up.append((max(got["dff"]["up"], got["dff"]["down"]) * 1e-9, "触发器：时钟到输出", "seq"))
    if got["ice_reg"]:
        down.append((got["ice_reg"]["ns"] * 1e-9, "iCE40：寄存器到寄存器", "seq"))
    if got["alu"]:
        down.append((got["alu"]["ps"] * 1e-12, "32 位 ALU，按面积综合", "comb"))
    if got["ecp_pipe"]:
        down.append((1e-6 / got["ecp_pipe"]["mhz"], "五级流水在 ECP5 上的一个周期", "ctl"))
    if length:
        side = measured(pg, "gds")
        up, down = _lengths()
        down = [(math.sqrt(side["mm2"]) * 1e-3, n, r, f"{math.sqrt(side['mm2']):.2f} mm") if n == "五级流水处理器" and side else (t, n, r, s) for t, n, r, s in down if side or n != "五级流水处理器"]
    for marks, edge, sign in ((up, y1, -1), (down, y2, 1)):
        marks.sort()
        xs = [x0 + (math.log10(t) - lo) * dec for t, *_ in marks]
        level: dict[int, int] = {}
        for i in reversed(range(len(marks))):
            reach = xs[i] + 7 + tw(marks[i][1], 12.4) + 10
            level[i] = max([level[j] + 1 for j in range(i + 1, len(marks)) if xs[j] < reach], default=0)
        for i, (t, name, role, *said) in enumerate(marks):
            mid = edge + sign * (30 + 42 * level[i])
            f.line(xs[i], edge, xs[i], mid + sign * 15, role=role, width=1.6)
            f.dot(xs[i], edge, role=role, r=4)
            f.text(xs[i] + 7, mid, f"{name}\n{said[0] if said else F.show(t, 'time', '')}", size=12.4, anchor="start", lh=1.35)
    pg.warns += [f"formulas_ruler：{s}" for s in f.lint()]
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="formulas_ruler_length" if length else "formulas_ruler", src="实测与公开数据")
