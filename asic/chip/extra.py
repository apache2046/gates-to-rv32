"""IHP 的规则文件还有第二份，叫“额外规则”（sg13g2_maximal.drc，将近三百条）：闩锁那几条的大半在这里。要用版图虚拟环境里的 Python 跑。

    python extra.py 芯片.gds                   查全部额外规则，每条报出几处、第一处在哪；流程里的 Chip.ExtraDRC 也是它
    python extra.py 芯片.gds --only "LU|Pad"   只查名字对得上的规则
    python extra.py 芯片.gds --time            每条规则各花了多久
    python extra.py --selftest                 闩锁的五条和别的几条，各画两块小版图考一考：该报的报，不该报的不报
    make extra D=hello                         查做好的芯片；录下来的一份：make rec W=hello_extra

IHP 自己的脚本 run_drc.py 默认两份都跑，可是它的说明书写着，这一份没有验证过，也没有测试过。所以这里报出来的，要一处一处看过才算数：
看过以后认定不是毛病的，连同理由写进下面的 KNOWN。
原文是 Ruby，每条规则是一小段“-> do … end”，用一套 ext_ 开头的动作写成。那套动作的定义也在同一个文件里，下面照着它们写了一遍 Python。
几百个中间图层，用到哪一个才算哪一个。
"""
from __future__ import annotations

import collections
import contextlib
import math
import re
import sys
import time
from pathlib import Path

import klayout.db as kdb

import drc
from drc import Opt, R, dbu, dbu2

DECK = drc.DECKS / "sg13g2_maximal.drc"
OUT = Path(__file__).resolve().parent / "build" / "extra"
Node = kdb.CompoundRegionOperationNode
EUCLIDIAN, PROJECTION, WHOLE = Opt(metrics=R.Euclidian), Opt(metrics=R.Projection), Opt(whole_edges=True)
ONE_OR_OPPOSITE = R.RectFilter(R.OneSideAllowed.to_i() | R.TwoOppositeSidesAllowed.to_i())
TOUCH = Opt(zero_distance_mode=R.IncludeZeroDistanceWhenCollinearAndTouching)               # without_touching_corners


# ───────────────────────────────── 三个筛子：照原文的三个类 ─────────────────────────────────
class Abutting(kdb.EdgePairToEdgeOperator):
    """重合在一起的两条边，留下短的那条。"""

    def __init__(self):
        super().__init__()
        self.is_isotropic_and_scale_invariant()

    def process(self, ep):
        a, b = ep.first, ep.second
        return [] if not a.coincident(b) else [a if a.length() < b.length() else b]


def corner(ep):
    """两条边共用的那个端点；没有就是 None。"""
    a, b = ep.first, ep.second
    return a.p1 if a.p1 in (b.p1, b.p2) else a.p2 if a.p2 in (b.p1, b.p2) else None


def angle(ep) -> float:
    n = ep.normalized()
    u, v = n.first.swapped_points().d(), n.second.d()
    return math.degrees(math.acos(max(-1.0, min(1.0, (u.x * v.x + u.y * v.y) / (u.length() * v.length())))))


class DropCorners(kdb.EdgePairOperator):
    """两条边在拐角上碰头、又都挨着重合的边，而且夹角不小于 90 度：不算错。"""

    def __init__(self, abutting):
        super().__init__()
        self.near = abutting.extents(1)

    def process(self, ep):
        if corner(ep) is not None and not ep.first.coincident(ep.second):
            if kdb.Edges([ep.first, ep.second]).interacting(self.near).count() == 2 and angle(ep) >= 90:
                return []
        return [ep]


class ByAngle(kdb.EdgePairOperator):
    def __init__(self, lo, hi, with_lo, with_hi):
        super().__init__()
        self.is_isotropic_and_scale_invariant()
        self.lo, self.hi = lo - 1e-6 if with_lo else lo + 1e-6, hi + 1e-6 if with_hi else hi - 1e-6

    def process(self, ep):
        return [ep] if corner(ep) is None or self.lo <= angle(ep) <= self.hi else []


