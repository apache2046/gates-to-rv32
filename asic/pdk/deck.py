"""拿工艺库自带的规则文件查一份小版图。一共三份：Magic 的一份，给 KLayout 写的两份。要装全套工艺库。

    python3 deck.py broken/endcap.txt           三份都查
    python3 deck.py magic 文件                  只用 Magic
    python3 deck.py flow 文件                   只用 sky130A_mr.drc：LibreLane 流程和 KLayout 的 Efabless sky130 菜单用的
    python3 deck.py menu 文件                   只用 sky130A.lydrc：2020 年的一份，在 KLayout 的 Tools → DRC 菜单里，晶体管那几层默认不查
    python3 deck.py menu-all 文件               同一份，把晶体管那几层也打开（FEOL = true）

KLayout 的规则文件是 Ruby 写的，要 KLayout 程序才能跑。这里把它一句一句翻成 Python，用 klayout 这个包里同名的函数去算；翻译的
办法和 asic/chip/drc.py 一样，直接借它的。有几句翻不了，会说出来是哪几句。
"""
from __future__ import annotations

import ast
import html
import json
import re
import sys
from pathlib import Path

import draw
from kit import B, FULL, ROOT, recorded, tool

DECK = "libs.tech/klayout/drc/sky130A_mr.drc"
MENU = "libs.tech/klayout/drc/sky130A.lydrc"
NAME = {"flow": "sky130A_mr.drc（流程用的）", "menu": "sky130A.lydrc（原样）", "menu-all": "sky130A.lydrc（FEOL 打开）"}


# ───────────────────────── Magic ─────────────────────────
def by_magic(rects: list, names: list = ()) -> list[tuple[str, str, tuple]]:
    """[(规则, 原文, 第一处 x0 y0 x1 y1)]"""
    draw.gds(rects, list(names), B / "small.gds")
    (B / "drc.tcl").write_text("""drc off
gds read small.gds
load small
select top cell
drc style drc(full)
drc euclidean on
drc check
drc catchup
foreach {why boxes} [drc listall why] {
    foreach b $boxes { puts "DRC [magic::i2u [lindex $b 0]] [magic::i2u [lindex $b 1]] [magic::i2u [lindex $b 2]] [magic::i2u [lindex $b 3]] $why" }
}
quit -noprompt
""")
    out = tool(["magic", "-dnull", "-noconsole", "-rcfile", str(FULL / "libs.tech/magic/sky130A.magicrc"), "drc.tcl"])
    if "Loading \"drc.tcl\"" not in out:
        sys.exit("Magic 没有读到脚本：\n" + out[-800:])
    found: dict = {}
    for m in re.finditer(r"^DRC (\S+) (\S+) (\S+) (\S+) (.*)$", out, re.M):
        found.setdefault(m[5], []).append(tuple(float(v) for v in m.groups()[:4]))
    return [(rule_name(why), why, boxes[0]) for why, boxes in found.items()]


def rule_name(why: str) -> str:
    """Magic 的说明最后有个括号，写着手册里的编号。"""
    m = re.search(r"\(([^()]*(?:\([^()]*\))?[^()]*)\)\s*$", why)
    return m[1].replace("diff/tap", "difftap").replace("met", "m") if m else why[:20]


# ───────────────────────── KLayout 的规则文件 ─────────────────────────
def by_klayout(rects: list, names: list = (), which: str = "flow") -> tuple[list, dict]:
    draw.gds(rects, list(names), B / "small.gds")
    out = tool(["python", "-B", str(Path(__file__).resolve()), "--run", str(B / "small.gds"), which])
    r = json.loads(out[out.rindex("RESULT ") + 7:])
    return [(re.sub(r"^\d+_|_[a-z]$", "", n), t, tuple(b)) for n, t, b in r["found"]], r


def source_text(which: str) -> tuple[str, dict]:
    """规则文件的正文，和它的几个开关。开关照文件里写的；menu-all 只改一个：FEOL。"""
    if which == "flow":
        text = (FULL / DECK).read_text(encoding="utf-8")
        text = text[text.index("# layers definitions"):text.index("end #OFFGRID")] + "end\n"      # 后面只是打印几句话
        return text, {"FEOL": True, "BEOL": True, "OFFGRID": True}                               # 菜单和流程都是三组全开
    text = html.unescape((FULL / MENU).read_text(encoding="utf-8").split("<text>", 1)[1].split("</text>")[0])
    on = {k: v == "true" for k, v in re.findall(r"^(FEOL|BEOL|OFFGRID)\s*=\s*(true|false)", text, re.M)}
    return text[text.index("# layers definitions"):], on | ({"FEOL": True} if which == "menu-all" else {})


