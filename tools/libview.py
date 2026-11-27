"""看标准单元库的 Liberty（.lib）文件：单元统计、时序单元、单个单元的时序表、三个工艺角对比。

    python3 tools/libview.py census  [LIB]          库名、单位、工作条件、各类单元的个数
    python3 tools/libview.py seq     [LIB]          每种时序单元一行（触发器 / 锁存器 / 时钟门控）
    python3 tools/libview.py cell    NAME [LIB]     一个单元：面积、引脚、时序弧、约束、一张完整的 cell_rise 表
    python3 tools/libview.py corners NAME           同一个单元在 tt / ss / ff 三个工艺角的关键数字

LIB 可以写 tt / ss / ff（所选工艺库的三个工艺角），也可以写 .lib 文件路径；不写就是 tt。
--pdk 选工艺库：sky130（默认）或 ics55（55 nm 的 ICsprout55，见 tools/pdks.py）。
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
CACHE_VERSION = 4
P = pdks.get("sky130")          # 当前选的工艺库；main() 按 --pdk 改

KIND_LABEL = {"comb": "组合逻辑", "ff": "触发器", "latch": "锁存器", "cg": "时钟门控", "other": "其他"}
KIND_ORDER = ["comb", "ff", "latch", "cg", "other"]

DELAY_TYPES = {"combinational", "combinational_rise", "combinational_fall", "three_state_enable",
               "three_state_disable", "three_state_enable_rise", "three_state_enable_fall",
               "three_state_disable_rise", "three_state_disable_fall", "rising_edge", "falling_edge",
               "preset", "clear"}
TYPE_LABEL = {
    "combinational": "组合", "rising_edge": "上升沿触发 → 输出", "falling_edge": "下降沿触发 → 输出",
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
    print(f"解析 {path.name}（{st.st_size / 2**20:.1f} MB，只在第一次）…", file=sys.stderr, flush=True)
    data = summarize_library(path)
    tmp = cache.with_name(cache.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    os.replace(tmp, cache)
    print(f"  {len(data['cells'])} 个单元，用时 {time.time() - t0:.1f} s；摘要缓存在 {cache.relative_to(ROOT)}",
          file=sys.stderr)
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


def idx_range(ix: list[float], unit: str = "") -> str:
    return f"{ix[0]:g} … {ix[-1]:g} {unit}（{len(ix)} 点）".replace(" （", "（") if ix else "-"


def us(unit: str | None) -> str:
    """库头里的单位写成 "1ns"、"1pf"：去掉前面的 1，表头里写 ns、pf。"""
    return re.sub(r"^1(?=[A-Za-z])", "", unit or "")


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
    return {"library": lib["library"], "file": lib["file"], "delay_model": lib["delay_model"],
            "units": lib["units"], "operating_conditions": lib["operating_conditions"],
            "default_operating_conditions": lib["default_operating_conditions"], "nom": lib["nom"],
            "cells": len(lib["cells"]), "functions": len({f for _, f in funcs_all}),
            "kinds": kinds}


def print_census(d: dict) -> None:
    u = d["units"]
    print(f"库名      {d['library']}")
    print(f"文件      {shown(d['file'])}")
    print(f"延时模型  {d['delay_model']}")
    print(f"单位      时间 {u['time']}，电容 {u['capacitance']}，电压 {u['voltage']}，"
          f"电流 {u['current']}，漏电功耗 {u['leakage_power']}，电阻 {u['resistance']}；"
          f"面积没有单位属性（按惯例是 µm²）")
    for oc in d["operating_conditions"]:
        mark = "（默认）" if oc["name"] == d["default_operating_conditions"] else ""
        print(f"工作条件  {oc['name']}{mark}：process {oc['process']:g}，voltage {oc['voltage']:g} V，"
              f"temperature {oc['temperature']:g} °C")
    print(f"单元总数  {d['cells']}（去掉表示驱动强度的后缀后是 {d['functions']} 种功能）")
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
    print(f"{d['library']}：每种时序功能一行，取最小驱动强度作代表；面积 µm²")
    yes = lambda b: "是" if b else ""
    rows = [[r["cell"], f4(r["area"]), r["kind_label"], r["clock"], ",".join(str(x) for x in r["drives"]),
             yes(r["async_reset"]), yes(r["async_set"]), yes(r["enable"]), yes(r["scan"]),
             yes(r["inverted_output"]), " ".join(r["outputs"])] for r in d["rows"]]
    print(table(["单元", "面积", "种类", "时钟沿 / 使能电平", "驱动强度", "异步复位", "异步置位", "使能",
                 "扫描", "反相输出", "输出"], rows, right={1}, indent=""))
    n = {k: sum(1 for r in d["rows"] if r["kind"] == k) for k in ("ff", "latch", "cg")}
    print(f"\n触发器 {n['ff']} 种，锁存器 {n['latch']} 种，时钟门控 {n['cg']} 种。")
    print("异步复位 / 置位 = ff 组的 clear / preset；使能 = next_state 引用了自身状态（或有 DE 引脚）；"
          "\n扫描 = next_state 含 SCD / SCE（或有 test_cell）；反相输出 = 有 Q_N / QN 引脚。")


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


def _idx_cols(lib: dict, g: dict, keys: tuple[str, ...]) -> tuple[str, str]:
    t = next((g["tables"][k] for k in keys if k in g["tables"]), None)
    if not t:
        return "-", "-"
    a = f"{var_label(t['var1'])} {idx_range(t['idx1'], unit_of(lib, t['var1']))}" if t["idx1"] else "-"
    b = f"{var_label(t['var2'])} {idx_range(t['idx2'], unit_of(lib, t['var2']))}" if t["idx2"] else "-"
    return a, b


def print_cell(d: dict) -> None:
    c, u = d["cell"], d["units"]
    tu, cu = us(u["time"]), us(u["capacitance"])
    if d["note"]:
        print(f"（{d['note']}）")
    print(f"单元      {c['name']}")
    print(f"库        {d['library']}（{shown(d['file'])}）")
    print(f"种类      {KIND_LABEL[c['kind']]}")
    print(f"面积      {f4(c['area'])} µm²（Liberty 不写面积单位；按惯例是 µm²）")
    if c["leakage"] is not None:
        print(f"漏电功耗  {g4(c['leakage'])} {us(u['leakage_power'])}（cell_leakage_power，"
              f"库头 leakage_power_unit : {u['leakage_power']}）")
    for s in c["ff"] + c["latch"]:
        attrs = "，".join(f"{k} : {v}" for k, v in s.items() if k not in ("type", "vars"))
        print(f"{s['type']} 组    ({', '.join(s['vars'])})  {attrs}")
    for s in c["statetable"]:
        print(f"statetable ({', '.join(s['vars'])})  table : {s.get('table')}")
    if c["clock_gating"]:
        print(f"时钟门控  clock_gating_integrated_cell : {c['clock_gating']}")
    print("\n引脚")
    rows = []
    for p in c["pins"]:
        cap = f"{p['capacitance']:.6f}" if p["capacitance"] is not None and p["direction"] != "output" else ""
        fn = p["function"] or (f"state_function: {p['state_function']}" if p["state_function"] else "")
        if p["three_state"]:
            fn += f"（three_state: {p['three_state']}）"
        extra = "时钟" if p["clock"] else ""
        rows.append([p["name"], p["direction"], cap, fn, extra])
    print(table(["引脚", "方向", f"电容（{cu}）", "功能", "备注"], rows, right={2}))
    print("  电源引脚：" + "，".join(f"{p['name']} {p['pg_type']}" for p in c["pg_pins"]))

    if d["delay_arcs"]:
        print(f"\n延时弧（{tu}；范围是整张查找表的最小 … 最大，几个 when 条件合在一起）")
        rows = []
        for g in d["delay_arcs"]:
            r, f = _rf(g, "cell_rise", "cell_fall")
            i1, i2 = _idx_cols(d, g, ("cell_rise", "cell_fall"))
            rows.append([f"{g['related_pin']} → {g['pin']}", g["type"], TYPE_LABEL.get(g["type"], ""),
                         "/".join(g["senses"]), r, f, g["count"], i1, i2])
        print(table(["弧", "timing_type", "含义", "timing_sense", "上升 cell_rise", "下降 cell_fall",
                     "条件数", "表的 index_1", "表的 index_2"], rows, right={6}))
        print(f"  index_1 的单位 {tu}，index_2（输出负载）的单位 {cu}：每条弧都是一张二维查找表。")
    if d["constraints"]:
        print(f"\n约束（{tu}；rise / fall 指被约束引脚的跳变方向）")
        rows = []
        for g in d["constraints"]:
            r, f = _rf(g, "rise_constraint", "fall_constraint")
            i1, i2 = _idx_cols(d, g, ("rise_constraint", "fall_constraint"))
            rows.append([g["pin"], g["related_pin"], g["type"], TYPE_LABEL.get(g["type"], ""), r, f, i1, i2])
        print(table(["引脚", "相对引脚", "timing_type", "含义", "rise_constraint", "fall_constraint",
                     "表的 index_1", "表的 index_2"], rows))
    gr = c["grid"]
    if gr and c["kind"] == "comb":
        when = f"，when {gr['when']}" if gr["when"] else ""
        print(f"\n第一条弧 {gr['related_pin']} → {gr['pin']} 的完整 cell_rise 表（{tu}{when}）")
        print(f"  index_1 = {var_label(gr['var1'])}（{unit_of(d, gr['var1'])}）："
              + ", ".join(f"{x:g}" for x in gr["idx1"]))
        print(f"  index_2 = {var_label(gr['var2'])}（{unit_of(d, gr['var2'])}）："
              + ", ".join(f"{x:g}" for x in gr["idx2"]))
        head = ["index_1 \\ index_2"] + [f"{x:g}" for x in gr["idx2"]]
        rows = [[f"{gr['idx1'][i]:g}"] + [f"{v:.4f}" for v in row] for i, row in enumerate(gr["values"])]
        print(table(head, rows, right=set(range(len(head)))))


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


def pick_metrics(c: dict) -> list[tuple[str, str, str, dict, str]]:
    """一个单元要比较的几个数：(键, 标签, 所属的弧, timing 组, 表名)。"""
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
            out += [("clk_to_q_rise", f"{name} 上升 cell_rise", name, arc, "cell_rise"),
                    ("clk_to_q_fall", f"{name} 下降 cell_fall", name, arc, "cell_fall")]
        for key, lab, a in (("setup", "建立", setup), ("hold", "保持", hold)):
            if a:
                name = f"{lab} {a['pin']}（对 {a['related_pin']}，{a['type']}）"
                out += [(f"{key}_rise", f"{lab} {a['pin']}↑ rise_constraint", name, a, "rise_constraint"),
                        (f"{key}_fall", f"{lab} {a['pin']}↓ fall_constraint", name, a, "fall_constraint")]
    elif delays:
        a = delays[0]
        name = f"{a['related_pin']} → {a['pin']}"
        out += [("delay_rise", f"{name} 上升延时 cell_rise", name, a, "cell_rise"),
                ("delay_fall", f"{name} 下降延时 cell_fall", name, a, "cell_fall")]
    return out


def corners(name: str) -> dict:
    cells, libs = [], []
    for tag in ("tt", "ss", "ff"):
        lib = load(resolve_lib(tag))
        c, _ = find_cell(lib, name)
        cells.append(c)
        libs.append(lib)
    res = {"cell": cells[0]["name"], "kind": cells[0]["kind"], "units": libs[0]["units"],
           "corners": [], "metrics": []}
    for tag, lib, c in zip(("tt", "ss", "ff"), libs, cells):
        oc = next((o for o in lib["operating_conditions"] if o["name"] == lib["default_operating_conditions"]),
                  lib["operating_conditions"][0] if lib["operating_conditions"] else {})
        res["corners"].append({"tag": tag, "library": lib["library"], "file": lib["file"],
                               "operating_conditions": oc, "area": c["area"], "leakage": c["leakage"]})
    per = [{k: (lab, grp, a, tk) for k, lab, grp, a, tk in pick_metrics(c)} for c in cells]
    for key, (label, grp, arc0, tk) in per[0].items():
        t0 = arc0["tables"].get(tk)
        if not t0:
            continue
        x, y = t0["mid_index"]
        m = {"key": key, "label": label, "arc": grp, "table": tk, "type": arc0["type"], "when": arc0["when"],
             "common_point": {"from": "tt", "index_1": x, "index_2": y, "var1": t0["var1"], "var2": t0["var2"]},
             "corners": []}
        for tag, p in zip(("tt", "ss", "ff"), per):
            item = p.get(key)
            t = item[2]["tables"].get(tk) if item else None
            m["corners"].append(None if t is None else {
                "tag": tag, "value": t["mid"], "index_1": t["mid_index"][0], "index_2": t["mid_index"][1],
                "position": t["mid_pos"], "at_common_point": lookup(t, x, y)})
        res["metrics"].append(m)
    return res


def corner_name(library: str) -> str:
    """库名里表示工艺角的那一段：sky130_fd_sc_hd__tt_025C_1v80 → tt_025C_1v80，
    ICsprout55_9TSVT_tt_v1p2_25c_basic_nldm → tt_v1p2_25c。"""
    m = re.search(r"(?:^|_)((?:tt|ss|ff|sf|fs)_[^_]+_[^_]+)", library)
    return m.group(1) if m else library


def _point(units: dict, var1, x, var2, y) -> str:
    lib = {"units": units}
    s = f"{var_label(var1)} {x:g} {unit_of(lib, var1)}"
    if y is not None:
        s += f"，{var_label(var2)} {y:g} {unit_of(lib, var2)}"
    return s


def print_corners(d: dict) -> None:
    cs, u = d["corners"], d["units"]
    tu = us(u["time"])
    print(f"单元 {d['cell']}（{KIND_LABEL[d['kind']]}）在三个工艺角")
    head = ["", *[f"{c['tag']}  {corner_name(c['library'])}" for c in cs]]
    oc = lambda c: (f"{c['operating_conditions'].get('process', 0):g} / {c['operating_conditions'].get('voltage', 0):g}"
                    f" V / {c['operating_conditions'].get('temperature', 0):g} °C")
    rows = [["process / 电压 / 温度", *[oc(c) for c in cs]],
            ["面积（µm²）", *[f4(c["area"]) for c in cs]],
            [f"漏电功耗（{us(u['leakage_power'])}）", *[g4(c["leakage"]) for c in cs]]]
    for m in d["metrics"]:
        rows.append([f"{m['label']}（{tu}）", *[f4(x["value"]) if x else "-" for x in m["corners"]]])
    print("\n① 各角查找表正中间那一格（7×7 表第 4 行第 4 列，3×3 表第 2 行第 2 列）")
    print(table(head, rows, right={1, 2, 3}, indent=""))
    if d["metrics"]:
        print("\n  这一格对应的 index 值（各角的表 index 不一样，所以①不是同一个工作点）：")
        seen: dict[str, list[str]] = {}
        for m in d["metrics"]:
            for x in m["corners"]:
                if x:
                    s = _point(u, m["common_point"]["var1"], x["index_1"], m["common_point"]["var2"], x["index_2"])
                    tags = seen.setdefault(f"{m['arc']}：{s}", [])
                    if x["tag"] not in tags:
                        tags.append(x["tag"])
        for k, tags in seen.items():
            print(f"    {'/'.join(tags):8s}  {k}")
        rows = []
        for m in d["metrics"]:
            rows.append([f"{m['label']}（{tu}）",
                         *[f4(x["at_common_point"]) if x else "-" for x in m["corners"]]])
        print("\n② 同一个工作点：在 tt 那一格的 index 值上，对每个角的表做双线性插值")
        print(table(head, rows, right={1, 2, 3}, indent=""))
        pts = {}
        for m in d["metrics"]:
            cp = m["common_point"]
            pts.setdefault(_point(u, cp["var1"], cp["index_1"], cp["var2"], cp["index_2"]), []).append(m["table"])
        for p, tabs in pts.items():
            print(f"  工作点 {p}（{'、'.join(dict.fromkeys(tabs))}）")
    w = next((m["when"] for m in d["metrics"] if m["when"]), None)
    if w:
        print(f"  这条弧带条件 when {w}：取的是文件里它的第一个 timing 组")

# ───────────────────────────── main ─────────────────────────────

def main() -> None:
    global P
    ap = argparse.ArgumentParser(description="看 Liberty 标准单元库（sky130 或 ICsprout55）。",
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
    a = ap.parse_args()
    P = pdks.get(a.pdk)

    try:
        if a.cmd == "corners":
            d = corners(a.name)
            printer = print_corners
        else:
            lib = load(resolve_lib(a.lib))
            if a.cmd == "census":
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
