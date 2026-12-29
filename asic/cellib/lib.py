"""这个目录里各个脚本共用：把一份 Liberty 完整地读进来（连功耗表、按状态分的漏电一起），再提供几样常用的计算。

    from lib import load, delay, truth, sites
    L = load()                          sky130_fd_sc_hd，典型角；load("ss")、load("ff")，或者给一个 .lib 的路径
    c = L["nand2_1"]                    一个单元：area sites kind pins arcs power leak
    delay(c, "A", "Y", 0.05, 0.01)      → {"rise": …, "fall": …, "trise": …, "tfall": …}（ns）；同一对引脚有几张带条件的表时取最慢的
    truth(c, "Y")                       → 真值表，一个整数：第 k 位是“输入组合 k”的输出，第一个输入是 k 的最低位

单位和文件里一样：ns、pF、nW、pJ；面积是 µm²。sites 把面积换成“格”：一格是布局时单元能站的最小宽度。
tools/libview.py 的词法和语法分析器原样借用；那边的摘要不留功耗表，所以这里另存一份缓存（build/cache/）。
"""
from __future__ import annotations

import bisect
import itertools
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
B = HERE / "build"
sys.path.insert(0, str(ROOT / "tools"))
import libview  # noqa: E402
import pdks  # noqa: E402

VERSION = 3
VDD = 1.8
SITE = 0.46 * 2.72                      # sky130_fd_sc_hd 的一格：宽 0.46、高 2.72 µm
DELAY = libview.DELAY_TYPES
TABS = ("cell_rise", "cell_fall", "rise_transition", "fall_transition", "rise_constraint", "fall_constraint")


def _tab(g, tmpl: dict) -> dict:
    t = libview._table(g, tmpl)
    return {"x": t["idx1"], "y": t["idx2"], "v": t["rows"]} if t else {}


def _f(s):
    return None if s is None else float(s)


def _cell(g, tmpl: dict, prof: dict) -> dict:
    a = g.attrs
    short = pdks.short_of(prof, g.args[0])
    base, drive = pdks.split_drive(prof, short)
    c = {"name": g.args[0], "short": short, "base": base, "drive": drive, "area": _f(a.get("area")), "leakage": _f(a.get("cell_leakage_power")),
         "dont_use": a.get("dont_use") == "true", "pins": {}, "arcs": [], "power": [],
         "leak": [(x.attrs.get("when", ""), float(x.attrs["value"])) for x in g.sub("leakage_power") if "value" in x.attrs],
         "seq": [{"type": s.type, "vars": s.args, **s.attrs} for s in g.sub("ff", "latch", "statetable", "ff_bank", "latch_bank")],
         "gating": a.get("clock_gating_integrated_cell")}
    pins = list(g.sub("pin"))
    for b in g.sub("bus", "bundle"):
        pins += b.sub("pin")
    for p in pins:
        q, name = p.attrs, p.args[0]
        c["pins"][name] = {"dir": q.get("direction"), "cap": _f(q.get("capacitance")), "rise": _f(q.get("rise_capacitance")), "fall": _f(q.get("fall_capacitance")),
                           "function": q.get("function"), "three_state": q.get("three_state"), "clock": q.get("clock") == "true",
                           "max_cap": _f(q.get("max_capacitance")), "max_tran": _f(q.get("max_transition"))}
        for t in p.sub("timing"):
            arc = {"from": t.attrs.get("related_pin", ""), "to": name, "type": t.attrs.get("timing_type", "combinational"), "sense": t.attrs.get("timing_sense", ""),
                   "when": t.attrs.get("when", "")}
            for x in t.groups:
                if x.type in TABS:
                    arc[x.type] = _tab(x, tmpl)
            c["arcs"].append(arc)
        for w in p.sub("internal_power"):
            pw = {"pin": name, "from": w.attrs.get("related_pin", ""), "when": w.attrs.get("when", "")}
            for x in w.groups:
                if x.type in ("rise_power", "fall_power", "power"):
                    pw[x.type] = _tab(x, tmpl)
            c["power"].append(pw)
    outs = [p for p in c["pins"].values() if p["dir"] == "output" and p["function"]]
    kinds = {s["type"] for s in c["seq"]}
    c["kind"] = "cg" if c["gating"] else "ff" if "ff" in kinds else "latch" if "latch" in kinds else "comb" if outs else "other"
    return c


def read(path: Path, prof: dict) -> dict:
    tmpl, cells = {}, {}

    def hook(g, depth):
        if depth == 2 and g.type in ("lu_table_template", "power_lut_template"):
            tmpl[g.args[0]] = {"var1": g.attrs.get("variable_1"), "var2": g.attrs.get("variable_2"),
                               "idx1": libview._floats(g.complex["index_1"][0][0]) if "index_1" in g.complex else [],
                               "idx2": libview._floats(g.complex["index_2"][0][0]) if "index_2" in g.complex else []}
        if depth == 2 and g.type == "cell":
            c = _cell(g, tmpl, prof)
            cells[c["short"]] = c
            return True
        return False
    libview.parse(path.read_text(encoding="utf-8", errors="replace"), path.name, hook)
    return cells


_CACHE: dict = {}


