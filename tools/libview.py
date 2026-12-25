"""看标准单元库的 Liberty（.lib）文件：单元统计、时序单元、单个单元的时序表、三个工艺角对比，以及查表插值。

    python3 tools/libview.py census  [LIB]          库名、单位、工作条件、各类单元的个数
    python3 tools/libview.py seq     [LIB]          每种时序单元一行（触发器 / 锁存器 / 时钟门控）
    python3 tools/libview.py cell    NAME [LIB]     一个单元：面积、引脚、时序弧、约束、一张完整的 cell_rise 表
    python3 tools/libview.py text    NAME [LIB]     这个单元在 .lib 里的原文（长表和功耗部分略去）
    python3 tools/libview.py delay   NAME [LIB] --slew 0.1 --load 0.01 [--arc A:Y] [--edge rise|fall]
                                                    查延迟表并插值，每一步都写出来（单位 ns、pF）
    python3 tools/libview.py corners NAME           同一个单元在 tt / ss / ff 三个工艺角的关键数字

LIB 可以写 tt / ss / ff（所选工艺库的三个工艺角），也可以写 .lib 文件路径；不写就是 tt。
--pdk 选工艺库：sky130（默认）、ics55 或 ihp，见 tools/pdks.py。
NAME 可以写短名（nand2_1、NAND2X1）或全名（sky130_fd_sc_hd__nand2_1、NAND2X1_9TSVT）。
每个子命令都可以加 --json，输出给程序读的 JSON。

文件先用 python3 tools/setup.py --pdk 下载。这里只用标准库：一个真正的 Liberty 词法 + 语法分析器
（嵌套的组、简单属性、复合属性、带 \\ 续行的字符串、/* */ 注释）。十几 MB 的 .lib 第一次解析要几秒，
解析出的摘要存进 build/libcache/<文件名>.<大小>.<修改时间>.json，之后直接读缓存。
"""
from __future__ import annotations

import argparse
import bisect
import json
import os
import re
import sys
import time
import unicodedata
from collections import deque
from pathlib import Path

import pdks

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "build" / "libcache"
CACHE_VERSION = 5
P = pdks.get("sky130")          # 当前选的工艺库；main() 按 --pdk 改

KIND_LABEL = {"comb": "组合逻辑", "ff": "触发器", "latch": "锁存器", "cg": "时钟门控", "other": "其他"}
KIND_ORDER = ["comb", "ff", "latch", "cg", "other"]

DELAY_TYPES = {"combinational", "combinational_rise", "combinational_fall", "three_state_enable",
               "three_state_disable", "three_state_enable_rise", "three_state_enable_fall",
               "three_state_disable_rise", "three_state_disable_fall", "rising_edge", "falling_edge",
               "preset", "clear"}
TYPE_LABEL = {
    "combinational": "组合", "combinational_rise": "组合，只管上升", "combinational_fall": "组合，只管下降", "rising_edge": "上升沿触发 → 输出", "falling_edge": "下降沿触发 → 输出",
    "clear": "异步清零 → 输出", "preset": "异步置位 → 输出",
    "three_state_enable": "三态打开", "three_state_disable": "三态关闭",
    "setup_rising": "建立（上升沿）", "setup_falling": "建立（下降沿）",
    "hold_rising": "保持（上升沿）", "hold_falling": "保持（下降沿）",
    "recovery_rising": "恢复（上升沿）", "recovery_falling": "恢复（下降沿）",
    "removal_rising": "移除（上升沿）", "removal_falling": "移除（下降沿）",
    "min_pulse_width": "最小脉宽", "minimum_period": "最小周期",
}
VAR_LABEL = {
    "input_net_transition": "输入转换时间", "total_output_net_capacitance": "输出负载",
    "related_pin_transition": "相对引脚转换时间", "constrained_pin_transition": "本引脚转换时间",
    "input_transition_time": "输入转换时间",
}


# ───────────────────────────── 词法 + 语法分析 ─────────────────────────────

class LibertyError(Exception):
    pass


_TOKEN = re.compile(
    r'(\s+|\\\r?\n)'                 # 1 空白；字符串外的 \ + 换行是续行
    r'|(/\*.*?\*/|//[^\n]*)'         # 2 注释
    r'|("(?:[^"\\]|\\.)*")'          # 3 字符串（\ 续行也在里面）
    r'|([{}();:,])'                  # 4 标点
    r'|([^\s{}();:,"\\]+)'           # 5 单词 / 数字
    r'|(.)',                         # 6 其他：报错
    re.S)
_CONT = re.compile(r'\\\r?\n')


class Lexer:
    """把文本切成 (种类, 值, 位置)；种类是 'w'（单词）、's'（字符串）、标点本身或 'eof'。"""

    def __init__(self, text: str, name: str):
        self.text, self.name = text, name
        self._it = self._scan()
        self._buf: deque = deque()

    def _scan(self):
        for m in _TOKEN.finditer(self.text):
            g = m.lastindex
            if g <= 2:
                continue
            if g == 3:
                s = m.group(3)[1:-1]
                if "\\" in s:
                    s = _CONT.sub("", s).replace('\\"', '"')
                yield ("s", s, m.start())
            elif g == 4:
                yield (m.group(4), m.group(4), m.start())
            elif g == 5:
                yield ("w", m.group(5), m.start())
            else:
                raise self.error(m.start(), f"无法识别的字符 {m.group(6)!r}")
        yield ("eof", None, len(self.text))

    def peek(self, k: int = 0):
        while len(self._buf) <= k:
            self._buf.append(next(self._it))
        return self._buf[k]

    def next(self):
        return self._buf.popleft() if self._buf else next(self._it)

    def error(self, pos: int, msg: str) -> LibertyError:
        line = self.text.count("\n", 0, pos) + 1
        return LibertyError(f"{self.name}:{line}: {msg}")