def at_corners(e90, e180, e90_180, inv90, inv180, edges, points, ortho, lo, hi, with_lo, with_hi) -> kdb.EdgePairs:
    """原文的 find_intersecting_edges_errors：距离为 0 的地方，哪些算“两条边相交”，哪些只是“碰到一个角”。"""
    key = lambda p: (p.x, p.y)                                                              # noqa: E731
    ok, bad_points, touch, abut = set(), set(), kdb.EdgePairs(), kdb.EdgePairs()
    flat = lambda ep: ep.first.is_degenerate() or ep.second.is_degenerate()                 # noqa: E731
    for ep in e90.each():
        ip = corner(ep)
        if ip is not None and not flat(ep):
            a, b = ep.first, ep.second
            if a.contains(b.p1) and a.contains(b.p2) or b.contains(a.p1) and b.contains(a.p2):
                ok.add(key(ip))
    seen = set()
    for ep in [*inv90.each(), *inv180.each()] if inv90 is not None and inv180 is not None else []:
        ip = ep.first.intersection_point(ep.second)
        if ip is not None:
            if key(ip) in seen:
                bad_points.add(key(ip))
                seen.discard(key(ip))
            elif key(ip) not in ok:
                seen.add(key(ip))
    once, cross = {}, {}
    for ep in (e90_180 if e90_180 is not None else e90 + e180).each():
        ip = corner(ep)
        if ip is None:
            if ep.first.intersection_point(ep.second) is not None:
                abut.insert(ep)
        elif not flat(ep):
            k = key(ip)
            cross[k] = ep
            if k in bad_points:
                touch.insert(ep)
                del cross[k]
            elif k in once:
                touch.insert(ep)
                touch.insert(once.pop(k))
                del cross[k]
            elif k not in ok:
                once[k] = ep
    out = kdb.EdgePairs()
    if edges:
        for ep in cross.values():
            out.insert(ep)
        out.process(ByAngle(lo, hi, with_lo, with_hi))
        if lo == 0 and with_lo:
            out += abut
    if ortho:
        out = out.with_angle_both(kdb.Edges.OrthoEdges, False)
    return out + touch if points else out


# ───────────────────────────────── ext_ 开头的动作 ─────────────────────────────────
@contextlib.contextmanager
def coherent(*layers, on: bool = True):
    """min_coherence：只碰到一个角的两块算两块。原文每个动作都先打开它，做完再恢复。"""
    old = [(x.d, x.d.min_coherence) for x in layers if isinstance(x.d, R)]
    for d, _ in old:
        d.min_coherence = on
    try:
        yield
    finally:
        for d, v in old:
            d.min_coherence = v