def load(which: str | Path = "tt", pdk: str = "sky130", slim: bool = False) -> dict:
    """which：工艺角 tt / ss / ff，或一个 .lib 文件。slim：只要功能和面积，表都不留（ICsprout55 的表存下来有 70 MB）。"""
    prof = pdks.get(pdk)
    path = pdks.corner_file(prof, which) if which in prof["corners"] else Path(which)
    if (path, slim) in _CACHE:
        return _CACHE[path, slim]
    if not path.exists():
        sys.exit(f"没有找到 {path.name}。先在课程根目录运行：{prof['setup']}")
    st = path.stat()
    f = B / "cache" / f"{path.name}.{st.st_size}.v{VERSION}{'s' if slim else ''}.json"
    if f.exists():
        d = json.loads(f.read_text(encoding="utf-8"))
    else:
        f.parent.mkdir(parents=True, exist_ok=True)
        d = read(path, prof)
        if slim:
            d = {n: {**c, "arcs": [], "power": [], "leak": []} for n, c in d.items()}
        tmp = f.with_name(f"{f.name}.{os.getpid()}")
        tmp.write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, f)
    _CACHE[path, slim] = d
    return d


def sites(c: dict) -> int:
    return round(c["area"] / SITE)


def inputs(c: dict) -> list[str]:
    return [n for n, p in c["pins"].items() if p["dir"] == "input"]


def outputs(c: dict) -> list[str]:
    return [n for n, p in c["pins"].items() if p["dir"] == "output"]


# ───────────────────────── 查表 ─────────────────────────
def _seg(xs, x):
    return max(0, min(bisect.bisect_right(xs, x) - 1, len(xs) - 2))


def look(t: dict, x: float, y: float | None = None) -> float:
    """双线性插值；表外沿最靠边的两格外推，和时序工具一样。"""
    def line(xs, v, q):
        if len(xs) < 2:
            return v[0]
        k = _seg(xs, q)
        return v[k] + (v[k + 1] - v[k]) * (q - xs[k]) / (xs[k + 1] - xs[k])
    if not t["y"]:
        return line(t["x"], t["v"][0], x)
    return line(t["x"], [line(t["y"], r, y) for r in t["v"]], x)


def arcs(c: dict, a: str | None = None, y: str | None = None) -> list[dict]:
    return [k for k in c["arcs"] if k["type"] in DELAY and not k["type"].startswith("three_state_d") and (a is None or k["from"] == a) and (y is None or k["to"] == y)]


def delay(c: dict, a: str, y: str, slew: float, load: float, pick=max) -> dict:
    """输出上升、下降各要多久，边沿有多缓。同一对引脚有几张带条件的表时，pick 决定取最慢（max）还是最快（min）。"""
    out: dict = {}
    for k in arcs(c, a, y):
        for name, d, t in (("rise", "cell_rise", "rise_transition"), ("fall", "cell_fall", "fall_transition")):
            if k.get(d):
                v, s = look(k[d], slew, load), look(k[t], slew, load)
                if name not in out or pick(v, out[name]) == v:
                    out[name], out["t" + name] = v, s
    return out


def energy(c: dict, a: str, y: str, slew: float, load: float) -> float:
    """a 带着 y 来回翻一次，单元自己花掉多少（pJ）：库里的 rise_power 加 fall_power，不含给负载充电的 C·V²。几张带条件的表取平均。"""
    t = [look(p["rise_power"], slew, load) + look(p["fall_power"], slew, load) for p in c["power"] if p["pin"] == y and p["from"] == a and p.get("rise_power") and p.get("fall_power")]
    return sum(t) / len(t) if t else 0.0


# ───────────────────────── 功能 ─────────────────────────
_CODE: dict = {}


def expr(f: str):
    """Liberty 的 function 编成 Python 表达式。各家写法不同：取反写 ! 或 '，与写 & 或 * 或空格，或写 | 或 +。"""
    if f not in _CODE:
        s = re.sub(r"(\b[A-Za-z_]\w*)\s*'", r"(!\1)", f)
        s = re.sub(r"(?<=[\w)])\s+(?=[\w(!])", " & ", s.strip())
        s = s.replace("*", "&").replace("+", "|").replace("!", "~")
        s = re.sub(r"\b([A-Za-z_]\w*)\b", r"v['\1']", s)
        s = re.sub(r"(?<![\w'])1(?![\w'])", "m", re.sub(r"(?<![\w'])0(?![\w'])", "z", s))
        _CODE[f] = compile(s, f, "eval")
    return _CODE[f]


def column(i: int, n: int) -> int:
    """n 个输入的真值表里，第 i 个输入自己的那一列。"""
    return sum(1 << k for k in range(1 << n) if k >> i & 1)


def value(f: str, v: dict, mask: int) -> int:
    return eval(expr(f), {"v": v, "m": mask, "z": 0}) & mask


def truth(c: dict, y: str, order: list[str] | None = None) -> int:
    order = order or inputs(c)
    n = len(order)
    return value(c["pins"][y]["function"], {p: column(i, n) for i, p in enumerate(order)}, (1 << (1 << n)) - 1)


def permuted(t: int, n: int, perm) -> int:
    """把输入重新编号：新的第 i 个输入接到原来的第 perm[i] 个。"""
    out = 0
    for k in range(1 << n):
        j = sum((k >> i & 1) << perm[i] for i in range(n))
        out |= (t >> j & 1) << k
    return out


def canon(t: int, n: int) -> int:
    """输入怎么编号都算同一种功能：取所有排法里最小的那张真值表。"""
    return min(permuted(t, n, p) for p in itertools.permutations(range(n)))


def ordinary(c: dict) -> bool:
    """能当普通逻辑门用的：不要低功耗流程专用的、时钟和延迟用的、三态的、探针和备用单元。"""
    return c["kind"] == "comb" and not c["base"].startswith(("lpflow", "clk", "dly", "probe", "macro", "conb", "ebuf", "einv", "bufbuf", "bufinv")) and len(outputs(c)) == 1