class Group:
    """一个 Liberty 组：type (args) { 简单属性；复合属性；子组 }。"""
    __slots__ = ("type", "args", "attrs", "complex", "groups")

    def __init__(self, gtype: str, args: list[str]):
        self.type, self.args = gtype, args
        self.attrs: dict[str, str] = {}
        self.complex: dict[str, list[list[str]]] = {}
        self.groups: list[Group] = []

    def sub(self, *types: str) -> list["Group"]:
        return [g for g in self.groups if g.type in types]


def _attr_value(lx: Lexer) -> str:
    parts: list[str] = []
    while True:
        kind, val, _ = lx.peek()
        if kind in (";", "}", "eof"):
            break
        if parts and kind in ("w", "s") and lx.peek(1)[0] in (":", "("):
            break                                        # 少了分号，下一条语句已经开始
        parts.append(val)
        lx.next()
    if lx.peek()[0] == ";":
        lx.next()
    return " ".join(parts)


def _args(lx: Lexer, pos: int) -> list[str]:
    args: list[str] = []
    cur: list[str] = []
    while True:
        kind, val, p = lx.next()
        if kind == ")":
            break
        if kind == "eof":
            raise lx.error(pos, "括号没有闭合")
        if kind == ",":
            args.append(" ".join(cur))
            cur = []
        else:
            cur.append(val)
    if cur or args:
        args.append(" ".join(cur))
    return args


def _statements(lx: Lexer, group: Group, hook, depth: int) -> None:
    while True:
        kind, val, pos = lx.next()
        if kind == "}":
            if depth == 0:
                raise lx.error(pos, "多余的 }")
            return
        if kind == "eof":
            if depth:
                raise lx.error(pos, f"组 {group.type} 没有闭合")
            return
        if kind == ";":
            continue
        if kind != "w":
            raise lx.error(pos, f"这里应该是属性名或组名，却是 {val!r}")
        k2, v2, p2 = lx.next()
        if k2 == ":":
            group.attrs[val] = _attr_value(lx)
        elif k2 == "(":
            args = _args(lx, p2)
            if lx.peek()[0] == "{":
                lx.next()
                sub = Group(val, args)
                _statements(lx, sub, hook, depth + 1)
                if not (hook and hook(sub, depth + 1)):
                    group.groups.append(sub)
            else:
                if lx.peek()[0] == ";":
                    lx.next()
                group.complex.setdefault(val, []).append(args)
        else:
            raise lx.error(p2, f"{val} 后面应该是 ':' 或 '('，却是 {v2!r}")


def parse(text: str, name: str = "<lib>", hook=None) -> Group:
    """解析整个文件，返回一个虚拟的根组。hook(group, depth) 返回真时，这个组不挂到父组上。"""
    root = Group("<root>", [])
    _statements(Lexer(text, name), root, hook, 0)
    return root


# ───────────────────────────── 摘要（存进缓存的内容） ─────────────────────────────

def _num(s):
    if s is None:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _floats(s: str) -> list[float]:
    return [float(x) for x in s.replace("\n", " ").split(",") if x.strip()]


def _table(t: Group, templates: dict) -> dict | None:
    if "values" not in t.complex:
        return None
    tname = t.args[0] if t.args else ""
    tp = templates.get(tname, {})
    idx1 = _floats(t.complex["index_1"][0][0]) if "index_1" in t.complex else tp.get("idx1", [])
    idx2 = _floats(t.complex["index_2"][0][0]) if "index_2" in t.complex else tp.get("idx2", [])
    rows = [_floats(r) for r in t.complex["values"][0]]
    flat = [x for r in rows for x in r]
    if not flat:
        return None
    i = (len(rows) - 1) // 2
    j = (len(rows[i]) - 1) // 2
    if len(rows) == 1 and not idx2:            # 一维表：一行，沿 index_1
        at = [idx1[j] if j < len(idx1) else None, None]
    else:
        at = [idx1[i] if i < len(idx1) else None, idx2[j] if j < len(idx2) else None]
    return {"template": tname, "var1": tp.get("var1"), "var2": tp.get("var2"),
            "idx1": idx1, "idx2": idx2, "min": min(flat), "max": max(flat),
            "mid": rows[i][j], "mid_pos": [i, j], "mid_index": at, "rows": rows}


def _seqgroup(g: Group) -> dict:
    d = {"type": g.type, "vars": g.args}
    d.update(g.attrs)
    return d


def summarize_cell(g: Group, templates: dict, prof: dict) -> dict:
    name = g.args[0] if g.args else "?"
    short = pdks.short_of(prof, name)
    base, drive = pdks.split_drive(prof, short)
    seq = {t: [_seqgroup(s) for s in g.sub(t)] for t in ("ff", "ff_bank", "latch", "latch_bank", "statetable")}
    c = {"name": name, "short": short, "base": base, "drive": drive,
         "area": _num(g.attrs.get("area")), "leakage": _num(g.attrs.get("cell_leakage_power")),
         "footprint": g.attrs.get("cell_footprint"), "dont_use": g.attrs.get("dont_use"),
         "clock_gating": g.attrs.get("clock_gating_integrated_cell"),
         "ff": seq["ff"] + seq["ff_bank"], "latch": seq["latch"] + seq["latch_bank"],
         "statetable": seq["statetable"], "test_cell": bool(g.sub("test_cell")),
         "pg_pins": [], "pins": [], "arcs": [], "grid": None}
    for pg in g.sub("pg_pin"):
        c["pg_pins"].append({"name": pg.args[0] if pg.args else "?", "pg_type": pg.attrs.get("pg_type")})
    pins = list(g.sub("pin"))
    for b in g.sub("bus", "bundle"):
        pins += b.sub("pin")
    for p in pins:
        a = p.attrs
        for pname in p.args or ["?"]:
            c["pins"].append({
                "name": pname, "direction": a.get("direction"),
                "capacitance": _num(a.get("capacitance")),
                "rise_capacitance": _num(a.get("rise_capacitance")),
                "fall_capacitance": _num(a.get("fall_capacitance")),
                "function": a.get("function"), "state_function": a.get("state_function"),
                "three_state": a.get("three_state"), "clock": a.get("clock") == "true",
                "max_capacitance": _num(a.get("max_capacitance")),
                "max_transition": _num(a.get("max_transition")),
                "signal_type": a.get("signal_type"),
            })
        for t in p.sub("timing"):
            ta = t.attrs
            arc = {"pin": p.args[0] if p.args else "?", "related_pin": ta.get("related_pin", ""),
                   "type": ta.get("timing_type", "combinational"), "sense": ta.get("timing_sense"),
                   "when": ta.get("when"), "tables": {}}
            for tab in t.groups:
                s = _table(tab, templates)
                if s:
                    arc["tables"][tab.type] = s
            if c["grid"] is None and arc["type"] in DELAY_TYPES and "cell_rise" in arc["tables"]:
                cr = arc["tables"]["cell_rise"]
                c["grid"] = {"pin": arc["pin"], "related_pin": arc["related_pin"], "when": arc["when"],
                             "type": arc["type"], "idx1": cr["idx1"], "idx2": cr["idx2"],
                             "var1": cr["var1"], "var2": cr["var2"], "values": cr["rows"]}
            c["arcs"].append(arc)
    has_func = any((p["function"] or p["state_function"]) for p in c["pins"]
                   if p["direction"] in ("output", "inout"))
    if c["clock_gating"]:
        c["kind"] = "cg"
    elif c["ff"]:
        c["kind"] = "ff"
    elif c["latch"]:
        c["kind"] = "latch"
    elif has_func:
        c["kind"] = "comb"
    else:
        c["kind"] = "other"
    return c