def run(gds: str, which: str) -> None:
    """在带 klayout 模块的 Python 里跑。"""
    import os
    sys.path.insert(0, str(ROOT / "asic" / "chip"))
    os.environ.setdefault("PDK_ROOT", str(FULL.parent))
    from drc import Layer, Opt, R, dbu, dbu2, kdb, poly, translate

    class Prim:
        """x.drc(width < 0.17)、x.drc(length != 0.17)：量一个尺寸，再和一个数比。"""

        def __init__(self, what): self.what = what
        def __call__(self, _how): return self
        def __lt__(self, v): return self.what, "<", v
        def __le__(self, v): return self.what, "<=", v
        def __gt__(self, v): return self.what, ">", v
        def __ge__(self, v): return self.what, ">=", v
        def __eq__(self, v): return self.what, "==", v
        def __ne__(self, v): return self.what, "!=", v

    class Lay(Layer):
        def _new(self, d): return Lay(self.run, d)

        def _check(self, kind, other, a):
            if kind == "width" and len(a) == 2 and isinstance(a[0], str):      # width(angle_limit(100.0), 1.dbu)：一对边挨着，夹角小于 100 度
                return self._new(self.d.width_check(1, False, R.Euclidian, 100.0, None, None))
            if other is not None and isinstance(self.d, kdb.Edges) and isinstance(other.d, R):      # 边和多边形量距离：先取出多边形的边
                other = other.edges()
            return super()._check(kind, other, a)

        def isolated(self, *a): return self._check("isolated", None, a)
        def separation(self, o, *a): return self._check("separation", o, a)
        def or_(self, o): return self._new(poly(self.d) + poly(o.d))
        def polygons(self, n=0): return self._new(self.d if isinstance(self.d, R) else self.d.polygons(dbu(n)))
        def snap(self, g): return self._new(self.d.snapped(dbu(g), dbu(g)))
        def merge(self): return self.merged()
        def _area(self, lo, hi, inv): return self._new(self.d.with_area(dbu2(lo or 0), inv) if hi == "" else self.d.with_area(dbu2(lo or 0), dbu2(hi), inv))
        def with_area(self, lo, hi=""): return self._area(lo, hi, False)          # 只给一个数：正好等于它
        def without_area(self, lo, hi=""): return self._area(lo, hi, True)
        def with_angle(self, lo, hi=None): return self._new(self.d.with_angle(float(lo), False) if hi is None else self.d.with_angle(float(lo), float(hi), False))
        def _length(self, lo, hi, inv): return self._new(self.d.with_length(dbu(lo or 0), inv) if hi is None else self.d.with_length(dbu(lo or 0), dbu(hi), inv))
        def with_length(self, lo, hi=None): return self._length(lo, hi, False)
        def without_length(self, lo, hi=None): return self._length(lo, hi, True)
        def end_segments(self, n): return self._new(self.d.end_segments(dbu(n), 0))
        def extended(self, *a, in_=0.0): return self._new(self.d.extended(*map(dbu, a[:4]), a[4])) if a else super().extended(in_)
        def with_internal_angle(self, v): return self._new(self.d.with_internal_angle(float(v), False))
        def __and__(self, o): return self._new(self.d & o.d)
        def __or__(self, o): return self.or_(o)
        def __sub__(self, o): return self._new(self.d - o.d)

        def drc(self, cond):
            what, op, v = cond
            keep = {"<": lambda x: x < v, "<=": lambda x: x <= v, ">": lambda x: x > v, ">=": lambda x: x >= v, "==": lambda x: x == v, "!=": lambda x: x != v}[op]
            out = R()
            for p in self.d.each_merged():
                b = p.bbox()
                size = {"with_holes": [p.holes()], "width": [min(b.width(), b.height()) / 1000], "length": [e.length() / 1000 for e in p.each_edge()]}[what]
                if any(map(keep, size)):
                    out.insert(p)
            return self._new(out)

    class Source:
        """layout(source.cell_obj).select(…)：把几个指名的单元排除在外。小版图里没有它们。"""
        def select(self, *names): return Empty() if names[0] == "-*" else self
        def input(self, *a): return shapes(*a)
        def polygons(self, *a): return shapes(*a)
        def cell_obj(self): return None

    class Empty:
        def input(self, _wild): return Lay(None, R())

    ly = kdb.Layout()
    ly.read(gds)
    top, found = ly.top_cell(), {}

    def shapes(a, b=None):
        """65, 20 或者 "65/20"，或者 "68/0-4,6-43,45-*"：这一层里除了 5 和 44 的都要"""
        num, typ = a.split("/") if b is None else (a, b)
        spans = [(int(x), int(x)) if x.isdigit() else (int(x.split("-")[0]), 10**6 if x.endswith("*") else int(x.split("-")[1])) for x in str(typ).split(",")]
        out = R()
        for li in ly.layer_infos():
            if li.layer == int(num) and any(p <= li.datatype <= q for p, q in spans):
                out += R(top.begin_shapes_rec(ly.layer(li)))
        return Lay(None, out)

    def output(self, rule, text=""):
        found.setdefault(rule, []).append((text, self.d))                    # 有的编号分两句写，例如 difftap.2
    Lay.output = output
    text, switches = source_text(which)
    text = re.sub(r"^class DRC::DRCLayer.*?^end$", "", text, flags=re.S | re.M)
    text = re.sub(r"^\s*(#.*|logger\.info.*|log\(.*|info\(.*)\n", "", text, flags=re.M)
    text = re.sub(r"\n\s*\.(?=[a-z])", ".", text)                          # 以点开头的行，是上一行的后半句
    text = re.sub(r"if bac?kend_flow = (AL|CU)", r"if \1", text).replace("1.dbu", "0.001").replace("angle_limit(100.0)", "'corner'")
    text = re.sub(r"(\d+(?:\.\d+)?)\s*\.\.\s*(?=[\da])", r"\1, ", text)           # 0..0.083，0 .. 90，0..area(…)
    text = re.sub(r"\.polygons\(0\.001\)", ".polygons(0.001)", text)
    ns = {"AL": True, "CU": False, **switches, "SEAL": True, "FLOATING_MET": False, "SRAM_EXCLUDE": False, "euclidian": Opt(metrics=R.Euclidian), "area": lambda x: x.area(),
          "projection": Opt(metrics=R.Projection), "input": shapes, "polygons": shapes, "width": Prim("width"), "length": Prim("length"), "with_holes": Prim("with_holes"),
          "layout": lambda _o: Source(), "source": Source()}
    done, lost = 0, []

    def walk(nodes):
        nonlocal done
        for n in nodes:
            if isinstance(n, ast.If):
                walk(n.body if eval(compile(ast.Expression(n.test), "deck", "eval"), ns) else n.orelse)      # noqa: S307  规则文件是工艺库里的
            else:
                try:
                    exec(compile(ast.Module([n], []), "deck", "exec"), ns)                                   # noqa: S102
                    done += 1
                except Exception as e:                                                                       # noqa: BLE001  翻不了的一句，记下来
                    lost.append(f"{type(e).__name__} {e}: {ast.unparse(n)[:110]}")
    walk(ast.parse(translate(text)).body)
    res = []
    for rule, parts in found.items():
        hit = [(why, s.bbox()) for why, d in parts for s in d.each()]
        if hit:
            why, b = hit[0]
            res.append([rule, why, [b.left / 1000, b.bottom / 1000, b.right / 1000, b.top / 1000]])
    print("RESULT " + json.dumps({"found": res, "rules": len(found), "done": done, "lost": lost}, ensure_ascii=False))