class Shapes(drc.Layer):
    def _new(self, d) -> "Shapes": return Shapes(self.run, d)
    def dup(self): return self
    def merge(self): return self._new(self.d.merged())
    def __sub__(self, o): return self._new(self.d - o.d)
    def __and__(self, o): return self._new(self.d & o.d)
    def __add__(self, o): return self._new(self.d + o.d)

    def _edges(self):
        if not isinstance(self.d, R):
            return self
        with coherent(self):
            return self.edges()

    def _poly(self, yes: bool): return self._new(self.d.polygons().merged(True, 0)) if yes else self
    def _node(self): return Node.new_secondary(self.d)
    def _op(self, node): return self._new(self.d.complex_op(node))

    def ext_and(self, o):
        with coherent(self, o):
            return self & o

    def ext_not(self, o):
        with coherent(self, o):
            return self - o

    def ext_or(self, *os):
        out = self
        for o in os:
            with coherent(out, o):
                out = out + o
        return out

    def ext_merged(self, mc, wc): return self._new(self.d.merged(mc, wc))

    def ext_outside(self, o):
        d = self.d.dup()
        d.merged_semantics = False
        out = d.outside(o.d)
        out.merged_semantics = True
        return self._new(out)

    def ext_with_area(self, rules):
        lo = hi = None
        for op, v in rules:
            lo, hi = {">": (dbu2(v) + 1, hi), ">=": (dbu2(v), hi), "<": (lo, dbu2(v)), "<=": (lo, dbu2(v) + 1)}[op]
        with coherent(self):
            return self._new(self.d.with_area(lo, hi, False))

    def ext_with_length(self, rules):
        out = self._edges()
        for op, v in rules:
            out = self._new(out.d.with_length(*{">": (dbu(v) + 1, None), ">=": (dbu(v), None), "<": (None, dbu(v)), "<=": (None, dbu(v) + 1)}[op], False))
        return out

    def ext_coincident_part(self, o, outside=False, inverted=False):
        if outside and not inverted and isinstance(self.d, R) and isinstance(o.d, R):
            return self._new(self.d.separation_check(o.d, 1).first_edges())
        a, b = self._edges(), o._edges()
        part = self._new(a.d.separation_check(b.d, 1).first_edges() if outside else a.d & b.d)
        return a - part if inverted else part

    def ext_coincident_edges(self, o, outside=False, consider_touch_points=False):
        a, b = self._edges(), o._edges()
        assert outside
        kw = {"whole_edges": True} | ({} if consider_touch_points else TOUCH.kw)
        return self._new(a.d.not_outside(a.d.separation_check(b.d, 1, **kw).first_edges()))

    def ext_with_coincident_edges(self, o): return self._new(self.d.interacting(self.d.edges() & o.d))

    def ext_covering(self, o):
        with coherent(self, o):
            return self._new(self.d.covering(o.d.inside(self.d)))

    def ext_overlapping(self, o):
        with coherent(self, o):
            m = o.ext_merged(True, 0)
            sticks_out, me = m.d.not_inside(self.d), Node.new_primary()          # 节点里只记着图层的地址，图层自己要一直留着，不然程序会崩
            return self._op(Node.new_logical_boolean(Node.LogicalOp.LogAnd, False, [
                Node.new_overlapping(me, Node.new_secondary(sticks_out)), Node.new_inside(me, m._node(), True)]))

    def ext_interacting(self, o, inverted=False):
        """重叠，或者有一段边挨着；只碰到一个角不算。"""
        with coherent(self, o):
            me, it = Node.new_primary(), o._node()
            touch = Node.new_geometrical_boolean(Node.GeometricalOp.And, Node.new_edges(Node.new_outside(it, me)), me)
            return self._op(Node.new_logical_boolean(Node.LogicalOp.LogOr, inverted, [Node.new_overlapping(it, me), touch]))

    def ext_touching(self, o):
        with coherent(self, o):
            me, it = Node.new_primary(), o._node()
            touch = Node.new_geometrical_boolean(Node.GeometricalOp.And, Node.new_edges(me), it)
            return self._op(Node.new_logical_boolean(Node.LogicalOp.LogAnd, False, [Node.new_outside(me, it), Node.new_count_filter(touch, False, 1)]))

    def ext_interacting_with_text(self, texts, pat):
        d = self.d.dup()
        d.merged_semantics = False
        return self._new(d.interacting(texts.d.with_match(pat, False)))

    def ext_rectangles(self, _aligned=False, _bbox=False, w=None, _h=None, _ratio=None, inverted=False):
        """正着放的长方形；给了 w，就要四条边都是这么长。斜着放的，这里一律不算长方形。"""
        with coherent(self):
            ok = self.d.rectangles()
            if w:
                ok = ok.with_bbox_width(dbu(w[0][1]), False).with_bbox_height(dbu(w[0][1]), False)
            return self._new(self.d - ok if inverted else ok)

    def endcap(self, metal, long, least=None):
        """孔的四边，金属要包住：至少有一对相对的边（或者只差一边）多包出 long。"""
        with coherent(self, metal):
            d, m = self.d, metal.d
            bad = d.non_rectangles() + d.interacting(d - m)
            far = max(dbu(long), dbu(least or 0))
            d = d.interacting(d - m.sized(-far))                                     # 四边都包得够的占绝大多数，先放过它们。剩下的只看孔旁边那一小块金属：
            m = m & d.sized(4 * far)                                                 # 一大片金属上有几千个顶点，每个孔都和它们比一遍，慢几百倍
            ep = d.enclosed_check(m, dbu(long), whole_edges=True, metrics=R.Projection, rect_filter=ONE_OR_OPPOSITE)
            bad += d.interacting(ep.first_edges())
            if least:
                bad += d.interacting(d.enclosed_check(m, dbu(least)).first_edges())
            return self._new(bad.merged())

    def ext_extended(self, out, in_): return self._new(self._edges().d.extended(0, 0, dbu(out), dbu(in_), False).merged(True, 0))

    def ext_extents(self):
        with coherent(self):
            return self._new(self.d.extents().merged(True, 0))

    def ext_enlarge_inside(self, o, far, step):
        """一小步一小步地长大，每一步都不许长出 o：量的是在 o 里面绕着走有多远。

        原文老老实实走满 200 步。这里省掉看不出差别的那些：run.need 是等着被盖住的图形，o 的哪一块里已经全盖住了，那一块就不用再长。"""
        n, pool, done = int(far / step + 0.5), o.d.merged(), []
        need = self.run.need.d if self.run.need else None
        if need is not None:
            pool = pool.interacting(need)
        out = self.d & pool
        for k in range(1, n + 2):
            width = step if k <= n else far - n * step
            if width > 0.001:
                out = out.sized(dbu(width), dbu(width), 3) & pool
            if need is not None and k in (5, 10, 20, 40, 80, 120, 160):
                need = need - out
                busy = pool.interacting(need)
                done.append(out - busy)
                need, out, pool = need & busy, out & busy, busy
                if pool.is_empty():
                    break
        for d in done:
            out = out + d
        return self._new(out)

    def _measure(self, kind, o, v, metric, edges, points, overlaps, ortho, lo, hi, with_lo, with_hi, polygon_output):
        """四种检查共用的一段。kind 是 width、space、separation、enclosed。"""
        two = [self] if o is None else [self, o]
        other = [] if o is None else [o.d]
        limit = hi + (1e-6 if with_hi and o is not None else 0)
        with coherent(*two, on=kind != "width"):
            f = getattr(self.d, kind + "_check")
            if overlaps:
                out = f(*other, dbu(v), ignore_angle=180, **metric.kw, **TOUCH.kw)
                near = out.processed(Abutting())
                out.process(DropCorners(near))
                return self._new(out)._poly(polygon_output)
            out = f(*other, dbu(v), ignore_angle=limit, **metric.kw)
            usual = o is None or (lo, hi, with_lo, with_hi) == (0, 90, True, False)
            if not edges and not points:
                out = out.with_distance(1, None, False)
                out = out.with_angle_both(kdb.Edges.OrthoEdges, False) if ortho else out
            elif edges != points or not usual:
                zero = out.with_distance(0, 1, False).edges()
                out = out.with_distance(1, None, False)
                a = self.d.interacting(zero)
                b = [] if o is None else [o.d.interacting(zero)]
                for x in (a, *b):
                    x.min_coherence = True
                m = metric.kw["metrics"]
                g = lambda r, k, *os, **kw: getattr(r, k + "_check")(*os, dbu(v), metrics=m, **kw)                   # noqa: E731
                e90 = g(a, kind, *b, ignore_angle=90, min_projection=1)
                e180 = e_all = inv90 = inv180 = None
                if o is None:
                    back = {"width": "space", "space": "width"}[kind]
                    e180 = g(a, kind, ignore_angle=180, max_projection=1)
                    inv90, inv180 = g(a, back, ignore_angle=90, min_projection=1), g(a, back, ignore_angle=180, max_projection=1)
                else:
                    e_all = g(a, kind, *b, ignore_angle=180)
                    if kind == "separation":
                        inv90 = g(a, "width", ignore_angle=90, min_projection=1) + g(b[0], "width", ignore_angle=90, min_projection=1)
                        inv180 = g(a, "width", ignore_angle=180, max_projection=1) + g(b[0], "width", ignore_angle=180, max_projection=1)
                out = out + at_corners(e90, e180, e_all, inv90, inv180, edges, points, ortho, lo, hi, with_lo, with_hi)
            return self._new(out)._poly(polygon_output)

    def _call(self, kind, o, v, metric=EUCLIDIAN, consider_intersecting_edges=True, consider_touch_points=True, consider_overlaps_as_errors=False,
              ignore_non_axis_aligned_edges=False, min_angle=0, max_angle=90, include_min_angle=True, include_max_angle=False, polygon_output=False):
        return self._measure(kind, o, v, metric, consider_intersecting_edges, consider_touch_points, consider_overlaps_as_errors, ignore_non_axis_aligned_edges,
                             min_angle, max_angle, include_min_angle, include_max_angle, polygon_output)

    def ext_width(self, v, **kw): return self._call("width", None, v, **kw)
    def ext_space(self, v, **kw): return self._call("space", None, v, **kw)
    def ext_separation(self, o, v, **kw): return self._call("separation", o, v, **kw)
    def ext_enclosed(self, o, v, **kw): return self._call("enclosed", o, v, **(kw | {"metric": PROJECTION}))        # 原文不管给什么，都用 projection

    def ext_overlap(self, o, v, metric=EUCLIDIAN, consider_intersecting_edges=True, consider_touch_points=True, polygon_output=False):
        assert not consider_intersecting_edges and not consider_touch_points
        a, b = (self, o) if isinstance(self.d, R) and isinstance(o.d, R) else (self._edges(), o._edges())
        with coherent(a, b):
            return self._new(a.d.overlap_check(b.d, dbu(v)).with_distance(1, None, False))._poly(polygon_output)