def summarize_library(path: Path) -> dict:
    prof = pdks.which(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    templates: dict[str, dict] = {}
    cells: list[dict] = []

    def hook(g: Group, depth: int) -> bool:
        if depth == 2 and g.type in ("lu_table_template", "power_lut_template"):
            templates[g.args[0] if g.args else ""] = {
                "var1": g.attrs.get("variable_1"), "var2": g.attrs.get("variable_2"),
                "idx1": _floats(g.complex["index_1"][0][0]) if "index_1" in g.complex else [],
                "idx2": _floats(g.complex["index_2"][0][0]) if "index_2" in g.complex else []}
            return False
        if depth == 2 and g.type == "cell":
            cells.append(summarize_cell(g, templates, prof))
            return True                         # 单元摘要已经取走，不必留着整棵树
        return False

    root = parse(text, path.name, hook)
    libs = root.sub("library")                  # 根下面应该正好是一个 library 组
    if not libs:
        raise LibertyError(f"{path}: 没有 library 组")
    lib = libs[0]
    a = lib.attrs
    clu = lib.complex.get("capacitive_load_unit", [[]])[0]
    units = {"time": a.get("time_unit"), "voltage": a.get("voltage_unit"), "current": a.get("current_unit"),
             "leakage_power": a.get("leakage_power_unit"), "resistance": a.get("pulling_resistance_unit"),
             "capacitance": (f"{float(clu[0]):g}{clu[1]}" if len(clu) == 2 else None)}
    opcond = [{"name": g.args[0] if g.args else "", "process": _num(g.attrs.get("process")),
               "voltage": _num(g.attrs.get("voltage")), "temperature": _num(g.attrs.get("temperature")),
               "tree_type": g.attrs.get("tree_type")} for g in lib.sub("operating_conditions")]
    nom = {k: _num(a.get(f"nom_{k}")) for k in ("process", "voltage", "temperature")}
    return {"version": CACHE_VERSION, "pdk": prof["key"], "library": lib.args[0] if lib.args else "", "file": str(path),
            "delay_model": a.get("delay_model"), "units": units, "operating_conditions": opcond,
            "default_operating_conditions": a.get("default_operating_conditions"), "nom": nom,
            "templates": templates, "cells": cells}


def load(path: Path) -> dict:
    st = path.stat()
    CACHE.mkdir(parents=True, exist_ok=True)
    cache = CACHE / f"{path.name}.{st.st_size}.{int(st.st_mtime)}.json"
    if cache.exists():
        try:
            data = json.loads(cache.read_text())
            if data.get("version") == CACHE_VERSION:
                data["file"] = str(path)
                return data
        except (OSError, ValueError):
            pass
    t0 = time.time()
    if sys.stderr.isatty():
        print(f"解析 {path.name}（{st.st_size / 2**20:.1f} MB，只在第一次；55 nm 的库有一百多 MB，要等半分多钟）…", file=sys.stderr, flush=True)
    data = summarize_library(path)
    tmp = cache.with_name(f"{cache.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    os.replace(tmp, cache)
    if sys.stderr.isatty():
        print(f"  {len(data['cells'])} 个单元，用时 {time.time() - t0:.1f} s；摘要缓存在 {cache.relative_to(ROOT)}", file=sys.stderr)
    return data


def resolve_lib(arg: str | None) -> Path:
    tag = arg or "tt"
    if tag in P["corners"]:
        p = pdks.corner_file(P, tag)
    else:
        p = Path(tag)
        if not p.exists() and (ROOT / tag).exists():
            p = ROOT / tag
    if not p.exists():
        sys.exit(f"找不到 Liberty 文件：{p}\n先运行 {P['setup']} 下载 {P['label']} 的标准单元库。")
    return p.resolve()


def find_cell(lib: dict, name: str) -> tuple[dict, str | None]:
    by = {c["name"]: c for c in lib["cells"]}
    for n in (name, pdks.full_of(P, name)):
        if n in by:
            return by[n], None
    short = pdks.short_of(P, name)
    same = sorted((c for c in lib["cells"] if c["base"] == short), key=lambda c: c["drive"] or 0)
    if same:
        return same[0], f"{name} 没有写驱动强度，取最小的 {same[0]['short']}（共有 " + \
            "、".join(c["short"] for c in same) + "）"
    near = [c["short"] for c in lib["cells"] if short in c["short"]][:12]
    sys.exit(f"库 {lib['library']} 里没有单元 {name}" + (f"；相近的有：{' '.join(near)}" if near else ""))


# ───────────────────────────── 输出小工具 ─────────────────────────────

def dwidth(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)


def pad(s: str, w: int, right: bool = False) -> str:
    fill = " " * max(0, w - dwidth(s))
    return fill + s if right else s + fill


def table(headers: list[str], rows: list[list], right: set[int] = frozenset(), indent: str = "  ") -> str:
    cells = [[("" if v is None else str(v)) for v in r] for r in rows]
    widths = [max([dwidth(h)] + [dwidth(r[i]) for r in cells]) for i, h in enumerate(headers)]
    out = [indent + "  ".join(pad(h, widths[i], i in right) for i, h in enumerate(headers)).rstrip()]
    out.append(indent + "  ".join("-" * w for w in widths))
    for r in cells:
        out.append(indent + "  ".join(pad(v, widths[i], i in right) for i, v in enumerate(r)).rstrip())
    return "\n".join(out)


def f4(v) -> str:
    return "" if v is None else f"{v:.4f}"


def g4(v) -> str:
    return "" if v is None else f"{v:.4g}"


def rng(lo, hi) -> str:
    return f"{lo:.4f} … {hi:.4f}"


def us(unit: str | None) -> str:
    """库头里的单位写成 "1ns"、"1pf"：去掉前面的 1，pf 写成 pF。"""
    s = re.sub(r"^1(?=[A-Za-z])", "", unit or "")
    return {"pf": "pF", "ff": "fF"}.get(s, s)


def unit_of(lib: dict, var: str | None) -> str:
    if not var:
        return ""
    if "capacitance" in var:
        return us(lib["units"]["capacitance"])
    if "transition" in var:
        return us(lib["units"]["time"])
    return ""


def var_label(var: str | None) -> str:
    return VAR_LABEL.get(var or "", var or "")


def shown(path: str) -> str:
    p = Path(path)
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


# ───────────────────────────── census ─────────────────────────────

def census(lib: dict) -> dict:
    kinds = []
    funcs_all = set()
    for k in KIND_ORDER:
        cs = [c for c in lib["cells"] if c["kind"] == k]
        fs = sorted({c["base"] for c in cs})
        funcs_all |= {(k, f) for f in fs}
        kinds.append({"kind": k, "label": KIND_LABEL[k], "cells": len(cs), "functions": len(fs),
                      "function_names": fs})
    ge = next((c for c in lib["cells"] if c["short"] == P["nand"]), None)
    return {"library": lib["library"], "file": lib["file"], "delay_model": lib["delay_model"],
            "ge_cell": P["nand"], "ge_area": ge["area"] if ge else None,
            "units": lib["units"], "operating_conditions": lib["operating_conditions"],
            "default_operating_conditions": lib["default_operating_conditions"], "nom": lib["nom"],
            "cells": len(lib["cells"]), "functions": len({f for _, f in funcs_all}),
            "kinds": kinds}


def print_census(d: dict) -> None:
    u = d["units"]
    print(f"库名      {d['library']}")
    print(f"文件      {shown(d['file'])}")
    print(f"延迟模型  {d['delay_model']}")
    print(f"单位      时间 {u['time']}，电容 {u['capacitance']}，电压 {u['voltage']}，漏电 {u['leakage_power']}；面积照惯例是 µm²")
    for oc in [o for o in d["operating_conditions"] if None not in (o["process"], o["voltage"], o["temperature"])]:
        mark = "（默认）" if oc["name"] == d["default_operating_conditions"] else ""
        print(f"工作条件  {oc['name']}{mark}：process {oc['process']:g}，voltage {oc['voltage']:g} V，"
              f"temperature {oc['temperature']:g} °C")
    print(f"单元总数  {d['cells']}（去掉表示驱动强度的后缀后是 {d['functions']} 种功能）")
    if d["ge_area"]:
        print(f"门当量    1 GE = 最小的两输入与非门 {d['ge_cell']} 的面积 = {d['ge_area']:g} µm²")
    print()
    rows = []
    for k in d["kinds"]:
        names = k["function_names"]
        ex = " ".join(names[:8]) + (" …" if len(names) > 8 else "")
        rows.append([k["label"], k["cells"], k["functions"], ex])
    rows.append(["合计", d["cells"], sum(k["functions"] for k in d["kinds"]), ""])
    print(table(["种类", "单元数", "功能数", "功能（前几个）"], rows, right={1, 2}, indent=""))
    other = next(k for k in d["kinds"] if k["kind"] == "other")
    if other["function_names"]:
        print(f"\n其他（没有任何输出功能）：{' '.join(other['function_names'])}")
    print("\n判别：时钟门控 = 有 clock_gating_integrated_cell 属性；触发器 = 有 ff 组；锁存器 = 有 latch 组；"
          "\n      组合逻辑 = 输出引脚有 function；其他 = 以上都没有。")


# ───────────────────────────── seq ─────────────────────────────

def _edge(expr: str | None, rising: str, falling: str) -> str:
    if not expr:
        return ""
    e = expr.strip()
    if re.fullmatch(r"!\s*\w+", e):
        return f"{falling} {e}"
    if re.fullmatch(r"\w+", e):
        return f"{rising} {e}"
    return e


def seq_row(c: dict) -> dict:
    pins = {p["name"] for p in c["pins"]}
    outs = [p for p in c["pins"] if p["direction"] == "output"]
    if c["kind"] == "ff":
        g = c["ff"][0]
        clock = _edge(g.get("clocked_on"), "上升沿", "下降沿")
        clock_expr = g.get("clocked_on")
    elif c["kind"] == "latch":
        g = c["latch"][0]
        clock = _edge(g.get("enable"), "高电平", "低电平")
        clock_expr = g.get("enable")
    else:                                               # 时钟门控
        g = {}
        cg = c["clock_gating"] or ""
        clk = next((p["name"] for p in c["pins"] if p["clock"]), "")
        clock = ("上升沿 " if "posedge" in cg else "下降沿 " if "negedge" in cg else "") + clk
        clock_expr = cg
    nxt = g.get("next_state") or g.get("data_in") or ""
    state = (g.get("vars") or [""])[0]
    inv_state = (g.get("vars") or ["", ""])[1] if len(g.get("vars") or []) > 1 else None
    words = set(re.findall(r"\w+", nxt))
    scan = bool(words & {"SCD", "SCE", "SI", "SE"}) or c["test_cell"] or \
        any(p["signal_type"] in ("test_scan_in", "test_scan_enable") for p in c["pins"])
    if c["kind"] == "cg":
        scan = scan or "SCE" in pins
    enable = c["kind"] == "ff" and (state in words or "DE" in pins)
    inverted = any(p["name"] in ("QN", "Q_N") for p in outs) or \
        any(inv_state and (p["function"] or "").strip() == inv_state for p in outs)
    return {"function": c["base"], "cell": c["short"], "full_name": c["name"], "area": c["area"],
            "kind": c["kind"], "kind_label": KIND_LABEL[c["kind"]], "clock": clock, "clock_expr": clock_expr,
            "next_state": nxt or None, "clear": g.get("clear"), "preset": g.get("preset"),
            "async_reset": bool(g.get("clear")), "async_set": bool(g.get("preset")),
            "enable": enable, "scan": scan, "inverted_output": inverted,
            "outputs": [p["name"] for p in outs]}


def seq(lib: dict) -> dict:
    groups: dict[str, list[dict]] = {}
    for c in lib["cells"]:
        if c["kind"] in ("ff", "latch", "cg"):
            groups.setdefault(c["base"], []).append(c)
    rows = []
    for base, cs in groups.items():
        cs.sort(key=lambda c: c["drive"] or 0)
        r = seq_row(cs[0])
        r["drives"] = [c["drive"] for c in cs]
        rows.append(r)
    order = {"ff": 0, "latch": 1, "cg": 2}
    rows.sort(key=lambda r: (order[r["kind"]], r["function"]))
    return {"library": lib["library"], "file": lib["file"], "area_unit": "µm²（Liberty 未声明，按惯例）",
            "rows": rows}


def print_seq(d: dict) -> None:
    print(f"{d['library']}：每种时序功能一行，列的是最小号")
    rows, special = [], [r["cell"] for r in d["rows"] if r["cell"].startswith("lpflow")]
    for r in d["rows"]:
        if r["cell"] in special:
            continue
        has = [name for name, on in (("异步复位", r["async_reset"]), ("异步置位", r["async_set"]), ("使能", r["enable"]), ("扫描", r["scan"]), ("反相输出", r["inverted_output"])) if on]
        rows.append([r["cell"], f4(r["area"]), r["kind_label"], r["clock"], " ".join(str(x) for x in r["drives"]), "、".join(has)])
    print(table(["单元", "面积 µm²", "种类", "什么时候动作", "大小号", "另外带着"], rows, right={1}, indent=""))
    n = {k: sum(1 for r in d["rows"] if r["kind"] == k) for k in ("ff", "latch", "cg")}
    print(f"\n触发器 {n['ff']} 种，锁存器 {n['latch']} 种，时钟门控 {n['cg']} 种" + (f"（没有列出低功耗设计专用的 {'、'.join(special)}）" if special else ""))


# ───────────────────────────── cell ─────────────────────────────

def arc_groups(c: dict) -> list[dict]:
    """把同一 (related_pin, pin, timing_type) 的几个 timing 组（不同 when 条件）合成一行。"""
    out: dict[tuple, dict] = {}
    for a in c["arcs"]:
        key = (a["related_pin"], a["pin"], a["type"])
        g = out.get(key)
        if g is None:
            g = out[key] = {"related_pin": a["related_pin"], "pin": a["pin"], "type": a["type"],
                            "senses": [], "whens": [], "count": 0, "tables": {}}
        g["count"] += 1
        if a["sense"] and a["sense"] not in g["senses"]:
            g["senses"].append(a["sense"])
        if a["when"]:
            g["whens"].append(a["when"])
        for k, t in a["tables"].items():
            s = g["tables"].get(k)
            if s is None:
                g["tables"][k] = {"min": t["min"], "max": t["max"], "idx1": t["idx1"], "idx2": t["idx2"],
                                  "var1": t["var1"], "var2": t["var2"]}
            else:
                s["min"], s["max"] = min(s["min"], t["min"]), max(s["max"], t["max"])
                if t["idx1"] and s["idx1"] and t["idx1"] != s["idx1"]:
                    s["idx1"] = sorted(set(s["idx1"]) | set(t["idx1"]))
                if t["idx2"] and s["idx2"] and t["idx2"] != s["idx2"]:
                    s["idx2"] = sorted(set(s["idx2"]) | set(t["idx2"]))
    return list(out.values())


def cell_info(lib: dict, name: str) -> dict:
    c, note = find_cell(lib, name)
    groups = arc_groups(c)
    return {"library": lib["library"], "file": lib["file"], "units": lib["units"], "note": note,
            "cell": c, "delay_arcs": [g for g in groups if g["type"] in DELAY_TYPES],
            "constraints": [g for g in groups if g["type"] not in DELAY_TYPES]}


def _rf(g: dict, rise: str, fall: str) -> tuple[str, str]:
    t = g["tables"]
    r = rng(t[rise]["min"], t[rise]["max"]) if rise in t else "-"
    f = rng(t[fall]["min"], t[fall]["max"]) if fall in t else "-"
    return r, f


def _dims(t: dict) -> str:
    return f"{len(t['idx1'])} × {len(t['idx2'])}" if t["idx2"] else f"{len(t['idx1'])} 个点"


def print_cell(d: dict) -> None:
    c, u = d["cell"], d["units"]
    tu, cu = us(u["time"]), us(u["capacitance"])
    if d["note"]:
        print(f"（{d['note']}）")
    print(f"单元      {c['name']}（{KIND_LABEL[c['kind']]}），库 {d['library']}")
    print(f"面积      {f4(c['area'])} µm²")
    if c["leakage"] is not None:
        print(f"漏电功耗  {g4(c['leakage'])} {us(u['leakage_power'])}")
    for s in c["ff"] + c["latch"]:
        attrs = "，".join(f"{k} : {v}" for k, v in s.items() if k not in ("type", "vars"))
        print(f"{s['type']} 组{' ' * (6 - len(s['type']))} {attrs}")
    for s in c["statetable"]:
        print(f"statetable ({', '.join(s['vars'])})  table : {s.get('table')}")
    if c["clock_gating"]:
        print(f"时钟门控  clock_gating_integrated_cell : {c['clock_gating']}")
    print("\n引脚")
    rows = []
    for p in c["pins"]:
        cap = f"{p['capacitance'] * 1000:.2f}" if p["capacitance"] is not None and p["direction"] != "output" else ""
        fn = p["function"] or (f"state_function: {p['state_function']}" if p["state_function"] else "")
        if p["three_state"]:
            fn += f"（three_state: {p['three_state']}）"
        rows.append([p["name"], {"input": "输入", "output": "输出", "inout": "双向", "internal": "内部"}.get(p["direction"], p["direction"]), cap, fn, "时钟" if p["clock"] else ""])
    print(table(["引脚", "方向", "输入电容（fF）", "功能", ""], rows, right={2}))
    if c["pg_pins"]:
        print("  电源引脚：" + "，".join(f"{p['name']}" for p in c["pg_pins"]))

    if d["delay_arcs"]:
        print(f"\n时序弧：从哪个引脚到哪个引脚，延迟是多少（{tu}，整张表里的最小 … 最大）")
        rows = []
        for g in d["delay_arcs"]:
            r, f = _rf(g, "cell_rise", "cell_fall")
            rows.append([f"{g['related_pin']} → {g['pin']}", TYPE_LABEL.get(g["type"], g["type"]), r, f])
        print(table(["弧", "类型", "输出上升", "输出下降"], rows, right={2, 3}))
        t = next((g["tables"][k] for g in d["delay_arcs"] for k in ("cell_rise", "cell_fall") if k in g["tables"]), None)
        if t and t["idx2"]:
            print(f"  每条弧是一张 {_dims(t)} 的表：输入转换时间 {t['idx1'][0]:g} … {t['idx1'][-1]:g} {tu}，输出负载 {t['idx2'][0]:g} … {t['idx2'][-1]:.4g} {cu}")
    if d["constraints"]:
        print(f"\n约束（{tu}，整张表里的最小 … 最大）")
        rows = []
        for g in d["constraints"]:
            r, f = _rf(g, "rise_constraint", "fall_constraint")
            rows.append([g["pin"], TYPE_LABEL.get(g["type"], g["type"]) + ("" if g["related_pin"] == g["pin"] else f"，相对 {g['related_pin']}"), r, f])
        print(table(["引脚", "约束", "引脚上升", "引脚下降"], rows, right={2, 3}))
    gr = c["grid"]
    if gr and c["kind"] == "comb":
        print(f"\n{gr['related_pin']} → {gr['pin']}，输出上升的完整延迟表（{tu}" + (f"，条件 {gr['when']}" if gr["when"] else "") + f"）：竖着是输入转换时间（{tu}），横着是输出负载（{cu}）")
        head = [""] + [f"{x:.4g}" for x in gr["idx2"]]
        rows = [[f"{gr['idx1'][i]:.4g}"] + [f"{v:.4f}" for v in row] for i, row in enumerate(gr["values"])]
        print(table(head, rows, right=set(range(len(head)))))


# ───────────────────────────── text：原文 ─────────────────────────────

def raw_text(path: Path, full: str) -> list[str]:
    """一个单元在 .lib 里的原文。只留得下来看的部分：功耗表整组略去，时序表只留开头的坐标和第一行数值。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'^[ \t]*cell\s*\(\s*"?' + re.escape(full) + r'"?\s*\)\s*\{', text, re.M)
    if not m:
        sys.exit(f"{path.name} 里没有 {full}")
    depth, out, skip = 0, [], None
    lines = iter(text[m.start():].split("\n"))
    for line in lines:
        bare = re.sub(r'"[^"]*"', '""', line)
        opens, closes = bare.count("{"), bare.count("}")
        g = re.match(r"\s*(\w+)\s*\(", bare)
        if skip is None and opens and g and g.group(1) in ("internal_power", "leakage_power", "pg_pin", "receiver_capacitance"):
            skip, name = depth, g.group(1)
        if skip is None and line.strip():
            t = line.rstrip().replace("\t", "    ")
            while t.rstrip().endswith("\\"):                    # 续行接成一行，太长的截断
                t = t.rstrip()[:-1].rstrip() + " " + next(lines, "").strip()
            out.append(re.sub(r"(\d+\.\d*?[1-9])0+\b|(\d+)\.0+\b", lambda k: k.group(1) or k.group(2), t))
        depth += opens - closes
        if skip is not None and depth <= skip:
            if not out[-1].strip().startswith("… " + name):
                out.append(" " * (4 * depth + 4) + f"… {name} 略 …")
            skip = None
        if depth <= 0:
            break
    ind = min(len(t) - len(t.lstrip()) for t in out)
    return [t[ind:] for t in out]


def print_text(path: Path, full: str) -> None:
    print(f"{shown(str(path))}（末尾多余的 0 已去掉）")
    for t in raw_text(path, full):
        print(t if len(t) <= 88 else t[:86] + "…")


# ───────────────────────────── delay：查表、插值 ─────────────────────────────

def _segment(xs: list[float], x: float) -> int:
    """x 落在 xs 的哪两点之间；超出两端时取最靠边的一段（按它外推，时序工具也这样做）。"""
    return max(0, min(bisect.bisect_right(xs, x) - 1, len(xs) - 2))


def delay_steps(lib: dict, name: str, slew: float, load: float, arc: str | None, edge: str) -> dict:
    c, note = find_cell(lib, name)
    arcs = [a for a in c["arcs"] if a["type"] in DELAY_TYPES and f"cell_{edge}" in a["tables"]]
    if arc:
        src, _, dst = arc.partition(":")
        arcs = [a for a in arcs if a["related_pin"] == src and (not dst or a["pin"] == dst)]
    if not arcs:
        sys.exit(f"{c['short']} 没有这条时序弧：{arc or ''} {edge}")
    a = arcs[0]
    out = {"cell": c["short"], "arc": [a["related_pin"], a["pin"]], "when": a["when"], "edge": edge, "slew": slew, "load": load,
           "units": lib["units"], "note": note, "library": lib["library"]}
    for key, tab in (("delay", f"cell_{edge}"), ("transition", f"{edge}_transition")):
        t = a["tables"].get(tab)
        if not t:
            continue
        xs, ys, v = t["idx1"], t["idx2"], t["rows"]
        i, j = _segment(xs, slew), _segment(ys, load)
        fy = (load - ys[j]) / (ys[j + 1] - ys[j])
        fx = (slew - xs[i]) / (xs[i + 1] - xs[i])
        r0 = v[i][j] + fy * (v[i][j + 1] - v[i][j])
        r1 = v[i + 1][j] + fy * (v[i + 1][j + 1] - v[i + 1][j])
        out[key] = {"table": tab, "idx1": xs, "idx2": ys, "rows": v, "i": i, "j": j, "x": [xs[i], xs[i + 1]], "y": [ys[j], ys[j + 1]],
                    "corner": [[v[i][j], v[i][j + 1]], [v[i + 1][j], v[i + 1][j + 1]]], "fx": fx, "fy": fy, "r": [r0, r1], "value": r0 + fx * (r1 - r0),
                    "outside": not (xs[0] <= slew <= xs[-1] and ys[0] <= load <= ys[-1])}
    return out


def print_delay(d: dict) -> None:
    q, tu, cu = d["delay"], us(d["units"]["time"]), us(d["units"]["capacitance"])
    print(f"{d['cell']}：{d['arc'][0]} → {d['arc'][1]}，输出{'上升' if d['edge'] == 'rise' else '下降'}（表 {q['table']}），库 {d['library']}")
    print(f"输入转换时间 {d['slew']:g} {tu}，输出负载 {d['load']:g} {cu}（{d['load'] * 1000:g} fF）")
    if q["outside"]:
        print("注意：这个点在表的外面，下面是按最靠边的两格外推的，不可靠。")
    (a, b), (c, e) = q["corner"]
    (x0, x1), (y0, y1), (r0, r1) = q["x"], q["y"], q["r"]
    print("\n围住这个点的四格：")
    print(table(["", f"负载 {y0:g}", f"负载 {y1:g}"], [[f"转换时间 {x0:g}", f"{a:.5f}", f"{b:.5f}"], [f"转换时间 {x1:g}", f"{c:.5f}", f"{e:.5f}"]], right={1, 2}))
    print(f"\n① 沿负载方向，走了全程的 ({d['load']:g} − {y0:g}) / ({y1:g} − {y0:g}) = {q['fy']:.3f}")
    print(f"     上面一行  {a:.5f} + {q['fy']:.3f} × ({b:.5f} − {a:.5f}) = {r0:.5f}")
    print(f"     下面一行  {c:.5f} + {q['fy']:.3f} × ({e:.5f} − {c:.5f}) = {r1:.5f}")
    print(f"② 沿转换时间方向，走了全程的 ({d['slew']:g} − {x0:g}) / ({x1:g} − {x0:g}) = {q['fx']:.3f}")
    print(f"     {r0:.5f} + {q['fx']:.3f} × ({r1:.5f} − {r0:.5f}) = {q['value']:.5f}")
    print(f"\n延迟 {q['value'] * 1000:.1f} ps")
    if "transition" in d:
        print(f"输出的转换时间用同样的办法查 {d['transition']['table']}：{d['transition']['value'] * 1000:.1f} ps。它是下一级门的“输入转换时间”")


# ───────────────────────────── corners ─────────────────────────────

def _interp1(xs: list[float], ys: list[float], x: float) -> float:
    """分段线性插值；超出范围时按最近一段外推（和 STA 工具查表的做法一样）。"""
    if len(xs) < 2:
        return ys[0]
    k = max(0, min(bisect.bisect_right(xs, x) - 1, len(xs) - 2))
    x0, x1 = xs[k], xs[k + 1]
    return ys[k] + (ys[k + 1] - ys[k]) * (x - x0) / (x1 - x0)


def lookup(t: dict, x: float, y: float | None) -> float:
    """在一张查找表上按 (index_1 = x, index_2 = y) 双线性插值。"""
    rows = t["rows"]
    if len(rows) == 1 and not t["idx2"]:
        return _interp1(t["idx1"], rows[0], x)
    col = [_interp1(t["idx2"], r, y) for r in rows]
    return _interp1(t["idx1"], col, x)


def pick_metrics(c: dict) -> list[tuple[str, str, dict, str]]:
    """一个单元要在各工艺角之间比较的几个数：(键, 说明, timing 组, 表名)。"""
    delays = [a for a in c["arcs"] if a["type"] in DELAY_TYPES]
    out = []
    if c["kind"] in ("ff", "latch", "cg"):
        clk_pins = {p["name"] for p in c["pins"] if p["clock"]}
        arc = next((a for a in delays if a["type"] in ("rising_edge", "falling_edge")), None) or \
            next((a for a in delays if a["related_pin"] in clk_pins), None)
        cons = [a for a in c["arcs"] if a["type"].startswith(("setup", "hold"))]
        dpin = "D" if any(a["pin"] == "D" for a in cons) else (cons[0]["pin"] if cons else None)
        setup = next((a for a in cons if a["pin"] == dpin and a["type"].startswith("setup")), None)
        hold = next((a for a in cons if a["pin"] == dpin and a["type"].startswith("hold")), None)
        if arc:
            name = f"{arc['related_pin']} → {arc['pin']}"
            out += [("clk_to_q_rise", f"时钟到输出 {name}，输出上升", arc, "cell_rise"), ("clk_to_q_fall", f"时钟到输出 {name}，输出下降", arc, "cell_fall")]
        for key, lab, a in (("setup", "建立时间", setup), ("hold", "保持时间", hold)):
            if a:
                out += [(f"{key}_rise", f"{lab}，{a['pin']} 上升", a, "rise_constraint"), (f"{key}_fall", f"{lab}，{a['pin']} 下降", a, "fall_constraint")]
    elif delays:
        a = delays[0]
        name = f"{a['related_pin']} → {a['pin']}"
        out += [("delay_rise", f"延迟 {name}，输出上升", a, "cell_rise"), ("delay_fall", f"延迟 {name}，输出下降", a, "cell_fall")]
    return out


def point(lib: dict, name: str, slew: float | None = None, load_pf: float | None = None) -> dict[str, tuple[str, float | None]]:
    """一个单元在一个工作点上的几个数：键 → (说明, 数值)。不给工作点就用 pdks.py 里那个库的常用值。"""
    slew = P["slew"] if slew is None else slew
    load_pf = P["load_ff"] / 1000 if load_pf is None else load_pf
    out = {}
    for key, label, arc, tab in pick_metrics(find_cell(lib, name)[0]):
        t = arc["tables"].get(tab)
        out[key] = (label, None if t is None else lookup(t, slew, load_pf if key.startswith(("clk", "delay")) else slew))
    return out


def corners(name: str, slew: float | None = None, load_pf: float | None = None) -> dict:
    """同一个单元、同一个工作点，在三个工艺角各查一次表（双线性插值）。"""
    slew = P["slew"] if slew is None else slew
    load_pf = P["load_ff"] / 1000 if load_pf is None else load_pf
    res = {"cell": "", "kind": "", "units": None, "slew": slew, "load": load_pf, "corners": [], "metrics": []}
    per = []
    for tag in ("tt", "ss", "ff"):
        lib = load(resolve_lib(tag))
        c, _ = find_cell(lib, name)
        res["cell"], res["kind"], res["units"] = c["short"], c["kind"], lib["units"]
        res["corners"].append({"tag": tag, "library": lib["library"], "file": lib["file"], "cond": P["cond"][tag], "area": c["area"], "leakage": c["leakage"]})
        per.append(point(lib, name, slew, load_pf))
    for key, (label, _) in per[0].items():
        res["metrics"].append({"key": key, "label": label, "values": [item[key][1] if key in item else None for item in per]})
    return res


def print_corners(d: dict) -> None:
    u, tu, cu = d["units"], us(d["units"]["time"]), us(d["units"]["capacitance"])
    print(f"{d['cell']}（{KIND_LABEL[d['kind']]}）在三个工艺角。工作点：输入和时钟的转换时间 {d['slew']:g} {tu}，输出负载 {d['load']:g} {cu}")
    rows = [["电压，温度", *[c["cond"] for c in d["corners"]]], ["面积（µm²）", *[f4(c["area"]) for c in d["corners"]]],
            [f"漏电功耗（{us(u['leakage_power'])}）", *[g4(c["leakage"]) for c in d["corners"]]]]
    for m in d["metrics"]:
        rows.append([f"{m['label']}（{tu}）", *["-" if v is None else f"{v:.3f}" for v in m["values"]]])
    print(table(["", "典型 tt", "慢 ss", "快 ff"], rows, right={1, 2, 3}, indent=""))


# ───────────────────────────── main ─────────────────────────────

def main() -> None:
    global P
    ap = argparse.ArgumentParser(description="看 Liberty 标准单元库（sky130、ICsprout55 或 IHP SG13G2）。",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true")
    common.add_argument("--pdk", default="sky130", choices=sorted(pdks.PDKS), help="工艺库（默认 sky130）")
    for name, hlp in (("census", "库的概况"), ("seq", "时序单元一览")):
        p = sub.add_parser(name, help=hlp, parents=[common])
        p.add_argument("lib", nargs="?", help="tt / ss / ff 或 .lib 路径（默认 tt）")
    p = sub.add_parser("cell", help="一个单元的详情", parents=[common])
    p.add_argument("name")
    p.add_argument("lib", nargs="?", help="tt / ss / ff 或 .lib 路径（默认 tt）")
    p = sub.add_parser("corners", help="一个单元在 tt / ss / ff 的对比", parents=[common])
    p.add_argument("name")
    p.add_argument("--slew", type=float, help="输入和时钟的转换时间，ns")
    p.add_argument("--load", type=float, help="输出负载，pF")
    p = sub.add_parser("text", help="一个单元在 .lib 里的原文", parents=[common])
    p.add_argument("name")
    p.add_argument("lib", nargs="?", help="tt / ss / ff 或 .lib 路径（默认 tt）")
    p = sub.add_parser("delay", help="查延迟表并插值", parents=[common])
    p.add_argument("name")
    p.add_argument("lib", nargs="?", help="tt / ss / ff 或 .lib 路径（默认 tt）")
    p.add_argument("--slew", type=float, default=0.1, help="输入转换时间，ns")
    p.add_argument("--load", type=float, default=0.01, help="输出负载，pF")
    p.add_argument("--arc", help="时序弧，写成 A:Y；不写就取第一条")
    p.add_argument("--edge", choices=("rise", "fall"), default="rise", help="输出的跳变方向")
    a = ap.parse_args()
    P = pdks.get(a.pdk)

    try:
        if a.cmd == "corners":
            d = corners(a.name, a.slew, a.load)
            printer = print_corners
        elif a.cmd == "text":
            path = resolve_lib(a.lib)
            c, _ = find_cell(load(path), a.name)
            if a.json:
                print(json.dumps(raw_text(path, c["name"]), ensure_ascii=False))
            else:
                print_text(path, c["name"])
            return
        else:
            lib = load(resolve_lib(a.lib))
            if a.cmd == "delay":
                d, printer = delay_steps(lib, a.name, a.slew, a.load, a.arc, a.edge), print_delay
            elif a.cmd == "census":
                d, printer = census(lib), print_census
            elif a.cmd == "seq":
                d, printer = seq(lib), print_seq
            else:
                d, printer = cell_info(lib, a.name), print_cell
    except LibertyError as e:
        sys.exit(f"解析错误：{e}")
    if a.json:
        json.dump(d, sys.stdout, ensure_ascii=False, indent=1)
        print()
    else:
        printer(d)


if __name__ == "__main__":
    main()
