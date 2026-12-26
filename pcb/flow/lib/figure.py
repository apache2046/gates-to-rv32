"""把原理图里的一个框做成网页上的插图。

KiCad 的 SVG 直接放到网页上有三个毛病：整张图纸缩到页面那么宽就看不清；字母是一笔一笔画的，
一个框就有几百 KB；颜色是写死的，深色主题下看不见。这里只留一个框里的内容，笔划字换成真正的文字
（KiCad 在旁边藏了一份），颜色换成书里通用的角色，四边收到刚好装下内容。
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

from .svg import KINDS, MARKS, NS, NUMBER, ROLES, path, points

PAD = 1.5                                                           # 四边留白，毫米


def make(svg: Path, out: Path, box: tuple, title: str = "", cut: bool = False,
         scale: float = 8.0, hide: tuple = ()) -> Path:
    """box 是框的位置（毫米），scale 是每毫米多少像素。框的标题写进 <title>，图上不画。

    cut：只取大图里的一块，正好剪到 box 为止，伸到外面去的线在边上断开。
    hide：box 里面还有一小块不要，碰到它的线和字都不画。
    """
    lines: dict[tuple, dict] = {}                                   # (描边是什么, 线宽, 填充是什么) -> 路径
    texts: dict[str, dict] = {}                                     # 是什么 -> 文字
    used: list[tuple] = []                                          # 画了的东西占的方框
    for tag, e, s in _leaves(ET.parse(svg).getroot(), {}):
        ink = MARKS.get((s.get("stroke") or "").upper())
        fill = MARKS.get((s.get("fill") or "").upper())
        if tag == "text":
            word = (e.text or "").strip()
            x, y = float(e.get("x")), float(e.get("y"))
            if ink and word and word != title and _inside(box, [(x, y)]):
                t, b = _text(e, word, s.get("transform", ""))
                if not (hide and _inside(hide, [b[:2], b[2:]])):
                    texts.setdefault(ink, {})[t] = None             # 字典当有序的集合用：去掉重复的
                    used.append(b)
            continue
        d = _outline(tag, e)
        q = points(d)
        if (ink or fill) and q and _inside(box, q) and not (hide and _inside(hide, q)):
            width = float(s.get("stroke-width", 0)) if ink else 0.0
            lines.setdefault((ink, width, fill), {})[d] = None
            used.append(_bounds(q))
    x0, y0, x1, y1 = box if cut else _bounds([q for b in used for q in (b[:2], b[2:])])
    pad = 0.0 if cut else PAD
    x0, y0, w, h = x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad
    body = [f'<path {_style(*k)} d="{"".join(v)}"/>'
            for k, v in sorted(lines.items(), key=lambda kv: kv[0][2] is None)]        # 有底色的先画
    body += [f'<g class="m" {_paint("fill", k)}>{"".join(v)}</g>' for k, v in texts.items()]
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_n(x0)} {_n(y0)} {_n(w)} {_n(h)}" '
            f'width="{w * scale:.0f}" height="{h * scale:.0f}" '
            f'font-family="Menlo, Consolas, monospace" role="img"><title>{escape(title)}</title>')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(head + "".join(body) + "</svg>\n", encoding="utf-8")
    return out


# ---- 读 KiCad 的 SVG -------------------------------------------------------------------------
def _leaves(e, style: dict):
    """一个个最里层的元素，连同从外层继承下来的样式。"""
    for c in e:
        s = dict(style)
        s.update(re.findall(r"([\w-]+)\s*:\s*([^;]+)", c.get("style") or ""))
        s.update({k: c.get(k) for k in ("fill", "stroke", "stroke-width", "transform") if c.get(k)})
        s = {k: v.strip() for k, v in s.items()}
        if c.get("class") == "stroked-text":                        # 笔划字不要，旁边的真文字才要
            continue
        if len(c):
            yield from _leaves(c, s)
        else:
            yield c.tag.replace(NS, ""), c, s


def _outline(tag: str, e) -> str:
    """矩形、圆、折线都写成 path。"""
    def at(*names):
        return [float(e.get(k, 0)) for k in names]

    if tag == "path":
        return "".join(c + " ".join(map(_n, n)) for c, n in path(e.get("d") or ""))
    if tag == "polyline":
        return "M" + "L".join(f"{_n(a)} {_n(b)}" for a, b in points(e.get("points") or ""))
    if tag == "rect":
        x, y, w, h = at("x", "y", "width", "height")
        corners = ((x, y), (x + w, y), (x + w, y + h), (x, y + h))
        return "M" + "L".join(f"{_n(a)} {_n(b)}" for a, b in corners) + "Z"
    if tag == "circle":
        x, y, r = at("cx", "cy", "r")
        half = f"A{_n(r)} {_n(r)} 0 1 0 "
        return f"M{_n(x - r)} {_n(y)}{half}{_n(x + r)} {_n(y)}{half}{_n(x - r)} {_n(y)}Z"
    return ""


def _text(e, word: str, turn: str) -> tuple[str, tuple]:
    """一段文字的 SVG，和它占的方框。"""
    x, y, size = (float(e.get(k)) for k in ("x", "y", "font-size"))
    anchor = e.get("text-anchor") or "start"
    plain = re.sub(r"[~_]\{([^}]*)\}", r"\1", word)
    rich = re.sub(r"~\{([^}]*)\}", r'<tspan text-decoration="overline">\1</tspan>',
                  escape(word, quote=False))                         # KiCad 的上划线写法 ~{RST}
    low = f'<tspan dy="{_n(size * 0.25)}" font-size="{_n(size * 0.75)}">\\1</tspan>'
    rich = re.sub(r"_\{([^}]*)\}$", low, rich)                      # 末尾的下标 IO_{0}
    w = len(plain) * size * 0.602                                   # 等宽字体的字宽
    a = x - {"start": 0, "middle": w / 2, "end": w}[anchor]
    b = [(a, y - size * 0.8), (a + w, y + size * 0.2)]
    spin = ""
    if turn:                                                        # rotate(角度 x y)：竖着的引脚名
        deg, cx, cy = (float(v) for v in re.findall(NUMBER, turn))
        c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[round(deg) % 360]
        b = [(cx + (u - cx) * c - (v - cy) * s, cy + (u - cx) * s + (v - cy) * c) for u, v in b]
        spin = f' transform="rotate({_n(deg)} {_n(cx)} {_n(cy)})"'
    return (f'<text x="{_n(x)}" y="{_n(y)}" font-size="{_n(size)}" text-anchor="{anchor}"{spin}>'
            f"{rich}</text>"), _bounds(b)


# ---- 写我们的 SVG ----------------------------------------------------------------------------
def _paint(what: str, kind: str | None) -> str:
    """单独打开这张图时用写死的颜色，放在网页里时由 CSS 变量决定。"""
    if kind is None:
        return f'{what}="none"'
    role = KINDS[kind]
    return f'{what}="{ROLES[role]}" style="{what}:var(--{role},{ROLES[role]})"'


def _style(ink, width, fill) -> str:
    a, b = _paint("stroke", ink), _paint("fill", fill)
    if ink and fill:                                                # 一个元素只能有一个 style
        a, b = a.replace('" style="', '|', 1), b.replace('" style="', '|', 1)
        (ca, sa), (cb, sb) = a.rstrip('"').split("|"), b.rstrip('"').split("|")
        return f'{cb}" {ca}" style="{sa};{sb}"' + _pen(width)
    return f"{b} {a}" + (_pen(width) if ink else "")


def _pen(width: float) -> str:
    return f' stroke-width="{_n(width)}" stroke-linecap="round" stroke-linejoin="round"'


def _n(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".") or "0"


def _bounds(q) -> tuple[float, float, float, float]:
    return min(a for a, _ in q), min(b for _, b in q), max(a for a, _ in q), max(b for _, b in q)


def _inside(box, q) -> bool:
    b = _bounds(q)
    return b[2] >= box[0] and b[0] <= box[2] and b[3] >= box[1] and b[1] <= box[3]