# ───────────────────────────────── 读规则文件 ─────────────────────────────────
ENDCAP = re.compile(r"\.drc\(if_any\( !rectangles, primary-secondary\((\w+)\), \((?:if_any\(enclosed\(\w+\) < ([\d.]+)\.um, |\()enclosed\(\w+, projection, whole_edges, one_side_allowed, "
                    r"two_opposite_sides_allowed\) < ([\d.]+)\.um\)\)+")


def python(s: str) -> str:
    """一句 Ruby 翻成 Python。长度一律用微米。"""
    s = ENDCAP.sub(lambda m: f".endcap({m[1]}, {m[3]}, {m[2]})", s)
    s = re.sub(r'source\.(polygons|labels)\("(\d+)/(\d+)"\)', r"\1(\2, \3)", s)
    s = re.sub(r"(\d)\.dbu\b", r"\1*0.001", re.sub(r"\.um2?\b", "", s))
    s = re.sub(r"\btrue\b", "True", re.sub(r"\bfalse\b", "False", re.sub(r"\bnil\b", "None", s)))
    s = re.sub(r"\b([a-z_]+): ", r"\1=", s)
    return re.sub(r"\.([a-z_]\w*)(?![\w(])", r".\1()", s)


def parse() -> tuple[dict[str, str], list[tuple[str, str, list[str]]]]:
    """中间图层：名字 → 怎么算；规则：（名字，说明，那一小段）。最后一句的值就是错的地方，可以有几样。"""
    text = DECK.read_text(encoding="utf-8")
    text = text[text.index('Activ = source.polygons("1/0")'):text.index('puts("Number of DRC errors')]
    layers, rules, block = {}, [], None
    for s in map(str.strip, text.splitlines()):
        if block is None:
            if not s or s == "end" or re.match(r"#|if \$(fillerRules|latchUpRules|recommendedRules)$", s):         # 这三个开关默认都开着
                continue
            if re.match(r"-> (\(;.*?\) )?do$", s):
                block = []
            else:
                name, how = re.match(r"(\w+) = (.*)$", s).groups()
                layers[name] = python(how)
        elif m := re.match(r'end\.\(\)(?:\.output\("(.*?)", "(.*)"\))?$', s):
            k = next((i for i, t in enumerate(block) if t.startswith("[")), len(block) - 1 if len(block) and ".drc(if_any(" not in " ".join(block) else None)
            k = next(i for i, t in enumerate(block) if ".drc(if_any(" in t) if k is None else k
            steps, last, name, say = block[:k], " ".join(block[k:]), m[1], m[2]
            if last.startswith("["):
                last, name, say = re.match(r'(\[.*\])\.each \{ \|result\| result\.output\("(.*?)", "(.*)"\) \}$', last).groups()
            rules.append((name, say, [*map(python, steps), "found = " + python(last)]))
            block = None
        elif s:
            block.append(s)
    return layers, rules


