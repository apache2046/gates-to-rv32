"""网表 + 摆放表 -> 一块摆好器件、还没有布线的板。只能在 KiCad 自带的 Python 里运行。

另外写一份 board.json：板子的外形，每块焊盘的形状、位置和网络，每个孔。布线器只看这一份，
所以布线那一步不需要 KiCad。
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pcbnew
from pcbnew import VECTOR2I, FromMM, ToMM

from . import drc, netlist, ratsnest
from .check import ORIGIN
from .symbols import footprint_file

SIDE = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}


def at(x, y):
    """从板子左上角算起的毫米 -> KiCad 的坐标（纳米）。"""
    return VECTOR2I(FromMM(ORIGIN[0] + x), FromMM(ORIGIN[1] + y))


def mm(p) -> tuple[float, float]:
    return round(ToMM(p.x) - ORIGIN[0], 4), round(ToMM(p.y) - ORIGIN[1], 4)


def rings(poly) -> list:
    """KiCad 的多边形 -> [[(x, y), …], …]，只要外轮廓。"""
    out = []
    for i in range(poly.OutlineCount()):
        line = poly.Outline(i)
        out.append([mm(line.CPoint(k)) for k in range(line.PointCount())])
    return out


def place(b, folder: Path) -> None:
    comps, nets = netlist.read(folder / f"{b.NAME}.net")
    where = {pin: n for n, pins in nets.items() for pin in pins}
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(b.LAYERS)
    settings = board.GetDesignSettings()
    settings.SetAuxOrigin(at(0, b.SIZE[1]))            # 生产文件的坐标从左下角算起
    settings.SetGridOrigin(at(0, b.SIZE[1]))
    for n in sorted(nets):
        board.Add(pcbnew.NETINFO_ITEM(board, n))
    outline(board, *b.SIZE, b.CORNER)

    missing = sorted(ref for ref in comps if ref not in b.PLACE)
    extra = sorted(ref for ref in b.PLACE if ref not in comps)
    if missing or extra:
        sys.exit(f"摆放表里没有：{' '.join(missing) or '—'}；网表里没有：{' '.join(extra) or '—'}")
    for ref, c in comps.items():
        footprint(board, b, c, where)
    pcb = folder / f"{b.NAME}.kicad_pcb"
    pcbnew.SaveBoard(str(pcb), board, True)            # True：不要动旁边的 .kicad_pro
    d = describe(board, b, nets)
    (folder / "board.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    rats = ratsnest.lines(d, b.PLANES)
    print(f"{pcb.name}：{len(comps)} 个器件，{len(d['pads'])} 块焊盘，{len(nets)} 个网络，"
          f"{b.SIZE[0]:g} x {b.SIZE[1]:g} mm，{b.LAYERS} 层；"
          f"飞线 {sum(math.dist(p, q) for _, p, q in rats):.0f} mm，交叉 {ratsnest.crossings(rats)} 次")
    for t in drc.overlaps(d):
        print("  " + t)


def outline(board, w, h, r) -> None:
    """板子的外形：四条直线，四段圆弧。"""
    def add(shape, set_points):
        s = pcbnew.PCB_SHAPE(board, shape)
        set_points(s)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(FromMM(0.05))
        board.Add(s)

    for p, q in (((r, 0), (w - r, 0)), ((w, r), (w, h - r)),
                 ((w - r, h), (r, h)), ((0, h - r), (0, r))):
        add(pcbnew.SHAPE_T_SEGMENT, lambda s: (s.SetStart(at(*p)), s.SetEnd(at(*q))))
    for p, c, q in (((w - r, 0), (w - r, r), (w, r)), ((w, h - r), (w - r, h - r), (w - r, h)),
                    ((r, h), (r, h - r), (0, h - r)), ((0, r), (r, r), (r, 0))):
        add(pcbnew.SHAPE_T_ARC,
            lambda s: (s.SetCenter(at(*c)), s.SetStart(at(*p)), s.SetEnd(at(*q))))


def footprint(board, b, c, where) -> None:
    """放一个器件：从库里取封装，写上位号和值，每块焊盘接上网络。"""
    x, y, rot, *side = b.PLACE[c.ref]
    f = footprint_file(c.footprint)
    fp = pcbnew.FootprintLoad(str(f.parent), f.stem)
    if fp is None:
        sys.exit(f"{c.ref}：找不到封装 {c.footprint}")
    fp.SetFPID(pcbnew.LIB_ID(*c.footprint.split(":", 1)))
    fp.SetReference(c.ref)
    fp.SetValue(c.value)
    fp.SetPath(pcbnew.KIID_PATH(c.path))               # DRC 靠它和原理图上的符号对上号
    fp.SetSheetname("/")
    fp.SetSheetfile(f"{b.NAME}.kicad_sch")
    for name, text in c.fields.items():                # 图纸上的字段一并带过来，DRC 也要核对
        if name not in ("Footprint", "Reference", "Value"):
            fp.SetField(name, text)
            fp.GetField(name).SetVisible(False)
    if c.ref in b.MODELS:                              # KiCad 没有带这个封装的 3D 模型：换一个样子差不多的
        fp.Models().clear()
        m = pcbnew.FP_3DMODEL()
        m.m_Filename = "${KICAD10_3DMODEL_DIR}/" + b.MODELS[c.ref]
        fp.Models().push_back(m)
    board.Add(fp)
    fp.SetPosition(at(x, y))
    fp.SetOrientationDegrees(rot)
    if side == ["B"]:
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    for pad in fp.Pads():
        n = where.get(f"{c.ref}.{pad.GetNumber()}")
        if n:
            pad.SetNet(board.FindNet(n))


# ---- 写给布线器看的那一份 --------------------------------------------------------------------
def describe(board, b, nets) -> dict:
    pads, holes, keep, parts = [], [], [], []
    for fp in board.GetFootprints():
        court = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
        parts.append({"ref": fp.GetReference(), "at": mm(fp.GetPosition()),
                      "rot": fp.GetOrientationDegrees(),
                      "side": "B" if fp.IsFlipped() else "F", "court": rings(court)})
        for pad in fp.Pads():
            drill = pad.GetDrillSize()
            bare = pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH            # 没有镀铜的孔：定位柱
            if drill.x:
                holes.append({"at": mm(pad.GetPosition()), "plated": not bare,
                              "drill": round(ToMM(max(drill.x, drill.y)), 4)})
            if not bare:
                pads += [q for name, layer in SIDE.items() if pad.IsOnLayer(layer)
                         for q in _pad(fp, pad, name, layer)]
        for z in fp.Zones():                           # 封装自己带的禁止区，比如天线底下
            if z.GetIsRuleArea():
                keep.append({"tracks": z.GetDoNotAllowTracks(), "vias": z.GetDoNotAllowVias(),
                             "ring": rings(z.Outline())[0],
                             "sides": [n for n, la in SIDE.items() if z.IsOnLayer(la)]})
    return {"name": b.NAME, "size": b.SIZE, "corner": b.CORNER, "layers": b.LAYERS,
            "nets": sorted(n for n, p in nets.items() if len(p) > 1),
            "parts": parts, "pads": pads, "holes": holes, "keepouts": keep}


def _pad(fp, pad, side, layer) -> list[dict]:
    """圆、矩形、长圆、圆角矩形都写成圆角矩形；别的形状写成多边形。"""
    p = {"ref": fp.GetReference(), "pad": pad.GetNumber(), "net": pad.GetNetname(), "side": side,
         "through": bool(pad.GetDrillSize().x), "at": mm(pad.ShapePos(layer))}
    size, shape = pad.GetSize(layer), pad.GetShape(layer)
    radius = {pcbnew.PAD_SHAPE_RECTANGLE: 0, pcbnew.PAD_SHAPE_CIRCLE: min(size.x, size.y) // 2,
              pcbnew.PAD_SHAPE_OVAL: min(size.x, size.y) // 2,
              pcbnew.PAD_SHAPE_ROUNDRECT: pad.GetRoundRectCornerRadius(layer)}.get(shape)
    if radius is not None:
        return [{**p, "size": [ToMM(size.x), ToMM(size.y)], "radius": round(ToMM(radius), 4),
                 "angle": round(pad.GetOrientationDegrees(), 3)}]
    poly = pcbnew.SHAPE_POLY_SET()
    pad.TransformShapeToPolygon(poly, layer, 0, FromMM(0.01), pcbnew.ERROR_OUTSIDE)
    return [{**p, "ring": ring} for ring in rings(poly)]


def rounded(w, h, r, n=8) -> list[tuple[float, float]]:
    """圆角矩形的顶点，每个角 n 段。"""
    pts = []
    for cx, cy, a0 in ((w - r, r, -90), (w - r, h - r, 0), (r, h - r, 90), (r, r, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts
