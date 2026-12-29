"""自己的规则检查器：二十来条规则，一条一行。只用标准库。

    python3 mini.py broken/good.txt         查一份小版图
    python3 mini.py                         broken/ 里的全查一遍
    python3 mini.py rules                   有哪些规则

做法：每一层是一张黑白图（plane.py），一格 0.005 µm。量距离用的是方框，不是圆：两个斜着相对的角，方框会比正式的检查
严一点。所以这里说没错，角上的距离一定没错；这里说角上太近，可以再拿正式的检查看一眼。
"""
from __future__ import annotations

import sys
from pathlib import Path

import draw
from kit import HERE, pad
from plane import Plane, planes

LAYERS = ["nwell", "diff", "tap", "poly", "nsdm", "psdm", "licon", "npc", "li1", "mcon", "met1", "via", "met2"]


# ───────────────────────── 每一种规则怎样查：返回犯规的地方 ─────────────────────────
def width(L, a, v): return L[a].thin(v)
def space(L, a, v): return L[a].gaps(v)
def inside(L, a, b, v): return L[a].grow(v) - L[b]                       # a 的四面，b 都要多出 v
def apart(L, a, b, v): return L[a].grow(v) & L[b]


def exact(L, a, v):
    """接触孔、过孔只有一种大小。"""
    out = L[a].new([0] * len(L[a].rows))
    for one in L[a].islands():
        x0, y0, x1, y1 = one.box()
        if abs(x1 - x0 - v) > 1e-6 or abs(y1 - y0 - v) > 1e-6:
            out = out | one
    return out


def area(L, a, v):
    out = L[a].new([0] * len(L[a].rows))
    for one in L[a].islands():
        if one.area() < v - 1e-9:
            out = out | one
    return out


def two_sides(L, a, b, v):
    """孔 a 的四条边里，相邻的两条不能都少于 v：左右两边够，或者上下两边够，就行。"""
    out = L[a].new([0] * len(L[a].rows))
    for one in L[a].islands():
        x0, y0, x1, y1 = one.box()
        ok = False
        for dx, dy in ((v, 0), (0, v)):
            big = one.new([0] * len(one.rows))
            big.paint(x0 - dx, y0 - dy, x1 + dx, y1 + dy)
            ok = ok or not big - L[b]
        if not ok:
            out = out | one
    return out


def past(L, a, b, v):
    """a 跨过 b 以后，还要伸出去 v。在每块 a & b 的上下或左右看：a 到头的那一边，伸出去够不够。"""
    out = L[a].new([0] * len(L[a].rows))
    for g in (L[a] & L[b]).islands():
        x0, y0, x1, y1 = g.box()
        for dx, dy in ((v, 0), (0, v)):
            for s in (-1, 1):
                want = g.new([0] * len(g.rows))
                want.paint(x0 + s * dx, y0 + s * dy, x1 + s * dx, y1 + s * dy)
                want = want | g
                if not g.grow(0.005) & want & L[b] - g:      # 紧挨着的不是 b，才是 a 伸出去的方向
                    out = out | want - L[a] - L[b]
    return out


def channel(L, v):
    """晶体管的 W：沟道在电流的横向上有多宽。"""
    out = L["poly"].new([0] * len(L["poly"].rows))
    for g in (L["poly"] & L["diff"]).islands():
        x0, y0, x1, y1 = g.box()
        beside = g.new([0] * len(g.rows))
        beside.paint(x0 - 0.005, y0, x1 + 0.005, y1)
        w = y1 - y0 if (beside - g) & L["diff"] else x1 - x0             # 左右是源漏，W 就是高
        if w < v - 1e-9:
            out = out | g
    return out


def wide_space(L, a, big, v):
    """比 big 宽的金属，离别的图形要更远。"""
    fat = L[a] - L[a].thin(big)
    out = L[a].new([0] * len(L[a].rows))
    for one in L[a].islands():
        if one & fat:
            out = out | (one & fat).grow(v) & (L[a] - one)
    return out