NEED = {"LU.a": "PAct_NWell", "LU.c": "Abut_NWell_Tie", "LU.c1": "Abut_PWell_Tie", "LU.d": "NAct_NWell", "LU.d1": "PWell_Tie_wo_varicap_abut"}      # 这几条在等哪些图形被盖住


class Names(dict):
    """要用哪一层，才去算哪一层；算过的记着。"""

    def __init__(self, run: drc.Run, layers: dict[str, str]):
        super().__init__(acute_limit=3, projection=PROJECTION)
        shapes = lambda cls: lambda a, b: Shapes(run, run.shapes(cls, a, b).d)              # noqa: E731
        self["polygons"], self["labels"], self.layers = shapes(R), shapes(kdb.Texts), layers | OWN

    def __missing__(self, name):
        if name not in self.layers:
            raise KeyError(name)
        self[name] = eval(self.layers[name], {}, self)  # noqa: S307  规则文件是 PDK 里的
        return self[name]


# 认得的报告：照样查，照样数，只是不算错。认它的条件写得很死，新的毛病躲不到它后面：把规则里的一处换掉再查，就得一处也没有；
# 说得出该有几处的，还要正好是那么多。（换掉什么，换成什么，每样东西一处，为什么）
KNOWN = {
    "Pad.d1R": ("11.2", "8.1", "Passiv_dfpad", "每个焊盘一处，开口离 IO 单元 8.1 µm，建议 11.2。两样都是 IHP 画的，也是它要这样摆的"),
    "NW.d": ("(NActLV,", "(NActLV_out,", None, "它要管的是 N 阱外面的 N+，报的却全在阱里面，在阱的内拐角旁边；真在外面的，一处也没有报"),
}
# NW.d 的出处：SG13G2 版图规则 0.4 版，5.1 节和图 5.1。NW.d 说的是 N 阱外面的 N+，离阱至少 0.31 µm；阱里面的 N+ 归 NW.e 管，阱要包住它 0.24 µm。
# IHP 的文件从阱的边量到每一块 N+，没有问它在不在外面：阱里面的一条 N+ 从阱的内拐角旁边经过，也被量到了。这里再问一遍，只问不是整个在阱里面的 N+
OWN = {"NActLV_out": "NActLV._new(NActLV.d.not_inside(NWell.d.merged()))"}         # 原文里没有的图层：没有整个躲在 N 阱里面的 N+


