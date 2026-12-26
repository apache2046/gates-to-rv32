"""原理图画得干不干净：线不能穿过文字，文字不能压着文字，也不能压着器件。

ERC 只管电气，不管看得清看不清。字到底占多大地方，由 KiCad 导出的 SVG 说了算（svg.words）。
"""
from __future__ import annotations

from pathlib import Path

from . import svg
from . import symbols as sym

GAP = 0.15                                                          # 碰到这么一点点不算，毫米
G = 2.54


def _meet(a, b, gap=GAP) -> bool:
    """两个方框 (x0, y0, x1, y1) 有没有叠在一起。"""
    return a[0] < b[2] - gap and a[2] > b[0] + gap and a[1] < b[3] - gap and a[3] > b[1] + gap


def _cuts(seg, box) -> bool:
    """线段有没有碰到方框：把线段一次次裁短，最后还剩下一截，就是碰到了（Liang – Barsky）。"""
    (x0, y0), (x1, y1) = seg
    t0, t1 = 0.0, 1.0
    for d, lo, hi in ((x1 - x0, box[0] - x0, box[2] - x0), (y1 - y0, box[1] - y0, box[3] - y0)):
        if abs(d) < 1e-9:                                           # 和这一对边平行
            if lo > 0 or hi < 0:
                return False
            continue
        a, b = sorted((lo / d, hi / d))
        t0, t1 = max(t0, a), min(t1, b)
    return t0 <= t1


def ugly(sheet, picture: Path) -> list[str]:
    """画得不好的地方，一条一句。"""
    boxes = [(t, b) for t, *b in svg.words(picture)]
    bad = []

    def say(t, b, what):
        bad.append(f"文字“{t}”{what}，在 ({b[0] / G:.1f}, {b[1] / G:.1f}) 格")

    wires, _ = sheet.tidy()
    for t, b in boxes:
        for (ax, ay), (bx, by) in wires:
            line = (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))
            if (line[0] < b[2] - GAP and line[2] > b[0] + GAP
                    and line[1] < b[3] - GAP and line[3] > b[1] + GAP):
                say(t, b, "被线穿过")
                break
    for i, (t, a) in enumerate(boxes):
        for u, b in boxes[i + 1:]:
            if _meet(a, b):
                say(t, a, f"和“{u}”叠在一起")

    ours = _ours(sheet, boxes)
    for p in sheet.parts:
        frame = p.box()
        lines = [tuple((p.x + u, p.y + v) for u, v in (sym.place(*q, p.rot, p.mirror) for q in s))
                 for s in sym.strokes(p.lib_id, p.unit)]
        solid = sym.boxed(p.lib_id, p.unit)
        for t, b in ours:                                           # 位号、值、网络名不能压着器件
            small = (b[0] + GAP, b[1] + GAP, b[2] - GAP, b[3] - GAP)
            inside = b[0] > frame[0] and b[2] < frame[2] and b[1] > frame[1] and b[3] < frame[3]
            if any(_cuts(s, small) for s in lines) or solid and inside:
                say(t, b, f"压着 {p.ref}")
        if solid and not p.is_power:                                # 引脚的名字不能骑在方框的边上
            for t, b in boxes:
                if _meet(b, frame, 0) and _on_edge(b, frame):
                    say(t, b, f"压着 {p.ref} 的边框")
    return sorted(set(bad))


def _on_edge(b, frame) -> bool:
    return (any(b[0] + GAP < v < b[2] - GAP for v in (frame[0], frame[2]))
            or any(b[1] + GAP < v < b[3] - GAP for v in (frame[1], frame[3])))


def _ours(sheet, boxes) -> list:
    """我们自己写上去的字（位号、值、网络名）；引脚的名字和编号是库里带来的，不算。"""
    spots = [(t[0], t[1], t[2]) for t in sheet.labels]
    for p in sheet.parts:
        at = p.texts()
        spots += [(p.ref, *at["Reference"][:2]), (p.value, *at["Value"][:2])]
    near = 1.3                                                      # 字的锚点离它的方框不会更远
    return [(t, b) for t, b in boxes
            if any(t == s and b[0] - near < x < b[2] + near and b[1] - near < y < b[3] + near
                   for s, x, y in spots)]