def main(argv: list[str]) -> int:
    if argv[:1] == ["--run"]:
        run(argv[1], argv[2])
        return 0
    if not argv:
        sys.exit(__doc__)
    if not FULL:
        recorded("rules", "没有装全套工艺库")
    which = argv.pop(0) if argv[0] in ("magic", *NAME) else ""
    B.mkdir(exist_ok=True)
    for f in argv:
        rects, names = draw.load(f)
        if which in ("", "magic"):
            got = by_magic(rects, names)
            print(f"Magic：{len(got)} 条规则有错")
            for _, why, b in got:
                print(f"  {why}\n      第一处 x {b[0]:.3f} – {b[2]:.3f}，y {b[1]:.3f} – {b[3]:.3f}")
        for k in NAME if which == "" else [which] if which != "magic" else []:
            got, r = by_klayout(rects, names, k)
            print(f"KLayout 的 {NAME[k]}：查了 {r['rules']} 条，{len(got)} 条有错" + (f"；{len(r['lost'])} 句翻不了" if r["lost"] else ""))
            for _, why, b in got:
                print(f"  {why}\n      第一处 x {b[0]:.3f} – {b[2]:.3f}，y {b[1]:.3f} – {b[3]:.3f}")
            for t in r["lost"]:
                print("  翻不了：" + t)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