def solve(steps: list[str], names) -> list:
    room = collections.ChainMap({}, names)
    for s in steps:
        exec(s, {}, room)  # noqa: S102  规则文件是 PDK 里的
    found = room["found"]
    return [x.d for x in (found if isinstance(found, list) else [found])]


def known(name: str, steps: list[str], n: int, names) -> str:
    """是认得的那一种，就说出它是什么；不是，返回空的。"""
    if name not in KNOWN or not n:
        return ""
    old, new, each, why = KNOWN[name]
    stricter = [s.replace(old, new) for s in steps]
    assert stricter != steps, name
    right = each is None or n == names[each].d.merged().count()
    return why if right and not any(d.count() for d in solve(stricter, names)) else ""


def check(gds: Path, only: str = ".", clock: bool = False, top: str = "") -> dict[str, tuple[int, str, str, str]]:
    """每条规则：（几处，第一处在哪，说明，认得的话是哪一种）。"""
    layers, rules = parse()
    run = drc.Run(gds, top)
    names, out = Names(run, layers), {}
    for name, say, steps in rules:
        if not re.search(only, name):
            continue
        t0 = time.time()
        run.need = names[NEED[name]] if name in NEED else None
        found = solve(steps, names)
        n = sum(d.count() for d in found)
        out[name] = (n, next((drc.where(d) for d in found if d.count()), ""), say, known(name, steps, n, names))
        if clock:
            print(f"{time.time() - t0:8.1f} s  {name:<15}{n}", flush=True)
    return out


