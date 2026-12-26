"""从 KiCad 的符号库里取一个符号：它的图形、每只引脚在哪里朝哪边、外框多大。

库里 y 朝上，图纸上 y 朝下。放到图纸上时还可以转（逆时针 0、90、180、270 度），
可以翻（"x" 上下翻，"y" 左右翻）。place() 是唯一做这个换算的地方；
它对不对，由 tests/orient.py 拿 KiCad 导出的网表来核对。
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import kicad
from .sexp import kid, kids, loads, prop, val


# ---- 库 --------------------------------------------------------------------------------------
@lru_cache(maxsize=None)
def library(name: str) -> dict[str, list]:
    """一个库文件里的全部符号。先找我们自己的库，再找 KiCad 自带的。"""
    f = kicad.OWN / f"{name}.kicad_sym"
    if not f.exists():
        f = kicad.share() / "symbols" / f"{name}.kicad_sym"
    return {s[1]: s for s in kids(loads(f.read_text(encoding="utf-8")), "symbol")}


@lru_cache(maxsize=None)
def symbol(lib_id: str) -> list:
    """lib_id 形如 "Device:R"。返回的定义自成一体，可以直接放进图纸文件。

    库里很多符号只写了“和某某一样，除了这几个属性”（extends），这里展开。
    """
    lib, name = lib_id.split(":", 1)
    if name not in library(lib):
        raise KeyError(f"库 {lib} 里没有符号 {name}")
    node = copy.deepcopy(library(lib)[name])
    base = kid(node, "extends")
    old_name = name
    if base:
        node = _merge(symbol(f"{lib}:{base[1]}"), node)
        old_name = base[1]
    node[1] = lib_id
    for u in kids(node, "symbol"):                     # 里面的单元叫 名字_单元号_画法号，跟着改名
        u[1] = name + u[1][len(old_name):]
    return node


def _merge(parent: list, child: list) -> list:
    """图形用 parent 的；属性同名的换成 child 的，parent 没有的补上。"""
    own = {p[1]: p for p in kids(child, "property")}
    out = []
    for x in copy.deepcopy(parent):
        if isinstance(x, list) and x[0] == "property":
            x = own.pop(x[1], x)
        out.append(x)
    first = next(i for i, x in enumerate(out) if isinstance(x, list) and x[0] == "symbol")
    out[first:first] = own.values()
    # _merge 之前 parent 里的单元已经改成了 parent 的名字
    return out


def _units(lib_id: str, unit: int | None = None):
    """符号里的各个单元；0 号单元的图形每个单元都有。第二种画法（德摩根符号）不用。"""
    for u in kids(symbol(lib_id), "symbol"):
        n, style = map(int, u[1].rsplit("_", 2)[1:])
        if style <= 1 and (unit is None or n in (0, unit)):
            yield n, u


# ---- 引脚 ------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Pin:
    num: str
    name: str
    kind: str                                          # input output passive power_in …
    x: float                                           # 接线的那一端，库坐标，毫米
    y: float
    side: int                                          # 从外端看向器件：0 右，90 上，180 左，270 下
    unit: int
    hidden: bool


@lru_cache(maxsize=None)
def pins(lib_id: str) -> tuple[Pin, ...]:
    out = []
    for n, u in _units(lib_id):
        for p in kids(u, "pin"):
            at = kid(p, "at")
            out.append(Pin(val(p, "number"), val(p, "name"), p[1], float(at[1]), float(at[2]),
                           int(float(at[3])) if len(at) > 3 else 0, n, _hidden(p)))
    return tuple(out)


def _hidden(p: list) -> bool:
    return "hide" in p or val(p, "hide") == "yes"


# ---- 图形：外框、每一笔 ----------------------------------------------------------------------
@lru_cache(maxsize=None)
def strokes(lib_id: str, unit: int = 1, with_pins: bool = True) -> tuple:
    """图形拆成线段 ((x0, y0), (x1, y1))，库坐标。圆用外接的方框代替，圆弧用三点折线代替。"""
    out = []
    for _, u in _units(lib_id, unit):
        for g in (g for g in u if isinstance(g, list)):
            if g[0] == "pin" and (not with_pins or _hidden(g)):
                continue
            pts = _points(g)
            out += zip(pts, pts[1:])
    return tuple(out)


def _points(g: list) -> list[tuple[float, float]]:
    def at(name):
        return float(kid(g, name)[1]), float(kid(g, name)[2])

    if g[0] in ("polyline", "bezier"):
        return [(float(q[1]), float(q[2])) for q in kids(kid(g, "pts"), "xy")]
    if g[0] == "arc":
        return [at("start"), at("mid"), at("end")]
    if g[0] == "pin":
        (x, y), n, a = at("at"), float(val(g, "length")), int(float(kid(g, "at")[3]))
        dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[a]
        return [(x, y), (x + dx * n, y + dy * n)]
    if g[0] == "rectangle":
        (x0, y0), (x1, y1) = at("start"), at("end")
    elif g[0] == "circle":
        (x, y), r = at("center"), float(val(g, "radius"))
        x0, y0, x1, y1 = x - r, y - r, x + r, y + r
    else:
        return []
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


@lru_cache(maxsize=None)
def body(lib_id: str, unit: int = 1) -> tuple[float, float, float, float]:
    """图形的外框，不算引脚：x0 y0 x1 y1，库坐标。"""
    pts = [q for s in strokes(lib_id, unit, with_pins=False) for q in s]
    if not pts:
        return 0, 0, 0, 0
    return _bounds(pts)


def _bounds(pts) -> tuple[float, float, float, float]:
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    return min(xs), min(ys), max(xs), max(ys)


@lru_cache(maxsize=None)
def boxed(lib_id: str, unit: int = 1) -> bool:
    """是不是画成一个方框（芯片都这样画）：有一个矩形正好占满外框。"""
    b = body(lib_id, unit)
    for _, u in _units(lib_id, unit):
        for g in kids(u, "rectangle"):
            if all(abs(a - c) < 0.1 for a, c in zip(_bounds(_points(g)), b)):
                return True
    return False


# ---- 放到图纸上 ------------------------------------------------------------------------------
def place(x: float, y: float, rot: int = 0, mirror: str = "") -> tuple[float, float]:
    """库坐标里的一点，到了图纸上相对符号原点在哪里（y 朝下）。先转，再翻。"""
    y = -y
    for _ in range(rot // 90 % 4):                     # 图纸上逆时针转 90 度：(x, y) 变成 (y, -x)
        x, y = y, -x
    if mirror == "x":
        y = -y
    elif mirror == "y":
        x = -x
    return x + 0.0, y + 0.0


def outward(pin: Pin, rot: int = 0, mirror: str = "") -> tuple[int, int]:
    """从这只引脚接线出去，该往哪个方向走：背着器件。"""
    dx, dy = {0: (-1, 0), 90: (0, -1), 180: (1, 0), 270: (0, 1)}[pin.side]
    x, y = place(dx, dy, rot, mirror)
    return round(x), round(y)


# ---- 封装 ------------------------------------------------------------------------------------
def describe(lib_id: str) -> dict[str, str]:
    s = symbol(lib_id)
    return {k: prop(s, k) for k in ("Reference", "Value", "Footprint", "Datasheet", "Description")}


def footprint_file(fp: str) -> Path:
    """"Package_SO:SOIC-8_…" 在哪个文件里。"""
    lib, name = fp.split(":", 1)
    own = kicad.OWN / f"{lib}.pretty" / f"{name}.kicad_mod"
    if own.exists():
        return own
    return kicad.share() / "footprints" / f"{lib}.pretty" / f"{name}.kicad_mod"
