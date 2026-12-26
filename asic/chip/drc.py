"""照 IHP 自己的规则文件查 DRC，不需要 KLayout 程序。要用版图虚拟环境里的 Python 跑。

    python drc.py 芯片.gds                    查全部规则（ihp-sg13g2.drc），每条报出几处、第一处在哪
    python drc.py 芯片.gds --min              只查最小规则集：IHP 收版图时一定要过的那些
    python drc.py 芯片.gds --antenna          天线规则（antenna.drc）
    python drc.py 芯片.gds --more             连“建议”的规则一起查（默认不查，和 PDK 给 LibreLane 的设置一样）
    python drc.py 芯片.gds --only "M1|Seal"   只列出名字对得上的规则
    python drc.py 芯片.gds --time             每一份规则文件各花了多久
    python drc.py --selftest [哪几张表]       拿 PDK 自带的考题考一考：41 份版图里故意画错的地方，要报得和标准答案一样
    python drc.py --show 5_16_metal1          看某一份规则文件翻成 Python 以后的样子

规则文件是给 KLayout 程序写的，用的是 Ruby，可是里面几乎只有一种句子：
    m1_b_l = metal1_drw.join(metal1_filler).space(0.18.um, euclidian)
    m1_b_l.output('M1.b', "Min. Metal1 space ...")
join、space 这些动作，klayout 这个 Python 包里全都有。于是把每一行翻成 Python（translate），再给 space、output 这些名字
配上同样意思的函数（class Layer），就可以照原样跑了。规则改了，这里不用改。
"""
from __future__ import annotations

import functools
import os
import re
import sys
import time
from pathlib import Path

import klayout.db as kdb
import klayout.rdb as rdb

DRC = Path(os.environ["PDK_ROOT"]) / os.environ.get("PDK", "ihp-sg13g2") / "libs.tech" / "klayout" / "tech" / "drc"
DECKS = DRC / "rule_decks"
THREADS = int(os.environ.get("_OPENLANE_MAX_CORES", "4"))

# ───────────────────────────────── 从 Ruby 翻到 Python ─────────────────────────────────
STRING = re.compile(r"""%w\[([^\]]*)\] | "((?:[^"\\]|\\.)*)" | '((?:[^'\\]|\\.)*)' | \#[^\n]*""", re.X | re.S)


def translate(ruby: str) -> str:
    """一行一行地翻。字符串先换成 §编号§，免得里面的字被当成程序；最后再换回来。"""
    store: list[str] = []

    def keep(m: re.Match) -> str:
        if m[0].startswith("#"):
            return ""                                                     # 注释
        if m[1] is not None:
            py = repr(m[1].split())                                       # %w[a b c]
        elif m[2] is not None:                                            # "……#{表达式}……"
            parts = re.split(r"#\{([^}]*)\}", re.sub(r"\s*\n\s*", " ", m[2]))
            py = repr("".join(p.replace("{", "{{").replace("}", "}}") if i % 2 == 0 else "{}" for i, p in enumerate(parts)))
            py = f"{py}.format({', '.join(expr(p) for p in parts[1::2])})" if len(parts) > 1 else py
        else:
            py = repr(m[3])
        store.append(py)
        return f"§{len(store) - 1}§"

    text, lines, cur = STRING.sub(keep, ruby), [], ""
    for raw in text.splitlines():                                         # 括号没有合上，或者以运算符结尾，就和下一行连起来
        cur = (cur + " " + raw.strip()).strip()
        if cur and (sum(cur.count(c) for c in "([{") > sum(cur.count(c) for c in ")]}") or re.search(r"(,|&&|\|\||[=+*/-])$", cur)):
            continue
        if cur:
            lines.append(cur)
        cur = ""
    out, opened, depth = [], [], 0
    for s in lines:
        if s == "end":
            if opened.pop() == "def" and not re.match(r"\s*(return|if|for|while|else|elif|pass)\b|\s*\w+\s*=[^=]", out[-1]):
                out[-1] = "    " * depth + "return " + out[-1].strip()    # Ruby 的函数，最后一句的值就是返回值
            out.append("    " * depth + "pass")
            depth -= 1
            continue
        if re.match(r"(else|elsif)\b", s):
            out.append("    " * (depth - 1) + ("else:" if s == "else" else f"elif {expr(s[5:])}:"))
            continue
        py, opens = statement(s)
        out.append("    " * depth + py)
        if opens:
            depth += 1
            opened.append(s.split()[0])
    return re.sub(r"§(\d+)§", lambda m: store[int(m[1])], "\n".join(out)) + "\n"