RULES = [   # 名字，怎样查，参数，手册里的意思
    ("poly.1a", width, ("poly", 0.15), "多晶硅最细 0.15"),
    ("poly.2", space, ("poly", 0.21), "多晶硅之间 0.21"),
    ("poly.8", past, ("poly", "diff", 0.13), "栅极要伸出有源区 0.13"),
    ("poly.7", past, ("diff", "poly", 0.25), "有源区要伸出栅极 0.25"),
    ("difftap.1", width, ("diff", 0.15), "有源区最细 0.15"),
    ("difftap.2", channel, (0.42,), "晶体管的 W 至少 0.42"),
    ("difftap.3", space, ("diff", 0.27), "有源区之间 0.27"),
    ("difftap.8", None, (0.18,), "P 管的有源区，N 阱四面多出 0.18"),
    ("difftap.9", None, (0.34,), "N 管的有源区离 N 阱 0.34"),
    ("licon.1", exact, ("licon", 0.17), "接触孔就是 0.17 见方"),
    ("licon.2", space, ("licon", 0.17), "接触孔之间 0.17"),
    ("licon.5a", None, (0.04,), "有源区四面盖过接触孔 0.04"),
    ("li.1", width, ("li1", 0.17), "局部互连最细 0.17"),
    ("li.3", space, ("li1", 0.17), "局部互连之间 0.17"),
    ("li.5", two_sides, ("licon", "li1", 0.08), "局部互连在接触孔相对的两边多出 0.08"),
    ("li.6", area, ("li1", 0.0561), "一块局部互连至少 0.0561 µm²"),
    ("ct.1", exact, ("mcon", 0.17), "mcon 就是 0.17 见方"),
    ("ct.2", space, ("mcon", 0.19), "mcon 之间 0.19"),
    ("ct.4", inside, ("mcon", "li1", 0.0), "mcon 要整个落在局部互连上"),
    ("m1.1", width, ("met1", 0.14), "第 1 层金属最细 0.14"),
    ("m1.2", space, ("met1", 0.14), "第 1 层金属之间 0.14"),
    ("m1.3", wide_space, ("met1", 3.0, 0.28), "宽过 3 µm 的第 1 层金属，离别的 0.28"),
    ("m1.4", inside, ("mcon", "met1", 0.03), "第 1 层金属四面盖过 mcon 0.03"),
    ("m1.5", two_sides, ("mcon", "met1", 0.06), "第 1 层金属在 mcon 相对的两边多出 0.06"),
    ("m1.6", area, ("met1", 0.083), "一块第 1 层金属至少 0.083 µm²"),
]


def special(name: str, L, v: float) -> Plane:
    n, p = L["diff"] - L["nwell"], L["diff"] & L["nwell"]
    if name == "difftap.8":
        return p.grow(v) - L["nwell"] if p else p
    if name == "difftap.9":
        return n.grow(v) & L["nwell"]
    on = L["licon"] - L["poly"]                                          # licon.5a：落在有源区上的接触孔
    return on.grow(v) - L["diff"] - L["tap"]


def check(rects: list, rules: list = RULES) -> list[tuple[str, str, tuple]]:
    """[(规则, 意思, 出错的地方 x0 y0 x1 y1)]"""
    L, out = planes(rects, LAYERS), []
    for name, how, args, zh in rules:
        bad = how(L, *args) if how else special(name, L, *args)
        out += [(name, zh, one.box()) for one in bad.islands()] if bad else []
    return out


def report(file: Path) -> list[tuple[str, str, tuple]]:
    found = check(draw.load(file)[0])
    print(f"{file.name}：" + (f"{len(found)} 处" if found else "没有错"))
    for name, zh, (x0, y0, x1, y1) in found:
        print(f"  {pad(name, 11)}{pad(zh, 44)}在 x {x0:.3f} – {x1:.3f}，y {y0:.3f} – {y1:.3f}")
    return found


def main(argv: list[str]) -> int:
    if argv == ["rules"]:
        for name, _, _, zh in RULES:
            print(f"  {pad(name, 11)}{zh}")
        return 0
    try:
        return int(any([report(f) for f in ([Path(a) for a in argv] or sorted((HERE / "broken").glob("*.txt")))]) and bool(argv))
    except draw.Bad as e:
        sys.exit(f"FAIL  {e}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
