"""让 KiCad 把原理图导出成 SVG，再把里面的线条和文字读出来。

SVG 里只剩颜色和线条，看不出哪一笔是引脚、哪一笔是连线。所以导出时用我们自己的一套颜色主题：
每种东西一个专用的颜色，看颜色就知道画的是什么（MARKS）。
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from . import kicad

NS = "{http://www.w3.org/2000/svg}"
NUMBER = r"-?\d+(?:\.\d+)?"

# 网页上的角色（和书里别的图用同一套 CSS 变量），后面是浅色主题里的颜色
ROLES = {"fig-wire": "#3b495c", "fig-ink": "#18212c", "fig-ink2": "#56647a", "comb": "#1f56c9",
         "comb-bg": "#e4ecfc", "data": "#0b7a75"}
# 图上的每种东西（名字是 KiCad 主题里的）是什么角色
KINDS = {"wire": "fig-wire", "junction": "fig-wire", "component_outline": "comb",
         "component_body": "comb-bg",
         "pin": "comb", "pin_name": "fig-ink", "pin_number": "fig-ink2",
         "reference": "comb", "value": "fig-ink", "fields": "fig-ink2", "label_local": "data",
         "no_connect": "fig-ink2", "note": "fig-ink2"}


def _marks() -> dict[str, str]:
    """颜色 -> 是什么东西。角色相同的几种，颜色只差一点点，眼睛看不出，程序分得清。"""
    out: dict[str, str] = {}
    for kind, role in KINDS.items():
        c = int(ROLES[role][1:], 16)
        while f"#{c:06X}" in out:
            c += -1 if c & 0xFF else 0x100
        out[f"#{c:06X}"] = kind
    return out


MARKS = _marks()


def export(sch: Path, out: Path) -> Path:
    """导出一张图纸。文件名由 KiCad 按图纸名定。"""
    colors = {kind: "rgb({}, {}, {})".format(*bytes.fromhex(c[1:])) for c, kind in MARKS.items()}
    kicad.env()                                                     # 先有设置目录，再往里放主题
    theme = kicad.home / "10.0" / "colors" / "book.json"
    theme.parent.mkdir(parents=True, exist_ok=True)
    theme.write_text(json.dumps({"meta": {"name": "book", "version": 6}, "schematic": colors}),
                     encoding="utf-8")
    out.mkdir(parents=True, exist_ok=True)
    kicad.must(kicad.cli("sch", "export", "svg", "-o", out, "--theme", "book",
                         "--exclude-drawing-sheet", "--no-background-color", sch), "导出 SVG")
    return out / f"{sch.stem}.svg"


# ---- 线条 ------------------------------------------------------------------------------------
def path(d: str) -> list[tuple[str, list[float]]]:
    """<path d="…"> 拆成 [(命令, 数字)]。KiCad 只用绝对坐标的 M L A C Z。"""
    size = {"M": 2, "L": 2, "A": 7, "C": 6, "Z": 0}
    out = []
    for c, rest in re.findall(r"([MLACZ])([^MLACZ]*)", d):
        n, k = [float(v) for v in re.findall(NUMBER, rest)], size[c]
        if not k:
            out.append((c, []))
        for i in range(0, len(n), k or 1):                          # M 后面多出来的点就是 L
            out.append(("L" if c == "M" and i else c, n[i:i + k]))
    return out


def points(d: str) -> list[tuple[float, float]]:
    """经过的点，圆弧只算两头。也接受 <polyline points="…">。"""
    if "M" not in d:
        n = [float(v) for v in re.findall(NUMBER, d)]
        return list(zip(n[0::2], n[1::2]))
    out = []
    for c, n in path(d):
        out += [(n[5], n[6])] if c == "A" else list(zip(n[0::2], n[1::2]))
    return out


# ---- 文字 ------------------------------------------------------------------------------------
def words(svg: Path) -> list[tuple[str, float, float, float, float]]:
    """图上每段文字实际占的方框：(文字, x0, y0, x1, y1)，毫米。

    KiCad 把字母画成一笔一笔的线，放在 <g class="stroked-text"> 里，<desc> 里是原文。
    """
    out = []
    for g in ET.parse(svg).getroot().iter(f"{NS}g"):
        if g.get("class") != "stroked-text":
            continue
        pts = [q for p in g.iter(f"{NS}path") for q in points(p.get("d", ""))]
        if pts:
            xs, ys = [q[0] for q in pts], [q[1] for q in pts]
            text = (g.findtext(f"{NS}desc") or "").strip()
            out.append((text, min(xs), min(ys), max(xs), max(ys)))
    return list(dict.fromkeys(out))                                 # 每个符号画了两遍：先底色，后线条
