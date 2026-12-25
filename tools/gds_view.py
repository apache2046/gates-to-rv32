"""把一颗芯片的版图变成一个能在浏览器里打开的网页：开关每一层、放大缩小、指着一根线看它叫什么。只用标准库。

    python3 tools/gds_view.py counter [--tag run]        写出 asic/gds/build/counter/run/view.html，用浏览器打开
    python3 tools/gds_view.py counter --json 文件         只要数据（书里嵌在页面上的那个就是这样来的）

单元里面的图形取自最后的 GDS，单元的位置和连线取自 DEF：DEF 里写着每根线属于哪个网络，GDS 里只剩图形。
KLayout、Magic 这样的专业工具能做的事多得多；这一个只求不用另外装软件就能看。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT  # noqa: E402
from gds import need_final, BUILD  # noqa: E402
from gds_draw import LAYER_COLOR  # noqa: E402
from gds_pics import Design, role, seg_rect, short  # noqa: E402
from gds_read import flatten  # noqa: E402

UNIT = 0.005                                               # 数据里的 1 是 5 nm：sky130 的图形都画在 5 nm 的格子上
LAYERS = [   # 从下往上：名字、GDS 里的 (层, 类型)、中文、颜色
    ("nwell", (64, 20), "N 阱", "#4b5a6d"), ("diff", (65, 20), "扩散区", LAYER_COLOR["diff"]), ("tap", (65, 44), "衬底接触", "#8fd3a4"), ("poly", (66, 20), "多晶硅（栅极）", LAYER_COLOR["poly"]),
    ("licon", (66, 44), "接触孔", "#c9d1db"), ("li1", (67, 20), "局部互连", LAYER_COLOR["li1"]), ("mcon", (67, 44), "接触孔", "#c9d1db"),
    ("met1", (68, 20), "第 1 层金属", LAYER_COLOR["met1"]), ("via", (68, 44), "通孔 1–2", "#c9d1db"), ("met2", (69, 20), "第 2 层金属", LAYER_COLOR["met2"]),
    ("via2", (69, 44), "通孔 2–3", "#c9d1db"), ("met3", (70, 20), "第 3 层金属", LAYER_COLOR["met3"]), ("via3", (70, 44), "通孔 3–4", "#c9d1db"),
    ("met4", (71, 20), "第 4 层金属", LAYER_COLOR["met4"]), ("via4", (71, 44), "通孔 4–5", "#c9d1db"), ("met5", (72, 20), "第 5 层金属", LAYER_COLOR["met5"])]
NAMES = [x[0] for x in LAYERS]
ORIENT = {"N": 0, "S": 1, "FN": 2, "FS": 3}                # 原样、转 180°、左右翻、上下翻：标准单元只用这四种


def export(ds: Design) -> dict:
    d, g = ds.final, ds.gds
    q = lambda um: round(um / UNIT)                                                # noqa: E731  微米 → 数据里的单位
    layer_of = {x[1]: k for k, x in enumerate(LAYERS)}
    kinds, cells = {}, []
    insts = []
    for i in d.insts.values():
        if i.cell not in kinds:
            kinds[i.cell] = len(cells)
            m = ds.lef.macros[i.cell]
            polys: dict[int, list] = {}
            for ly, dt, pts, _ in flatten(g, i.cell, set(layer_of)):
                polys.setdefault(layer_of[(ly, dt)], []).append([v for x, y in pts for v in (q(x * g.dbu), q(y * g.dbu))])
            cells.append({"n": short(i.cell), "w": q(m.w), "h": q(m.h), "p": polys,
                          "pins": [[n, NAMES.index(r[0]), *(q(z) for z in r[1:])] for n, p in m.pins.items() if n not in ("VPWR", "VGND", "VPB", "VNB") for r in p["rects"] if r[0] in NAMES]})
        insts.append([kinds[i.cell], q(d.um(i.x)), q(d.um(i.y)), ORIENT.get(i.orient, 0), i.name, role(i)])
    nets, wires = [], []

    def add(net) -> None:
        k = len(nets)
        nets.append(net.name.replace("\\", ""))
        for s in net.segs:
            if s.via:
                for ly, x0, y0, x1, y1 in via_rects(ds, d, s):
                    if ly in NAMES:
                        wires.extend((NAMES.index(ly), k, q(x0), q(y0), q(x1), q(y1)))
            elif s.layer in NAMES:
                r = seg_rect(d, ds.lef, s)
                wires.extend((NAMES.index(s.layer), k, *(q(z) for z in r)))
    for n in d.snets.values():
        add(n)
    for n in d.nets.values():
        add(n)
    return {"name": ds.name, "unit": UNIT, "die": [q(d.um(z)) for z in d.die], "layers": [[n, zh, c] for n, _, zh, c in LAYERS],
            "cells": cells, "insts": insts, "nets": nets, "wires": wires, "power": len(d.snets)}


def via_rects(ds: Design, d, s) -> list[tuple]:
    """一个通孔的几个矩形（微米）：下面的金属、孔、上面的金属。标准通孔查技术 LEF；电源上的通孔阵列由 DEF 自己定义：孔多大、隔多远、几行几列。"""
    x, y = d.um(s.x0), d.um(s.y0)
    if s.via in ds.lef.vias:
        return [(ly, x + a, y + b, x + c, y + e) for ly, a, b, c, e in ds.lef.vias[s.via]]
    v = d.vias.get(s.via)
    if not v or "cutsize" not in v:
        return []
    (cw, ch), (sx, sy) = v["cutsize"], v.get("cutspacing", [0, 0])
    ex0, ey0, ex1, ey1 = v["enclosure"]
    rows, cols = v.get("rowcol", [1, 1])
    w, h = cols * cw + (cols - 1) * sx, rows * ch + (rows - 1) * sy
    lo, cut, hi = v["layers"]
    u = d.um
    out = [(lo, x - u(w / 2 + ex0), y - u(h / 2 + ey0), x + u(w / 2 + ex0), y + u(h / 2 + ey0)), (hi, x - u(w / 2 + ex1), y - u(h / 2 + ey1), x + u(w / 2 + ex1), y + u(h / 2 + ey1))]
    for r in range(rows):
        for c in range(cols):
            a, b = x + u(-w / 2 + c * (cw + sx)), y + u(-h / 2 + r * (ch + sy))
            out.append((cut, a, b, a + u(cw), b + u(ch)))
    return out


PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>
:root {{ color-scheme: dark; --ink: #e6ebf2; --ink2: #b7c1ce; --line: #2c3746; --surface: #161d27; --copper-ink: #e0a878; }}
body {{ margin: 0; background: #0c1016; color: var(--ink); font: 14px/1.6 "PingFang SC","Noto Sans SC","Microsoft YaHei",Arial,sans-serif; }}
main {{ max-width: 1500px; margin: 0 auto; padding: 14px 18px; }}
h1 {{ font-size: 17px; margin: 0 0 8px; }}
.wrow {{ display: flex; flex-wrap: wrap; gap: 10px; margin: 0 0 8px; }}
.seg {{ display: flex; flex-wrap: wrap; gap: 4px; }}
.seg button {{ font: inherit; color: var(--ink); background: var(--surface); border: 1px solid var(--line); border-radius: 7px; padding: 3px 11px; cursor: pointer; }}
.seg button:hover {{ border-color: #6b7f97; }}
.wnote {{ color: var(--ink2); margin-top: 8px; }}
</style></head><body><main><h1>{title}</h1><div id="v"></div></main>
<script>
window.LAB_WIDGETS = {{}};
window.LAB = {{ h: function (t, a, kids) {{ var e = document.createElement(t); for (var k in a) if (k.slice(0, 2) === 'on') e.addEventListener(k.slice(2), a[k]); else if (a[k] !== false && a[k] != null) e.setAttribute(k, a[k]);
  (kids || []).forEach(function (c) {{ e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); }}); return e; }} }};
</script>
<script type="application/json" id="gdsview-data">{data}</script>
<script>{js}</script>
<script>LAB_WIDGETS.gdsview(document.getElementById('v'), {{ height: 760, wheel: 'always' }});</script>
</body></html>
"""


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    tag = argv[argv.index("--tag") + 1] if "--tag" in argv else "run"
    need_final(argv[0], tag)
    ds = Design(argv[0], tag)
    data = export(ds)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    note = f"{len(data['insts']):,} 个单元、{len(data['nets']):,} 个网络、{len(data['wires']) // 6:,} 段金属和通孔，{len(text) / 1e6:.1f} MB"
    if "--json" in argv:
        p = Path(argv[argv.index("--json") + 1])
        p.write_text(text, encoding="utf-8")
    else:
        p = BUILD / argv[0] / tag / "view.html"
        js = (ROOT / "src" / "widgets" / "gdsview.js").read_text(encoding="utf-8")
        p.write_text(PAGE.format(title=f"{argv[0]} 的版图", data=text.replace("<", "\\u003c"), js=js), encoding="utf-8")
    print(f"{p.resolve().relative_to(ROOT)}：{note}。" + ("" if "--json" in argv else "用浏览器打开它"))
    return 0


if __name__ == "__main__":
    import gds_view                                        # 和 gds_pics.py 一样：保证只有一份模块
    sys.exit(gds_view.main(sys.argv[1:]))
