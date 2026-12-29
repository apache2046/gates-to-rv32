#!/usr/bin/env python3
"""把一个版图画成 SVG：python3 look.py 单元名 | 版图文件。结果在 build/look/，用浏览器打开。只用标准库。"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cells  # noqa: E402
import rules  # noqa: E402
from stick import ROW, Cell  # noqa: E402

PAINT = [("nwell", "#f3ead2", 1.0), ("diff", "#7fbf7f", 0.9), ("poly", "#d9534f", 0.75), ("licon1", "#333333", 0.9), ("li1", "#4a7fc1", 0.55), ("mcon", "#111111", 0.9), ("met1", "#9b59b6", 0.45)]
SPEC = dict(pins={"A": "in", "B": "in", "Y": "out"}, wn=0.65, wp=1.0)          # 单独的文件当作练习里的与非门


def svg(c: Cell, scale: float = 0.14) -> str:
    s = c.finish()
    pad = 240
    w, h = (c.width + 2 * pad) * scale, (ROW + 2 * pad) * scale
    X, Y = lambda x: (x + pad) * scale, lambda y: (ROW + pad - y) * scale
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h + 40:.0f}" viewBox="0 0 {w:.0f} {h + 40:.0f}"><rect width="100%" height="100%" fill="white"/>']
    for layer, col, a in PAINT:
        for r, n in s[layer]:
            o.append(f'<rect x="{X(r[0]):.1f}" y="{Y(r[3]):.1f}" width="{(r[2] - r[0]) * scale:.1f}" height="{(r[3] - r[1]) * scale:.1f}" fill="{col}" fill-opacity="{a}"><title>{layer} {n or ""} {r}</title></rect>')
    o.append(f'<rect x="{X(0):.1f}" y="{Y(ROW):.1f}" width="{c.width * scale:.1f}" height="{ROW * scale:.1f}" fill="none" stroke="#555" stroke-dasharray="4 3"/>')
    for d in c.devices:
        o.append(f'<text x="{X(d["x"]):.1f}" y="{Y(ROW / 2 - 40):.1f}" font-size="11" font-family="monospace" text-anchor="middle">{d["g"]}</text>')
    for k, (layer, col, _) in enumerate(PAINT[1:]):
        o.append(f'<rect x="{8 + 62 * k}" y="{h + 14:.0f}" width="11" height="11" fill="{col}"/><text x="{22 + 62 * k}" y="{h + 24:.0f}" font-size="11" font-family="monospace">{layer}</text>')
    return "\n".join(o + ["</svg>", ""])


if __name__ == "__main__":
    what = sys.argv[1]
    c = cells.read(Path(what).read_text(encoding="utf-8"), Path(what).stem, SPEC) if "." in what else cells.load(what)
    f = HERE / "build" / "look" / f"{c.name}.svg"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(svg(c), encoding="utf-8")
    bad = rules.check(c)
    print(f"{f.relative_to(HERE)}：{c.sites} 格，{len(c.devices)} 只晶体管，" + ("规则合格" if not bad else f"规则有 {len(bad)} 处不对"))
