"""把 KiCad 自己画的一层（SVG 图片，黑白，1 个单位 = 1 mm，y 朝下）也变成一张黑白图，好和自己读出来的比。

只认 KiCad 用到的几种写法：填满的多边形，圆头的线，圆弧，圆。黑的涂上去，白的擦掉（钻孔的地方它画成白的）。
"""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET

from bitmap import Bitmap, capsule, circle


def draw(path, bmp: Bitmap) -> Bitmap:
    h = bmp.h

    def walk(node, style: dict) -> None:
        style = {**style, **dict(re.findall(r"([\w-]+)\s*:\s*([^;]+)", node.get("style", "")))}
        tag, dark = node.tag.rsplit("}", 1)[-1], style.get("fill", "").strip().upper() != "#FFFFFF"
        if tag == "circle":
            cx, cy, r = (float(node.get(k)) for k in ("cx", "cy", "r"))
            bmp.fill(circle(cx, h - cy, 2 * r), dark)
        elif tag == "path":
            d = node.get("d")
            if style.get("stroke", "").strip() == "none":
                bmp.fill([(x, h - y) for x, y in pairs(d)], dark)
            else:
                stroke(d, float(style["stroke-width"]))
        elif tag not in ("svg", "g", "title", "desc", "text"):
            raise SystemExit(f"{path}：没有见过的标签 {tag}")
        for kid in node:
            walk(kid, style)

    def stroke(d: str, w: float) -> None:
        x = y = 0.0
        for op, args in re.findall(r"([MLA])([^MLA]*)", d):
            if op == "A":
                line = svg_arc(x, y, *numbers(args))
            else:                                       # M a b c d 的意思是：抬笔到 (a, b)，再画到 (c, d)
                line = pairs(args) if op == "M" else [(x, y), *pairs(args)]
            for (xa, ya), (xb, yb) in zip(line, line[1:]):
                bmp.fill(capsule(xa, h - ya, xb, h - yb, w))
            x, y = line[-1]

    walk(ET.parse(path).getroot(), {})
    return bmp


def numbers(s: str) -> list[float]:
    return [float(v) for v in re.findall(r"-?\d+\.?\d*", s)]


def pairs(s: str) -> list[tuple[float, float]]:
    v = numbers(s)
    return list(zip(v[::2], v[1::2]))


def svg_arc(x0, y0, r, _ry, _turn, large, sweep, x1, y1):
    """SVG 只给起点、终点、半径，和“走大弧还是小弧、往哪边转”，圆心要自己算。"""
    mx, my, half = (x0 + x1) / 2, (y0 + y1) / 2, math.hypot(x1 - x0, y1 - y0) / 2
    k = math.sqrt(max(0.0, r * r - half * half)) / half * (1 if large != sweep else -1)
    cx, cy = mx - (y1 - y0) / 2 * k, my + (x1 - x0) / 2 * k
    a, b = math.atan2(y0 - cy, x0 - cx), math.atan2(y1 - cy, x1 - cx)
    if sweep and b < a:
        b += 2 * math.pi
    if not sweep and b > a:
        b -= 2 * math.pi
    n = max(2, math.ceil(abs(b - a) * 12))
    return [(cx + r * math.cos(a + (b - a) * t / n), cy + r * math.sin(a + (b - a) * t / n)) for t in range(n + 1)]