def statement(s: str) -> tuple[str, int]:
    """一句。第二个结果：这一句后面要不要缩进。"""
    if m := re.match(r"(if|unless|while)\s+(.*)$", s):
        return ({"if": "if {}:", "unless": "if not ({}):", "while": "while {}:"}[m[1]].format(expr(m[2]))), 1
    if m := re.match(r"def\s+(\w+)\s*(?:\((.*)\))?$", s):
        return f"def {m[1]}({expr(m[2] or '')}):", 1
    if m := re.match(r"(.*?)\.(each|each_with_index)\s+do\s+\|(.*)\|$", s):
        what, names = expr(m[1]), m[3]
        if m[2] == "each":
            return f"for {names} in each({what}):", 1
        item, index = re.match(r"(.*),\s*(\w+)$", names).groups()
        return f"for {index}, {item} in enumerate(each({what})):", 1
    if m := re.match(r"(.*\S)\s+(if|unless)\s+(.*)$", s):                 # 语句 if 条件
        c = expr(m[3])
        return f"if {c if m[2] == 'if' else f'not ({c})'}: {statement(m[1])[0]}", 0
    if s == "next":
        return "continue", 0
    return expr(s), 0


def expr(s: str) -> str:
    if m := re.match(r"(.+?) \? (.+?) : (.+)$", s):
        return f"{expr(m[2])} if {expr(m[1])} else {expr(m[3])}"
    s = re.sub(r"(\w+)\.any\?\s*\{\s*\|(\w+)\|\s*(.*?)\s*\}", lambda m: f"any({expr(m[3])} for {m[2]} in {m[1]})", s)
    s = re.sub(r"\.select\s*\{\s*\|(\w+)\|\s*(.*?)\s*\}", lambda m: f".selected_if({m[2].replace(m[1], 'shape', 1)!r})", s)
    s = re.sub(r"(\w+)\.include\?\(([^()]*)\)", r"(\2 in \1)", s)
    s = re.sub(r"(\w+)\.zip\(([^()]*)\)", r"zip(\1, \2)", s)
    s = re.sub(r"\.(to_f|to_i|um2|um|freeze)\b", "", s)                   # 长度一律用微米，所以 .um 什么也不用做
    s = re.sub(r"\.nm\b", "*0.001", s)
    s = re.sub(r"\.nil\?", " is None", s)
    s = re.sub(r"!(?=[\w(])", "not ", s.replace("&&", " and ").replace("||", " or "))
    s = re.sub(r"\bnil\b", "None", s).replace("=>", ":")
    s = re.sub(r"\btrue\b", "True", re.sub(r"\bfalse\b", "False", s))
    s = re.sub(r"\$(\w+)", r"G_\1", s)
    s = re.sub(r"\bin:\s*", "in_=", s)
    s = re.sub(r"(\w+)\.values\.reduce\(:\+\)", r"total(\1.values)", s)
    s = re.sub(r"\S+\.each\(&:forget\)$", "None", s)
    s = re.sub(r"([{,]\s*)([a-z_]\w*):\s", r"\1'\2': ", s)                 # { add: 1 } 和 step[:add]：名字当钥匙用
    s = re.sub(r"(?<![\w:]):([a-z_]\w*)", r"'\1'", s).replace(".to_s", "")
    s = s.replace("{", "Hash({").replace("}", "})")
    s = re.sub(r"\.(and|or|not)\(", r".\1_(", s).replace("?", "")
    return re.sub(r"\.([a-z_]\w*)(?![\w(])", r".\1()", s)                 # Ruby 里没有参数的函数不写括号


# ───────────────────────────────── 规则里用到的话 ─────────────────────────────────
R = kdb.Region


class Hash(dict):
    """Ruby 的散列表：没有这一项时给 nil，不报错。"""

    def __missing__(self, key):
        return None


class Opt:
    """euclidian、projection_limits(...) 这类选项：记下要改检查函数的哪几个参数。"""

    def __init__(self, **kw):
        self.kw = kw


