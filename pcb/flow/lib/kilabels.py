"""丝印上的位号放在哪里。只能在 KiCad 自带的 Python 里运行。

在每个器件的四周试一圈，挑第一个不压焊盘、不压别的字、不压别的器件、不出板子的位置。
都不行就藏起来：装配时看坐标文件，板上少印一个位号不要紧，印在焊盘上才要紧。
"""
from __future__ import annotations

import pcbnew
from pcbnew import BOX2I, VECTOR2I, FromMM

SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)


def _box(cx, cy, hw, hh):
    return BOX2I(VECTOR2I(int(cx - hw), int(cy - hh)), VECTOR2I(int(2 * hw), int(2 * hh)))


def _silk(fp) -> list:
    """封装自己带的丝印占了哪些地方：轮廓线、一号脚的记号。"""
    out = []
    for g in fp.GraphicalItems():
        if g.GetLayer() not in SILK:
            continue
        q = g.GetBoundingBox()
        if g.Type() == pcbnew.PCB_SHAPE_T and g.GetShape() == pcbnew.SHAPE_T_RECTANGLE:
            x0, x1, y0, y1, e = q.GetLeft(), q.GetRight(), q.GetTop(), q.GetBottom(), FromMM(0.06)
            mx, my, hw, hh = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
            out += [_box(mx, y0, hw, e), _box(mx, y1, hw, e),
                    _box(x0, my, e, hh), _box(x1, my, e, hh)]
        else:
            out.append(q)
    return out


def _spots(b, hw, hh, gap):
    """器件的外框 b 四周的八个位置：上下左右的正中，再是四个角上。"""
    c, up, down = b.GetCenter(), b.GetTop() - gap - hh, b.GetBottom() + gap + hh
    left, right = b.GetLeft() + hw, b.GetRight() - hw
    return [(c.x, up), (c.x, down), (b.GetLeft() - gap - hw, c.y), (b.GetRight() + gap + hw, c.y),
            (left, up), (right, up), (left, down), (right, down)]


def references(board, size: float) -> list[str]:
    """给所有位号找位置，返回没有找到的那些。"""
    parts = list(board.GetFootprints())
    body = {}
    for fp in parts:
        layer = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
        body[fp.GetReference()] = fp.GetCourtyard(layer).BBox()
    taken = [p.GetBoundingBox() for fp in parts for p in fp.Pads()]
    taken += [t.GetBoundingBox() for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    taken += [t.GetBoundingBox() for t in board.GetDrawings() if t.Type() == pcbnew.PCB_TEXT_T]
    taken += [q for fp in parts for q in _silk(fp)]
    edge = board.GetBoardEdgesBoundingBox()
    inner = BOX2I(edge.GetPosition(), edge.GetSize())
    inner.Inflate(-FromMM(0.4))

    def free(r, ref):
        return (inner.Contains(r) and not any(r.Intersects(q) for q in taken)
                and not any(r.Intersects(q) for other, q in body.items() if other != ref))

    hidden = []
    for fp in sorted(parts, key=lambda f: (-f.GetBoundingBox(False).GetArea(), f.GetReference())):
        ref, t = fp.GetReference(), fp.Reference()
        fp.Value().SetVisible(False)
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
        t.SetTextThickness(FromMM(size * 0.15))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        spot = _find(fp, t, body[ref], lambda r: free(r, ref))
        if spot is None:
            t.SetVisible(False)
            hidden.append(ref)
        else:
            taken.append(spot)
    return sorted(hidden)


def _find(fp, t, box, free):
    """把 t 挪到第一个空位上，返回它占的方框；没有就返回 None。"""
    for angle in (0, 90):
        t.SetTextAngleDegrees(angle)
        t.SetPosition(fp.GetPosition())
        q = t.GetBoundingBox()
        hw, hh = q.GetWidth() / 2 * 0.9, q.GetHeight() / 2 * 0.75          # 外框比字的笔划大一圈
        for gap in (0.12, 0.35, 0.7, 1.1):
            for x, y in _spots(box, hw, hh, FromMM(gap)):
                r = _box(x, y, hw, hh)
                if free(r):
                    t.SetPosition(VECTOR2I(int(x), int(y)))
                    return r
    return None