def report(gds: Path, only: str, clock: bool) -> int:
    t0 = time.time()
    got = check(gds, only, clock)
    seen = {k: v for k, v in got.items() if v[0]}
    bad = {k: v for k, v in seen.items() if not v[3]}
    for k, (n, where, say, why) in seen.items():
        print(f"{k:<14}{n:>5} 处   " + (f"认得：{why}" if why else f"第一处 {where:<20}{say[:100]}"))
    lu = [k for k in got if k.startswith("LU")]
    if lu:
        print(f"闩锁的 {len(lu)} 条（{'、'.join(lu)}）：{sum(got[k][0] for k in lu)} 处")
    print(f"{'FAIL' if bad else 'PASS'}  额外规则查了 {len(got)} 条，" + (f"{len(bad)} 条有错" if bad else "0 条有错")
          + (f"，{len(seen) - len(bad)} 条的报告是认得的" if len(seen) > len(bad) else "") + f"；用了 {time.time() - t0:.0f} 秒")
    print(f"%OL_METRIC_I chip__extra_error__count {sum(v[0] for v in bad.values())}")
    return 0


# ───────────────────────────────── 自己考自己 ─────────────────────────────────
def contact(x, y): return 6, x - .08, y - .08, x + .08, y + .08


def vias(dx, dy): return [(19, i * dx, j * dy, i * dx + .19, j * dy + .19) for i in range(5) for j in range(5)]


def abutted(far): return [(1, -1, 1, .58 + far, 2), (1, 0, 0, .58 + far, 1), (5, -.5, .7, -.37, 2.3), contact(.5, 1.5)]     # 上面一条是源极，下面一条是挨着它的抽头，孔只在源极上


# 规则：（合格的数，不合格的数，照这个数画哪些长方形：图层号、左、下、右、上）。每一种检查的办法至少有一题
EXAM = {
    "LU.a": (19, 21, lambda v: [(31, -2, -2, v + 6, 3), (1, 0, 0, 1, 1), contact(.5, .5), (1, 1 + v, 0, 2 + v, 1), (14, .7 + v, -.3, 2.3 + v, 1.3)]),
    "LU.c": (5, 8, lambda v: [*abutted(v), (31, -3, -2, v + 4, 4), (14, -1.3, 1, v + 1, 2.3)]),
    "LU.c1": (5, 8, lambda v: [*abutted(v), (14, -.3, -.3, v + 1, 1)]),
    "LU.d": (5, 8, lambda v: [(1, 0, 0, .58 + v, 1), contact(.5, .5), (31, -2, -2, v + 4, 3)]),
    "LU.d1": (5, 8, lambda v: [(1, 0, 0, .58 + v, 1), contact(.5, .5), (14, -.3, -.3, v + 1, 1.3)]),
    "NW.a": (.64, .60, lambda v: [(31, 0, 0, v, 3)]),
    "NW.c": (.32, .30, lambda v: [(31, 0, 0, 3, 3), (1, v, 1, 2, 2), (14, v - .2, .8, 2.2, 2.2)]),
    "pSD.b": (.32, .30, lambda v: [(14, 0, 0, 1, 1), (14, 1 + v, 0, 2 + v, 1)]),
    "pSD.c": (.19, .17, lambda v: [(31, 0, 0, 4, 4), (1, 1, 1, 2, 2), (14, 1 - v, 1 - v, 2 + v, 2 + v)]),
    "pSD.d": (.19, .17, lambda v: [(1, 0, 0, 1, 1), (14, 1 + v, 0, 2.5 + v, 1)]),
    "TGO.b": (.28, .26, lambda v: [(44, 0, 0, 2, 2), (1, 2 + v, 0, 3 + v, 1)]),
    "Gat.c": (.19, .17, lambda v: [(1, 0, 0, 2, 1), (5, .5, -v, .63, 1 + v)]),
    "M1.c1": (.05, .04, lambda v: [contact(0, 0), (8, -.08 - v, -.08, .08 + v, .08)]),
    "M2.d": (.73, .70, lambda v: [(10, 0, 0, .2, v)]),
    "V1.b1": (.49, .41, lambda v: vias(v, .41)),
    "Pad.dR": (26, 24, lambda v: [(9, 0, 0, 60, 60), (41, 0, 0, 60, 60), (39, 60 + v, 0, 64 + v, 60), (1, 60 + v, 0, 64 + v, 60)]),
    "Slt.c.M5": (29, 31, lambda v: [(67, 0, 0, v, 100)]),
}


