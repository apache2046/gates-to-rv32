"""摆好的板 + routes.json -> 做完的板：线、过孔、铺铜、丝印。只能在 KiCad 自带的 Python 里运行。"""
from __future__ import annotations

import json
from pathlib import Path

import pcbnew
from pcbnew import VECTOR2I, FromMM

from . import stack
from .kilabels import references
from .kiplace import SIDE, at, rounded


def finish(b, folder: Path) -> None:
    pcb = folder / f"{b.NAME}.kicad_pcb"
    board = pcbnew.LoadBoard(str(pcb))
    net = {n.GetNetname(): n for n in board.GetNetInfo().NetsByNetcode().values()}
    routes = json.loads((folder / "routes.json").read_text(encoding="utf-8"))
    for t in routes["tracks"]:
        s = pcbnew.PCB_TRACK(board)
        s.SetStart(at(*t["a"]))
        s.SetEnd(at(*t["b"]))
        s.SetWidth(FromMM(t["width"]))
        s.SetLayer(SIDE[t["side"]])
        s.SetNet(net[t["net"]])
        board.Add(s)
    for v in routes["vias"]:
        s = pcbnew.PCB_VIA(board)
        s.SetPosition(at(*v["at"]))
        s.SetDrill(FromMM(v["drill"]))
        s.SetWidth(FromMM(v["size"]))
        s.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        s.SetNet(net[v["net"]])
        board.Add(s)
    for z in b.ZONES:
        zone(board, b, net, **z)
    for t in b.TEXTS:
        text(board, *t)
    hidden = references(board, b.REF_SIZE)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())      # 铺铜最后做：它要绕开前面所有的东西
    pcbnew.SaveBoard(str(pcb), board, True)
    total = stack.patch(pcb, b.STACK)
    print(f"{pcb.name}：{len(routes['tracks'])} 段线，{len(routes['vias'])} 个过孔，"
          f"{len(b.ZONES)} 块铺铜，叠层 {b.STACK}，厚 {total} mm")
    if hidden:
        print("  丝印上放不下的位号：", " ".join(hidden))


def zone(board, b, nets, net, layer, shape=None, name="", priority=0, clearance=0.2,
         thermal=True) -> None:
    """铺一块铜。shape 是多边形，None 是整块板。

    thermal：焊盘和铺铜之间用几根细辐条相连，不是整片连上；不然烙铁的热全被铜带走，焊不上。
    """
    (w, h), e = b.SIZE, 0.4                            # 铜离板边远一点
    ring = [(min(max(x, e), w - e), min(max(y, e), h - e))
            for x, y in shape or rounded(w, h, b.CORNER)]
    z = pcbnew.ZONE(board)
    z.SetLayer(board.GetLayerID(layer))
    z.SetNet(nets[net])
    o = z.Outline()
    o.NewOutline()
    for x, y in ring:
        o.Append(at(x, y))
    z.SetZoneName(name or f"{net} {layer}")
    z.SetAssignedPriority(priority)                    # 两块重叠时，数大的先占
    z.SetLocalClearance(FromMM(clearance))
    z.SetMinThickness(FromMM(0.2))
    z.SetThermalReliefGap(FromMM(0.25))
    z.SetThermalReliefSpokeWidth(FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if thermal else pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)              # 没有接到任何地方的碎铜不要
    board.Add(z)


def text(board, words, x, y, size, layer="F.SilkS", angle=0) -> None:
    s = pcbnew.PCB_TEXT(board)
    s.SetText(words)
    s.SetPosition(at(x, y))
    s.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
    s.SetTextThickness(FromMM(size * 0.15))
    s.SetTextAngleDegrees(angle)
    s.SetLayer(board.GetLayerID(layer))
    s.SetMirrored(layer.startswith("B."))              # 反面的字要反着印，翻过来才是正的
    board.Add(s)
