"""正面和反面看上去什么样：把 KiCad 画的单色图（铜、阻焊、丝印）叠起来，涂上真的板子的颜色。

KiCad 每层画一张图，坐标写到 0.1 微米，一块焊盘二十个点，一张图几百 KB。网页上用不着那么细：
坐标只留到 0.01 毫米，写成相对的，一笔接一笔的线连成一笔，文件就小了一大半。
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from . import svg

BOARD, COPPER, PAD, INK, HOLE = "#1d6343", "#2d8159", "#dcb95a", "#f2f3ec", "#20262b"
BLACK = "#000000"


def _shapes(f: Path) -> list[tuple]:
    """[("fill", 颜色, [[点, …], …]) 或 ("line", 颜色, 线宽, [点, …]) 或 ("disc", 颜色, x, y, r)]"""
    out = []

    def look(node, style):
        for e in node:
            tag, here = e.tag.replace(svg.NS, ""), dict(style)
            here.update(re.findall(r"([\w-]+)\s*:\s*([^;]+)", e.get("style", "")))
            color = here.get("fill", "none") if here.get("fill",
                                                         "none") != "none" else here.get("stroke",
                                                                                         BLACK)
            if tag == "g":
                look(e, here)
            elif tag == "circle":
                x, y, r = (float(e.get(k)) for k in ("cx", "cy", "r"))
                if here.get("fill") == "none":                     # 空心的圆：当成一圈线
                    out.append(("ring", color, float(here["stroke-width"]), x, y, r))
                else:
                    out.append(("disc", color, x, y, r))
            elif tag == "path" and here.get("fill", "none") != "none":
                rings = [svg.points("M" + t) for t in e.get("d").split("M")[1:]]
                out.append(("fill", color, rings))
            elif tag == "path":
                out.append(("line", color, float(here["stroke-width"]), svg.points(e.get("d"))))
            elif tag == "rect":
                x, y, w, h = (float(e.get(k)) for k in ("x", "y", "width", "height"))
                out.append(("fill", color, [[(x, y), (x + w, y), (x + w, y + h), (x, y + h)]]))
    look(ET.parse(f).getroot(), {})
    return out


def _go(pts: list, close: bool) -> str:
    """一串点 -> 相对坐标的路径，单位 0.01 毫米；挪动不到一格的点跳过。"""
    grid = [(round(x * 100), round(y * 100)) for x, y in pts]
    out, (px, py) = [f"M{grid[0][0]} {grid[0][1]}"], grid[0]
    for x, y in grid[1:]:
        if (x, y) != (px, py):
            out.append(f"l{x - px} {y - py}")
            px, py = x, y
    return "".join(out).replace(" -", "-") + ("z" if close else "")


def _layer(f: Path, dark: str, light: str = "") -> str:
    """一层的全部图形，黑色的涂成 dark，白色的（孔）涂成 light。"""
    def disc(x, y, r, how):
        return f'<circle cx="{x * 100:.0f}" cy="{y * 100:.0f}" r="{r * 100:.0f}" {how}/>'

    fills, lines, discs = {}, {}, []
    for kind, color, *rest in _shapes(f):
        paint = dark if color == BLACK else light
        if not paint:
            continue
        if kind == "fill":
            fills.setdefault(paint, []).extend(_go(r, True) for r in rest[0] if len(r) > 2)
        elif kind == "disc":
            discs.append(disc(*rest, f'fill="{paint}"'))
        elif kind == "ring":
            w, x, y, r = rest
            pen = f'fill="none" stroke="{paint}" stroke-width="{w * 100:.0f}"'
            discs.append(disc(x, y, r, pen))
        else:
            lines.setdefault((paint, rest[0]), []).append(rest[1])
    out = []
    for p, d in fills.items():
        rule = "evenodd" if p == dark else "nonzero"
        out.append(f'<path fill="{p}" fill-rule="{rule}" d="{"".join(d)}"/>')
    for (p, w), runs in lines.items():
        joined = []
        for r in runs:                                             # 首尾相接的几笔连成一笔
            if joined and joined[-1][-1] == r[0]:
                joined[-1] += r[1:]
            else:
                joined.append(list(r))
        out.append(f'<path fill="none" stroke="{p}" stroke-width="{w * 100:.1f}" '
                   'stroke-linecap="round" stroke-linejoin="round" '
                   f'd="{"".join(_go(r, False) for r in joined)}"/>')
    return "".join(out + discs)


def draw(b, layers: Path, holes: list, side: str) -> str:
    """side 是 F 或 B，holes 是 board.json 里的孔。反面照翻过来看的样子画。"""
    (w, h), r = b.SIZE, b.CORNER
    body = [f'<rect width="{w * 100:g}" height="{h * 100:g}" rx="{r * 100:g}" fill="{BOARD}"/>',
            _layer(layers / f"{side}_Cu.svg", COPPER), _layer(layers / f"{side}_Mask.svg", PAD)]
    ink = layers / f"{side}_Silkscreen.svg"
    if ink.exists():
        body.append(_layer(ink, INK))
    d = _layer(layers / "F_Cu.svg", "", HOLE)          # 孔在铜层的图上是白的，两面都看得见；没有铜的孔不在那张图上
    for (x, y), wide in ((q["at"], q["drill"]) for q in holes if not q["plated"]):
        d += f'<circle cx="{x * 100:.0f}" cy="{y * 100:.0f}" r="{wide * 50:.0f}" fill="{HOLE}"/>'
    flip = f' transform="translate({w * 100:g} 0) scale(-1 1)"' if side == "B" else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w * 100:g} {h * 100:g}" '
            f'width="{w * 12:g}" height="{h * 12:g}"><g{flip}>{"".join(body)}{d}</g></svg>\n')