def ask(rule: str, name: str, boxes: list) -> tuple[int, str, str, str]:
    ly = kdb.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("top")
    for num, *b in boxes:
        top.shapes(ly.layer(num, 0)).insert(kdb.DBox(*b))
    f = OUT / f"{name}.gds"
    ly.write(str(f))
    return check(f, rf"^{re.escape(rule)}$")[rule]


def selftest() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    wrong = 0
    for rule, (good, bad, boxes) in EXAM.items():
        n = [ask(rule, f"{rule}_{v:g}", boxes(v))[0] for v in (good, bad)]
        ok = n[0] == 0 < n[1]
        wrong += not ok
        print(f"  {'ok  ' if ok else '不对'}  {rule:<9}{good:>5g} 报 {n[0]} 处，{bad:>5g} 报 {n[1]} 处")
    # 认得的报告也要考：只放过原来那一种，旁边多出一处真的就不放过
    pad = lambda *far: [(9, 0, 0, 60, 60), (41, 0, 0, 60, 60), *((1, 60 + d, 20 * i, 64 + d, 20 * i + 5) for i, d in enumerate(far))]                    # noqa: E731
    well = [(31, 0, 0, 10, 3), (31, 0, 3, 5, 6)]                       # 一块 L 形的 N 阱，(5, 3) 是内拐角
    tie, stray = (1, 4, 2.46, 9, 2.76), (1, 10.28, 1, 11, 2)          # 一条 N+ 在阱里面，从内拐角旁边经过；一块在外面，只离开 0.28 µm
    for rule, say, boxes, want in (("Pad.d1R", "8.1 µm 有一块", pad(8.1), True), ("Pad.d1R", "8.0 µm 有一块", pad(8.0), False), ("Pad.d1R", "8.1 µm 有一块，10 µm 又有一块", pad(8.1, 10), False),
                                   ("NW.d", "阱里面有一块", [*well, tie], True), ("NW.d", "阱外面 0.28 µm 有一块", [*well, stray], False), ("NW.d", "两块都有", [*well, tie, stray], False)):
        got = ask(rule, "known", boxes)
        ok = got[0] > 0 and bool(got[3]) == want
        wrong += not ok
        print(f"  {'ok  ' if ok else '不对'}  {rule:<9}{say}：报 {got[0]} 处，{'认得' if got[3] else '不认得'}")
    print("FAIL  额外规则" if wrong else f"PASS  额外规则：{len(EXAM)} 条各画两块小版图，该报的报，不该报的不报；认得的报告只放过原来那一种")
    return 1 if wrong else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]:
        sys.exit(selftest())
    only = a[a.index("--only") + 1] if "--only" in a else "."
    files = [x for x in a if not x.startswith("--") and x != only]
    if len(files) != 1:
        sys.exit(__doc__)
    sys.exit(report(Path(files[0]), only, "--time" in a))
