#!/usr/bin/env python3
"""把 board.json 和 routes.json 画成 SVG：正面红，反面蓝，过孔金色，焊盘灰。不需要 KiCad。

    view.py count4                       整块板，写到 build/count4/view.svg
    view.py count4 --rats                画飞线，不画布好的线：摆放器件时看这一张
    view.py core -o a.svg --box 15 13 33 31     只看一块（x0 y0 x1 y1，毫米），放大了会写上引脚的名字

用浏览器打开；鼠标停在线或者焊盘上，会显示它是谁。
"""
import json
import math
from html import escape
from pathlib import Path

from lib import board, ratsnest

PADS, TRACKS = {"F": "#c9c2b0", "B": "#b8c7d9"}, {"F": "#c53030", "B": "#2b6cb0"}


def _pad(p: dict) -> str:
    fill = f'fill="{PADS[p["side"]]}" fill-opacity="0.9"'
    tip = f"<title>{escape(p['ref'])}.{p['pad']} {escape(p['net'])}</title>"
    if "ring" in p:
        pts = " ".join(f"{x},{y}" for x, y in p["ring"])
        return f'<polygon points="{pts}" {fill}>{tip}</polygon>'
    (x, y), (w, h) = p["at"], p["size"]
    return (f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" rx="{p["radius"]}" '
            f'transform="rotate({-p["angle"]} {x} {y})" {fill}>{tip}</rect>')


def _line(a, b, net: str, color: str, width: float) -> str:
    return (f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{color}" '
            f'stroke-width="{width}" stroke-linecap="round" stroke-opacity="0.75">'
            f'<title>{escape(net)}</title></line>')


def _parts(b: dict) -> list[str]:
    """每个器件占的地方，中间写位号。"""
    out = []
    for p in b.get("parts", ()):
        for ring in p["court"]:
            x, y = [q[0] for q in ring], [q[1] for q in ring]
            w, h = max(x) - min(x), max(y) - min(y)
            out.append(f'<polygon points="{" ".join(f"{u},{v}" for u, v in ring)}" fill="none" '
                       'stroke="#7a7466" stroke-width="0.06"/>')
            size = min(1.6, max(0.6, min(max(w, h) / (0.62 * len(p["ref"]) + 0.4),
                                         min(w, h) * 0.8)))
            mx, my = (max(x) + min(x)) / 2, (max(y) + min(y)) / 2
            turn = f' transform="rotate(-90 {mx} {my})"' if h > w * 1.3 else ""
            out.append(f'<text x="{mx}" y="{my + size * 0.35}" font-size="{size:.2f}"{turn} '
                       f'fill="#222" fill-opacity="0.8">{p["ref"]}</text>')
    return out


def _names(b: dict, r: dict, box) -> list[str]:
    """放得够大才写的名字：引脚、网络。"""
    out = []

    def name(t, x, y, size):
        if box[0] < x < box[2] and box[1] < y < box[3]:
            t = escape(t.strip("/"))
            out.append(f'<text x="{x}" y="{y + size / 3}" font-size="{size}">{t}</text>')

    for p in b["pads"]:
        name(f"{p['ref']}.{p['pad']}", *p["at"], 0.17)
    for t in r["tracks"]:
        if math.dist(t["a"], t["b"]) > 0.8:
            name(t["net"], (t["a"][0] + t["b"][0]) / 2, (t["a"][1] + t["b"][1]) / 2, 0.16)
    for v in r["vias"]:
        name(v["net"], *v["at"], 0.13)
    return out


def draw(b: dict, r: dict, box=None, rats=()) -> str:
    """b、r 是 board.json 和 routes.json 的内容，rats 是 ratsnest.lines() 的结果。"""
    w, h = b["size"]
    x0, y0, x1, y1 = box = tuple(box or (-1, -1, w + 1, h + 1))
    zoom = min(1400 / (x1 - x0), 1000 / (y1 - y0))
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {x1 - x0} {y1 - y0}" '
         f'width="{(x1 - x0) * zoom:.0f}" height="{(y1 - y0) * zoom:.0f}" '
         'font-family="Helvetica" text-anchor="middle">',
         f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="#fff"/>',
         f'<rect width="{w}" height="{h}" rx="{b["corner"]}" fill="#f4f1e6" '
         'stroke="#555" stroke-width="0.1"/>']
    for side in "BF":                                  # 正面盖在反面上
        o += [_pad(p) for p in b["pads"] if p["side"] == side]
        o += [_line(t["a"], t["b"], t["net"], TRACKS[side], t["width"]) for t in r["tracks"]
              if t["side"] == side]
    for v in r["vias"]:
        x, y = v["at"]
        o.append(f'<circle cx="{x}" cy="{y}" r="{v["size"] / 2}" fill="#d69e2e"/>'
                 f'<circle cx="{x}" cy="{y}" r="{v["drill"] / 2}" fill="#fff"/>')
    o += [_line(p, q, n, "#6b46c1", 0.08) for n, p, q in rats]
    o += _names(b, r, box) if zoom > 40 else _parts(b)
    return "\n".join([*o, "</svg>", ""])


def main() -> None:
    ap = board.parser(__doc__)
    ap.add_argument("board")
    ap.add_argument("-o", dest="out")
    ap.add_argument("--rats", action="store_true")
    ap.add_argument("--box", nargs=4, type=float, metavar=("x0", "y0", "x1", "y1"))
    a = ap.parse_args()
    b = board.load(a.board)

    def read(name):
        for f in (b.BUILD / name, b.OUT / name):
            if f.exists():
                return json.loads(f.read_text(encoding="utf-8"))
        return None

    d, r = read("board.json"), read("routes.json")
    rats = ()
    if a.rats or not r:
        r, rats = {"tracks": [], "vias": []}, ratsnest.lines(d, b.PLANES)
        print(f"飞线 {len(rats)} 根，一共 {sum(math.dist(p, q) for _, p, q in rats):.0f} mm，"
              f"交叉 {ratsnest.crossings(rats)} 次")
    out = Path(a.out) if a.out else b.BUILD / "view.svg"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(draw(d, r, a.box, rats), encoding="utf-8")
    print(board.show(out))


if __name__ == "__main__":
    main()