def dbu(v: float | None):
    return None if v is None else int((0.5 + v / 0.001) // 1)             # 微米 → 0.001 µm 一格的整数


def dbu2(v: float | None):
    return None if v is None else int((0.5 + v / 1e-6) // 1)


class Layer:
    """一层图形。d 是 klayout 的 Region（多边形）、Edges（边）、EdgePairs（两条边一对，检查的结果）或者 Texts。"""

    def __init__(self, run: "Run", d):
        self.run, self.d = run, d

    def _new(self, d) -> "Layer":
        return Layer(self.run, d)

    def _check(self, kind: str, other: "Layer | None", a: tuple) -> "Layer":
        kw = {"whole_edges": False, "metrics": R.Euclidian}
        val = None
        for x in a:
            if isinstance(x, Opt):
                kw |= x.kw
            else:
                val = dbu(x)
        if not isinstance(self.d, R):
            kw.pop("shielded", None)
        f = getattr(self.d, kind + "_check")
        return self._new(f(val, **kw) if other is None else f(other.d, val, **kw))

    def width(self, *a): return self._check("width", None, a)
    def space(self, *a): return self._check("space", None, a)
    def sep(self, o, *a): return self._check("separation", o, a)
    def enclosed(self, o, *a): return self._check("enclosed", o, a)
    def enclosing(self, o, *a): return self._check("enclosing", o, a)
    def ongrid(self, g): return self._new(self.d.grid_check(dbu(g), dbu(g)))

    def and_(self, o): return self._new(self.d & o.d)
    def not_(self, o): return self._new(self.d - o.d)
    def join(self, o): return self._new(self.d + o.d if type(self.d) is type(o.d) else poly(self.d) + poly(o.d))
    def merged(self): return self._new(self.d.merged())

    def sized(self, v, mode=None): return self._new(self.d.sized(dbu(v), dbu(v), mode or 2))
    def extended(self, in_=0.0): return self._new(self.d.extended(0, 0, 0, dbu(in_), False))
    def edges(self): return self._new(self.d.edges())
    def holes(self): return self._new(self.d.holes())
    def polygons(self): return self._new(self.d.polygons())
    def nets(self): return Nets(self.run, self.d)
    def texts(self, pat): return self._new(self.d.with_match(pat, False))

    def with_holes(self): return self._new(self.d.with_holes(1, None, False))
    def without_holes(self): return self._new(self.d.with_holes(1, None, True))
    def with_area(self, lo, hi): return self._new(self.d.with_area(dbu2(lo), dbu2(hi), False))
    def with_area_ratio(self, lo, hi): return self._new(self.d.with_area_ratio(lo, hi, False))
    def with_length(self, lo, hi): return self._new(self.d.with_length(dbu(lo), dbu(hi), False))
    def with_bbox_max(self, lo, hi): return self._new(self.d.with_bbox_max(dbu(lo), dbu(hi), False))
    def with_bbox_width(self, lo, hi): return self._new(self.d.with_bbox_width(dbu(lo), dbu(hi), False))
    def without_bbox_width(self, v): return self._new(self.d.with_bbox_width(dbu(v), True))
    def without_bbox_min(self, v): return self._new(self.d.with_bbox_min(dbu(v), True))
    def without_bbox_max(self, v): return self._new(self.d.with_bbox_max(dbu(v), True))
    def with_bbox_aspect_ratio(self, v): return self._new(self.d.with_bbox_aspect_ratio(v, False))

    def _angle(self, a: tuple, inv: bool) -> "Layer":
        v = [float(x) for x in a if not isinstance(x, Opt)]
        f = self.d.with_abs_angle if any(isinstance(x, Opt) for x in a) else self.d.with_angle
        return self._new(f(*v, inv))

    def with_angle(self, *a): return self._angle(a, False)
    def without_angle(self, *a): return self._angle(a, True)

    def __getattr__(self, name: str):
        """名字和意思都一样的，直接交给 klayout：interacting、outside、covering、non_squares ……"""
        f = getattr(self.d, name)

        def call(*a):
            r = f(*(x.d if isinstance(x, Layer) else x for x in a))
            return self._new(r) if isinstance(r, (R, kdb.Edges, kdb.EdgePairs, kdb.Texts)) else r
        return call

    def selected_if(self, e): return self._new(self.d.filtered(kdb.PolygonFilterBase.expression_filter(e, dbu=0.001)))

    # 天线规则用的：每个栅一个多边形，各种比值当作属性带在身上，再按属性挑
    def __add__(self, o): return self.join(o)
    def merged_props(self): return self._new(self.d.merged(self.d.min_coherence, 1, True))
    def evaluate(self, e, _vars, keep): self.d.process(kdb.PolygonPropertiesExpressions(self.d, e, copy_properties=keep, dbu=0.001))

    def object_id(self): return id(self)
    def area(self): return self.d.area() * 1e-6
    def bbox(self): return self.d.bbox().to_dtype(0.001)
    def forget(self): self.d = None                                       # 用完就丢，省内存

    def output(self, rule: str, text: str = "") -> None:
        self.run.report(rule, text, self.d)


class Nets(Layer):
    """带着“属于哪根网”的图形，查“不同的网要离得更远”这种规则用。

    给几十万个图形一个个标上网的名字很慢。所以先不标：不管是不是同一根网都查一遍，一处也没有，就不用标了；有，再标上重查。"""

    def __init__(self, run: "Run", plain):
        self.run, self.plain, self.named = run, plain, None

    @property
    def d(self):
        if self.named is None:
            self.named = self.plain.nets(self.run.l2n(), 0)
        return self.named

    @d.setter
    def d(self, v):                                                       # forget() 用
        self.plain = self.named = v

    def _check(self, kind: str, other: "Layer | None", a: tuple) -> "Layer":
        any_net = tuple(x for x in a if not (isinstance(x, Opt) and "property_constraint" in x.kw))
        first = self._new(self.plain)._check(kind, self._new(other.plain) if isinstance(other, Nets) else other, any_net)
        return first if first.d.is_empty() else super()._check(kind, other, a)


def poly(d) -> kdb.Region:
    """检查的结果变成多边形，才好拿来比较、合并。"""
    return d if isinstance(d, R) else d.extended(1, 1, 1, 1, False) if isinstance(d, kdb.Edges) else d.polygons(1)


class Run:
    """跑一份规则：读版图，准备好规则文件里要用的名字，把结果记下来。"""

    def __init__(self, gds: Path, top: str = "", tables: str = "main", minimum: bool = False, more: bool = True, change=None):
        self.ly = kdb.Layout(True)
        self.ly.read(str(gds))
        self.top = self.ly.cell(top) if top else self.ly.top_cell()
        if change:                                                        # 先故意改坏一处，再查：breaks.py 用
            change(self.ly, self.top)
        if abs(self.ly.dbu - 0.001) > 1e-9:
            sys.exit(f"{gds} 的格子是 {self.ly.dbu} µm，这里只认 0.001")
        self.dss = kdb.DeepShapeStore()                                   # 保留层次：同一个单元里的错只查一遍
        self.dss.threads = THREADS
        self.found: dict[str, tuple[str, object]] = {}
        self._l2n, self._known, self._n = None, set(), 0
        self.time: list[tuple[float, str]] = []
        from finish import rule_values
        every = tables == "main"
        self.ns = {
            "__name__": "deck", "G_run_mode": "deep", "TABLES": tables.split(), "drc_rules": rule_values(), "PRECHECK_DRC": minimum,
            "RECOMMENDED": more, "CONNECTIVITY_RULES": not minimum and (every or bool({"nwell", "nbulay"} & set(tables.split()))), "drc_tole": 0.005,
            **{k: every for k in ("FEOL", "BEOL", "OFFGRID", "ANGLE", "PIN", "FORBIDDEN")},
            "euclidian": Opt(metrics=R.Euclidian), "projection": Opt(metrics=R.Projection), "absolute": Opt(), "octagon_limit": 1,
            "projection_limits": lambda lo, hi: Opt(min_projection=dbu(lo), max_projection=dbu(hi)),
            "without_touching_edges": Opt(zero_distance_mode=R.NeverIncludeZeroDistance),
            "props_eq": Opt(property_constraint=R.SamePropertiesConstraintDrop), "props_ne": Opt(property_constraint=R.DifferentPropertiesConstraintDrop),
            "polygons": self.polygons, "labels": self.labels, "connect": self.connect, "extent": Layer(self, R(self.top.bbox())),
            "each": lambda x: x.items() if isinstance(x, dict) else x, "setup_run_mode": lambda mode: None, "logger": Quiet(),
            "glob_to_case_insensitive_glob": lambda g: "".join(f"[{c.upper()}{c.lower()}]" if c.isalpha() else c for c in g),
            "sructures_outside": self.outside, "layers_def_path": None, "binding": None,
            "Hash": Hash, "total": lambda v: functools.reduce(lambda a, b: a + b, v), "eval": lambda name: self.ns[name],
            "antenna_check": self.antenna_check, "evaluate_nets": self.evaluate_nets,
        }

    # ── 规则文件里的函数 ──
    def shapes(self, cls, num: int, typ: int) -> Layer:
        li = self.ly.find_layer(num, typ)
        it = self.top.begin_shapes_rec(li) if li is not None else kdb.RecursiveShapeIterator(self.ly, self.top, [])
        return Layer(self, cls(it, self.dss))

    def polygons(self, num, typ): return self.shapes(R, num, typ)
    def labels(self, num, typ): return self.shapes(kdb.Texts, num, typ)

    def l2n(self) -> kdb.LayoutToNetlist:
        if not self._l2n.is_extracted():
            self._l2n.extract_netlist()
        return self._l2n

    def connect(self, a: Layer, b: Layer) -> None:
        if self._l2n is None:
            self._l2n = kdb.LayoutToNetlist(self.dss)
        for x in (a, b):
            if x.d.data_id() not in self._known:
                self._known.add(x.d.data_id())
                self._n += 1
                self._l2n.register(x.d, f"l{self._n}")
            self._l2n.connect(x.d)
        self._l2n.connect(a.d, b.d)

    def antenna_check(self, gate: Layer, metal: Layer, ratio: float) -> Layer:
        return Layer(self, self.l2n().antenna_check(gate.d, 1.0, 0.0, metal.d, 1.0, 0.0, ratio, [], None))

    def evaluate_nets(self, gate: Layer, others: dict, e: str) -> Layer:
        return Layer(self, self.l2n().evaluate_nets(gate.d, {k: v.d for k, v in others.items()}, e, {}, None))

    def outside(self, _path, _binding, boundary: Layer) -> None:
        """Seal.l：封口环外面什么都不许有。原文是用 Ruby 的反射把每一层都找出来，这里直接看版图里有哪几层。"""
        text = (DECKS / "layers_def.drc").read_text(encoding="utf-8")
        for num, typ in re.findall(r"= get_polygons\((\d+), (\d+)\)", text):
            if self.ly.find_layer(int(num), int(typ)) is not None:
                self.polygons(int(num), int(typ)).not_(boundary).output("Seal.l", "6.10. Seal.l : No structures outside sealring boundary allowed")

    def report(self, rule: str, text: str, d) -> None:
        if rule in self.found:                                            # 有几条规则分几次报
            old = self.found[rule][1]
            d = old + d if type(old) is type(d) else poly(old) + poly(d)
        self.found[rule] = (text, d)

    # ── 跑 ──
    def execute(self, ruby: str, name: str) -> None:
        t0 = time.time()
        exec(compile(translate(ruby), name, "exec"), self.ns)  # noqa: S102  规则文件是 PDK 里的，只有画图形的句子
        self.time.append((time.time() - t0, name))

    def antenna_deck(self) -> None:
        text = (DECKS / "antenna.drc").read_text(encoding="utf-8")
        self.execute((DECKS / "layers_def.drc").read_text(encoding="utf-8"), "layers_def")
        self.execute(text[text.index("#-------------- COMMON DERIVATIONS"):], "antenna")

    def main_deck(self) -> None:
        text = (DRC / "ihp-sg13g2.drc").read_text(encoding="utf-8")
        self.execute((DECKS / "layers_def.drc").read_text(encoding="utf-8"), "layers_def")
        self.execute(text[text.index("#-------------- COMMON DERIVATIONS"):text.index("#----------------- MAIN RUNSET")], "common")
        for f in re.findall(r"# %include (rule_decks/\w+/\S+\.drc)", text):
            t = (DRC / f).read_text(encoding="utf-8")
            t = re.sub(r"  def sructures_outside.*?\n  end\n", "", t, flags=re.S)                # 见 outside()
            t = re.sub(r"^.*(script_dir|layers_def_path) = .*$", "", t, flags=re.M)
            self.execute(t, Path(f).stem)


class Quiet:
    def __getattr__(self, name):
        return lambda *a: None


# ───────────────────────────────── 命令 ─────────────────────────────────
def where(d) -> str:
    for s in d.each():
        b = s.bbox()
        c = b.center()
        return f"({c.x / 1000:.2f}, {c.y / 1000:.2f})"
    return ""


def save(run: Run, path: Path) -> None:
    """存成 KLayout 的标记文件：装了 KLayout 的人可以打开它，一处一处地看。"""
    db = rdb.ReportDatabase("DRC")
    db.top_cell_name = run.top.name
    cell = db.create_cell(run.top.name)
    for rule, (text, d) in run.found.items():
        cat = db.create_category(rule)
        cat.description = text
        db.create_items(cell.rdb_id(), cat.rdb_id(), kdb.CplxTrans(0.001), d)
    db.save(str(path))


def check(gds: Path, flags: list[str], only: str, out: Path | None, tables: str) -> int:
    t0 = time.time()
    run = Run(gds, "", tables, minimum="--min" in flags, more="--more" in flags)
    run.antenna_deck() if "--antenna" in flags else run.main_deck()
    if "--time" in flags:
        for s, name in sorted(run.time, reverse=True):
            print(f"{s:8.1f} s  {name}")
    rows = [(r, d.count(), d, t) for r, (t, d) in run.found.items() if re.search(only or ".", r)]
    bad = [x for x in rows if x[1]]
    for rule, n, d, text in bad:
        print(f"{rule:<14}{n:>7} 处   第一处 {where(d):<22}{text[:110]}")
    if out:
        save(run, out)
    total = sum(x[1] for x in bad)
    print(f"%OL_METRIC_I klayout__{'antenna' if '--antenna' in flags else 'drc'}_error__count {total}")
    print(f"{'PASS' if not bad else 'FAIL'}  {len(rows)} 条规则，{len(bad)} 条有错，一共 {total} 处；用了 {time.time() - t0:.0f} 秒")
    return 0


def selftest(only: list[str]) -> int:
    """PDK 的考题：每张规则表一份版图，里面故意画了错；标准答案是用 KLayout 程序跑出来的标记，画在 222 层上，第几条规则就是第几号。"""
    wrong = rules = marks = 0
    files = sorted((DRC / "testing" / "testcases" / "unit_golden").glob("*_golden.gds"))
    for f in files:
        table = f.stem.split("_")[0]
        if only and table not in only:
            continue
        table = re.sub(r"^via[2-4]$", "vian", re.sub(r"^metal[2-5]$", "metaln", table)).replace("nwell", "nwell offgrid")    # 这份答案里还有格点规则
        ly = kdb.Layout(True)
        ly.read(str(f))
        for top in ly.top_cells():
            run = Run(f, top.name, table)
            run.antenna_deck() if table == "antenna" else run.main_deck()
            got = [(r, poly(d)) for r, (_, d) in run.found.items() if d.count()]
            want = [i.datatype for i in ly.layer_infos() if i.layer == 222 and not top.bbox_per_layer(ly.layer(i)).empty()]
            notes = [] if len(got) == max(want, default=0) else [f"报了 {len(got)} 条规则，答案是 {max(want, default=0)} 条"]
            for k, (rule, d) in enumerate(got, 1):
                gold = R(top.begin_shapes_rec(ly.layer(222, k)))
                more, less = d.not_interacting(gold).count(), gold.not_interacting(d).count()
                marks += gold.count()
                if more or less:
                    notes.append(f"{rule} 多报 {more} 处、漏报 {less} 处")
            rules += len(got)
            wrong += bool(notes)
            print(f"{'错  ' if notes else '对  '}{f.stem[:-7]:<24}{len(got):>4} 条规则有错   {'；'.join(notes)}", flush=True)
    print(f"{'FAIL' if wrong else 'PASS'}  {rules} 条规则、{marks} 处标记" + (f"，有 {wrong} 份和标准答案不一样" if wrong else "，和标准答案一样"))
    return bool(wrong)


def main(argv: list[str]) -> int:
    flags = [a for a in argv if a in ("--min", "--more", "--antenna", "--selftest", "--show", "--time")]
    if "--show" in flags:
        f = next(DECKS.rglob(argv[-1] + "*.drc"))
        print(translate(f.read_text(encoding="utf-8")))
        return 0
    if "--selftest" in flags:
        return selftest([a for a in argv if not a.startswith("--")])
    opt = {k: argv[argv.index(k) + 1] for k in ("--only", "--out", "--table") if k in argv}
    rest = [a for a in argv if not a.startswith("--") and a not in opt.values()]
    if len(rest) != 1:
        sys.exit(__doc__)
    return check(Path(rest[0]), flags, opt.get("--only", ""), Path(opt["--out"]) if "--out" in opt else None, opt.get("--table", "main"))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
