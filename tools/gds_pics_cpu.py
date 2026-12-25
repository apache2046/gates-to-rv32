"""处理器版图的几张图（由 tools/gds_pics.py rv32 调用）。一万多个单元、几十万段连线，底图用光栅画，标注用矢量画。

每张图只说一件事：
    steps     同一块芯片在四个步骤之后的样子
    place     每个单元在哪：寄存器堆、流水线寄存器、CSR 各占多大一片
    clock     时钟树：从一个引脚到每一个触发器，和时钟到达的先后
    route     五层金属叠在一起，再放大一小块
    layers    五层金属一层一层分开看
    density   布线有多挤：每个小方格里的走线占了几成
    path      最慢的一条路径画在版图上
    irdrop    电源网格的压降
"""
from __future__ import annotations

import csv
import heapq
import re

from gds_draw import BG, LAYER_COLOR, Plane, Sheet, View, compose, png_bytes, ramp
from gds_pics import DIM, INK, LINE, ROLE, Design, find, out, parse_path, role, seg_rect, short, um
from gds_read import Def
from gds_report import arrivals, sta

BLUE, NAVY, ORANGE, AQUA, GREY = "#338ced", "#1757ac", "#e76624", "#00a888", "#4b5a6d"
METALS = ("met1", "met2", "met3", "met4", "met5")
SEQ = ["#0e3d7e", "#1757ac", "#2370cd", "#338ced", "#6aabf1", "#9dc8f7", "#cce3fd"]        # 一种颜色由暗到亮：数值由小到大


def die_view(d: Def, w: float, ox: float = 0, oy: float = 0) -> View:
    return View((0, 0, d.um(d.die[2]), d.um(d.die[3])), w, ox=ox, oy=oy)


def raster(s: Sheet, v: View, layers: list[tuple[str, float, list]], scale: float = 1.0, levels: int | None = None, gain: float = 1.0) -> None:
    """把几组矩形（微米）画成一张底图放进 v 的位置。layers：从下往上 (颜色, 不透明度, 矩形)。scale：底图分辨率是画面的几倍。
    gain：整张图提亮几倍——线比一个像素细得多时，按面积算出来的颜色太暗。"""
    bright = bytes(min(255, round(k * gain)) for k in range(256))
    w, h = round(v.w * scale), round(v.h * scale)
    pv = View(v.box, w, h)
    planes = []
    for color, alpha, rects in layers:
        pl = Plane(w, h)
        for r in rects:
            pl.rect(*pv.rect(r))
        if gain != 1:
            pl.buf = bytearray(pl.buf.translate(bright))
        planes.append((pl, color, alpha))
    idx, pal = compose(planes, levels=levels)
    s.image(png_bytes(w, h, idx, pal), v.ox, v.oy, v.w, v.h)


def heat(s: Sheet, v: View, grid: list[list[float | None]], box: tuple[float, float, float, float]) -> None:
    """热图：grid[行][列] 是 0 到 1 的数，第 0 行在最下面；None 留空。一格一个像素，放大时保持方块。"""
    pal = [bytes.fromhex(BG[1:])] + [bytes.fromhex(ramp(SEQ, k / 63)[1:]) for k in range(64)]
    ny, nx = len(grid), len(grid[0])
    idx = bytes(0 if q is None else 1 + round(63 * max(0.0, min(1.0, q))) for row in reversed(grid) for q in row)
    x0, y0, x1, y1 = v.rect(box)
    s.add('<g style="image-rendering:pixelated">')
    s.image(png_bytes(nx, ny, idx, [tuple(c) for c in pal]), x0, y0, x1 - x0, y1 - y0)
    s.add("</g>")


def frame(s: Sheet, v: View, color: str = DIM) -> None:
    s.rect(v.ox, v.oy, v.ox + v.w, v.oy + v.h, stroke=color, sw=1.2)


def wires(ds: Design, d: Def, layer: str, special: bool = True) -> list:
    """一层金属上的全部线段（微米矩形）；special：连电源条一起。"""
    res = [seg_rect(d, ds.lef, g) for n in d.nets.values() for g in n.segs if g.layer == layer and not g.via]
    if special:
        res += [seg_rect(d, ds.lef, g) for n in d.snets.values() for g in n.segs if g.layer == layer and not g.via]
    return res


# ───────────────────────────────── 单元属于哪一块 ─────────────────────────────────
BLOCK = [   # 触发器按它存的信号名归类：正则、名字
    (r"u_regs\.regs", "regs"), (r"^imem_addr|\.pc\[|if_id|id_ex|ex_mem|mem_wb|id_imm|ex_pc|stopped|ret_unused", "pipe"), (r"u_csr|mepc|mtvec|mcause|mtval|mscratch", "csr")]


def blocks(ds: Design, d: Def) -> dict[str, str]:
    """每个单元 → regs / read / pipe / csr / logic / extra。read：输入直接来自寄存器堆的多路选择器，即读出的第一级。"""
    through = {}                                     # 输出缓冲器：它输入的那条线 → 端口名
    src: dict[str, str] = {}                         # 引脚所在的线
    for n in d.nets.values():
        for inst, pin in n.pins:
            src[f"{inst}/{pin}"] = n.name
    for n in d.nets.values():
        if n.name in d.ports:
            for inst, pin in n.pins:
                if pin == "X" and inst in d.insts:
                    through[src.get(f"{inst}/A", "")] = n.name
    res = {}
    from_regs: dict[str, int] = {}
    for n in d.nets.values():
        if "u_regs.regs" in n.name:
            for inst, pin in n.pins:
                if pin not in ("Q", "D", "PIN"):
                    from_regs[inst] = from_regs.get(inst, 0) + 1
    for i in d.insts.values():
        r = role(i)
        if r == "ff":
            net = src.get(f"{i.name}/Q", "")
            net = through.get(net, net)
            res[i.name] = next((b for pat, b in BLOCK if re.search(pat, net)), "other_ff")
        elif r in ("fill", "tap", "end"):
            res[i.name] = r
        elif short(i.cell).startswith("mux") and from_regs.get(i.name, 0) >= 2:
            res[i.name] = "read"
        else:
            res[i.name] = "logic" if r == "logic" else "extra"
    return res


# ───────────────────────────────── 图 ─────────────────────────────────
def steps(ds: Design) -> None:
    """同一块芯片，四个步骤之后。"""
    pw, gap = 455, 16
    W = 2 * pw + 3 * gap
    d1 = ds.step_def("OpenROAD.GeneratePDN")
    d2 = ds.step_def("OpenROAD.DetailedPlacement")
    df = ds.final
    v0 = die_view(df, pw)
    ph = v0.h
    H = 2 * (ph + 74) + gap
    s = Sheet(W, H, title="同一块芯片，四个步骤之后")

    def at(k: int) -> View:
        return die_view(df, pw, gap + (k % 2) * (pw + gap), 58 + (k // 2) * (ph + 74))

    def head(k: int, title: str, note: str) -> None:
        v = at(k)
        s.text(v.ox, v.oy - 30, title, 18, bold=True)
        s.text(v.ox, v.oy - 10, note, 13, DIM)
        frame(s, v)
    v = at(0)
    rails = [seg_rect(d1, ds.lef, g) for n in d1.snets.values() for g in n.segs if g.layer == "met1" and not g.via]
    straps = {ly: [seg_rect(d1, ds.lef, g) for n in d1.snets.values() for g in n.segs if g.layer == ly and not g.via] for ly in ("met4", "met5")}
    raster(s, v, [(GREY, 0.9, rails), (LAYER_COLOR["met4"], 0.85, straps["met4"]), (LAYER_COLOR["met5"], 0.85, straps["met5"])])
    head(0, "① floorplan", f"{um(df.um(df.die[2]))} × {um(df.um(df.die[3]))} µm，{len(d1.rows)} 行；电源条：第 4 层竖、第 5 层横")
    v = at(1)
    cells = {"ff": [], "rest": []}
    for i in d2.insts.values():
        r = role(i)
        if r not in ("tap", "end", "fill"):
            cells["ff" if r == "ff" else "rest"].append(ds.box(i, d2))
    raster(s, v, [(GREY, 1, cells["rest"]), (BLUE, 1, cells["ff"])])
    head(1, "② placement", f"{len(cells['ff']) + len(cells['rest']):,} 个单元；蓝色是 {len(cells['ff']):,} 个触发器")
    v = at(2)
    tree = clock_tree(ds, df)
    base = [ds.box(i, df) for i in df.insts.values() if role(i) not in ("tap", "end", "fill")]
    w, h = round(v.w), round(v.h)
    pv = View(v.box, w, h)
    pls = [Plane(w, h) for _ in range(3)]
    for r in base:
        pls[0].rect(*pv.rect(r))
    for a, b, lv in tree["lines"]:
        pls[1 if lv == "leaf" else 2].line(pv.x(a[0]), pv.y(a[1]), pv.x(b[0]), pv.y(b[1]), 1.0 if lv == "leaf" else 1.8)
    idx, pal = compose([(pls[0], "#26303d", 1), (pls[1], BLUE, 0.75), (pls[2], ORANGE, 1)])
    s.image(png_bytes(w, h, idx, pal), v.ox, v.oy, v.w, v.h)
    head(2, "③ CTS", f"{tree['bufs']} 个缓冲器（橙）把时钟送到 {tree['sinks']:,} 个触发器（蓝）")
    v = at(3)
    raster(s, v, [(LAYER_COLOR[ly], a, wires(ds, df, ly)) for ly, a in zip(METALS, (0.9, 0.9, 0.9, 0.6, 0.35))], gain=1.4)
    total = sum(abs(g.x1 - g.x0) + abs(g.y1 - g.y0) for n in df.nets.values() for g in n.segs if not g.via and g.w != -1)
    head(3, "④ routing", f"{len(df.nets):,} 条线，一共 {df.um(total) / 1000:,.0f} 毫米；五层金属叠在一起")
    out(s, "rv32_steps")


def place(ds: Design) -> None:
    """每个单元按它属于处理器的哪一块上色。"""
    d = ds.final
    b = blocks(ds, d)
    box: dict[str, list] = {}
    area: dict[str, float] = {}
    for i in d.insts.values():
        k = b[i.name]
        r = ds.box(i, d)
        box.setdefault(k, []).append(r)
        area[k] = area.get(k, 0) + (r[2] - r[0]) * (r[3] - r[1])
    v = die_view(d, 610, 16, 16)
    s = Sheet(960, v.h + 32, title="处理器的版图：每一块在哪里")
    raster(s, v, [("#39444f", 1, box["logic"] + box.get("other_ff", [])), ("#74828f", 1, box["extra"]), (NAVY, 1, box["read"]), (BLUE, 1, box["regs"]), (ORANGE, 1, box["pipe"]), (AQUA, 1, box["csr"])], 1.5)
    frame(s, v)
    x, y = 648, 46
    s.text(x, y, "谁占了多大地方", 20, bold=True)
    used = sum(a for k, a in area.items() if k not in ("fill", "tap", "end"))
    y += 40
    for color, k, name, note in ((BLUE, "regs", "寄存器堆的触发器", "32 个 × 32 位"), (NAVY, "read", "寄存器堆的读出选择器", "两个读口的第一级"),
                                 (ORANGE, "pipe", "pc 和流水线寄存器", ""), (AQUA, "csr", "CSR", "mepc、mcause 等"), ("#39444f", "logic", "其余的组合逻辑", ""), ("#74828f", "extra", "流程加的缓冲器等", "")):
        s.rect(x, y, x + 15, y + 15, fill=color)
        s.text(x + 24, y + 13, name, 15)
        s.text(x + 296, y + 13, f"{len(box[k]):,} 个", 14, DIM, "end")
        s.text(x + 24, y + 33, f"占单元面积的 {area[k] / used * 100:.0f}%" + (f"；{note}" if note else ""), 13, DIM)
        y += 54
    s.text(x, y + 14, f"单元一共 {used:,.0f} µm²", 14, INK)
    s.scalebar(v, 50)
    out(s, "rv32_place")


def clock_tree(ds: Design, d: Def) -> dict:
    """时钟网络：从引脚出发，一级一级找缓冲器和触发器。lines：[(驱动点, 负载点, "trunk" 或 "leaf")]"""
    out_of = {}                                      # 缓冲器 → 它输出的那条线
    for n in d.nets.values():
        for inst, pin in n.pins:
            if pin in ("X", "Y") and inst in d.insts and role(d.insts[inst]) == "clk":
                out_of[inst] = n
    p = d.ports["clk"]["rects"][0]
    lines, todo, bufs, sinks, level = [], [("clk", ((d.um(p[1]) + d.um(p[3])) / 2, (d.um(p[2]) + d.um(p[4])) / 2), 0)], 0, 0, {}
    seen = set()
    while todo:
        net, at, lv = todo.pop()
        if net in seen:
            continue
        seen.add(net)
        for inst, pin in d.nets[net].pins:
            if inst not in d.insts or pin in ("X", "Y"):
                continue
            i = d.insts[inst]
            q = ds.pin_at(i, pin, d)
            if inst in out_of:
                lines.append((at, q, "trunk"))
                bufs += 1
                todo.append((out_of[inst].name, ds.pin_at(i, "X" if "X" in ds.lef.macros[i.cell].pins else "Y", d), lv + 1))
            elif role(i) == "ff":
                lines.append((at, q, "leaf"))
                sinks += 1
                level[inst] = lv
    return {"lines": lines, "bufs": bufs, "sinks": sinks, "level": level}


def clock(ds: Design) -> None:
    """时钟树，和时钟到达每个触发器的先后。"""
    d = ds.final
    corner = "max_ss_100C_1v60"
    t = arrivals(ds.run, corner)
    tree = clock_tree(ds, d)
    lo, hi = min(t.values()), max(t.values())
    v = die_view(d, 610, 16, 16)
    s = Sheet(960, v.h + 32, title="时钟树")
    groups: list[list] = [[] for _ in range(4)]
    cut = [lo + (hi - lo) * k / 4 for k in range(5)]
    for i in d.insts.values():
        if i.name in t:
            groups[min(3, int((t[i.name] - lo) / (hi - lo) * 4))].append(ds.box(i, d))
    tone = ["#0f4a96", "#257de0", "#6aabf1", "#cce3fd"]
    raster(s, v, [(c, 1, g) for c, g in zip(tone, groups)], 1.5, levels=3)
    for a, b, lv in tree["lines"]:
        if lv == "trunk":
            s.path(f"M{v.x(a[0]):.1f} {v.y(a[1]):.1f}L{v.x(b[0]):.1f} {v.y(b[1]):.1f}", ORANGE, 1.3, 0.85)
    for i in d.insts.values():
        if role(i) == "clk":
            b = ds.box(i, d)
            s.circle(v.x((b[0] + b[2]) / 2), v.y((b[1] + b[3]) / 2), 2.4, ORANGE)
    frame(s, v)
    p = d.ports["clk"]["rects"][0]
    px, py = v.x(d.um(p[1])), v.y(d.um(p[2]))
    s.circle(px, py, 6, "#ffffff")
    s.path(f"M{px:.1f} {py:.1f}L{px + 14:.1f} {v.oy + 14:.1f}", "#ffffff", 1.2)
    s.text(px + 18, v.oy + 18, "clk 从这里进来", 14, bold=True, halo=True)
    x, y = 648, 46
    s.text(x, y, "时钟树", 20, bold=True)
    for line in (f"{tree['bufs']} 个缓冲器，{tree['sinks']:,} 个触发器", "从引脚到触发器要过 " + " 到 ".join(str(k) for k in sorted({min(tree['level'].values()), max(tree['level'].values())})) + " 级缓冲器"):
        y += 28
        s.text(x, y, line, 14, DIM)
    y += 34
    s.circle(x + 7, y - 5, 4, ORANGE)
    s.text(x + 24, y, "缓冲器，和它们之间的连线", 14)
    y += 40
    s.text(x, y, "触发器的颜色：时钟到得早晚", 14)
    for k, c in enumerate(tone):
        y += 26
        s.rect(x, y - 13, x + 15, y + 2, fill=c)
        s.text(x + 24, y, f"{cut[k]:.2f} – {cut[k + 1]:.2f} ns", 14, mono=True)
        s.text(x + 296, y, f"{len(groups[k]):,} 个", 14, DIM, "end")
    y += 40
    s.text(x, y, f"最早和最晚差 {hi - lo:.2f} ns", 16, bold=True)
    s.text(x, y + 24, "最慢的 corner（max_ss_100C_1v60）", 13, DIM)
    s.scalebar(v, 50)
    out(s, "rv32_clock")


def route(ds: Design) -> None:
    """五层金属叠在一起；右边放大一小块。"""
    d = ds.final
    v = die_view(d, 540, 16, 16)
    s = Sheet(960, v.h + 32, title="routing：五层金属")
    rects = {ly: wires(ds, d, ly) for ly in METALS}
    raster(s, v, [(LAYER_COLOR[ly], a, rects[ly]) for ly, a in zip(METALS, (0.95, 0.95, 0.95, 0.6, 0.35))], 1.25, gain=1.5)
    frame(s, v)
    cx, cy, half = d.um(d.die[2]) * 0.52, d.um(d.die[3]) * 0.55, 9.0
    zb = (cx - half, cy - half, cx + half, cy + half)
    z = View(zb, 366, ox=578, oy=16)
    s.rect(z.ox, z.oy, z.ox + z.w, z.oy + z.h, fill=BG)
    s.add(f'<clipPath id="z"><rect x="{z.ox}" y="{z.oy}" width="{z.w}" height="{z.h}"/></clipPath><g clip-path="url(#z)">')
    for i in d.insts.values():
        r = ds.box(i, d)
        if r[0] < zb[2] and r[2] > zb[0] and r[1] < zb[3] and r[3] > zb[1] and role(i) not in ("fill",):
            s.rect(*z.rect(r), fill="#1c2530", stroke="#33404f", sw=0.8, tip=short(i.cell))
    for ly, a in zip(METALS, (0.95, 0.95, 0.95, 0.5, 0.3)):
        for r in rects[ly]:
            if r[0] < zb[2] and r[2] > zb[0] and r[1] < zb[3] and r[3] > zb[1]:
                s.rect(*z.rect(r), fill=LAYER_COLOR[ly], op=a)
    s.add("</g>")
    s.rect(z.ox, z.oy, z.ox + z.w, z.oy + z.h, stroke="#ffffff", sw=1.5)
    q = v.rect(zb)
    s.rect(*q, stroke="#ffffff", sw=1.5)
    s.path(f"M{q[2]:.1f} {q[1]:.1f}L{z.ox} {z.oy}M{q[2]:.1f} {q[3]:.1f}L{z.ox} {z.oy + z.h}", "#ffffff", 1, 0.55)
    s.scalebar(z, 2)
    length = {ly: sum(d.um(abs(g.x1 - g.x0) + abs(g.y1 - g.y0)) for n in d.nets.values() for g in n.segs if g.layer == ly and not g.via and g.w != -1) for ly in METALS}
    x, y = 578, z.oy + z.h + 34
    s.text(x, y, "信号线在各层的长度", 16, bold=True)
    s.text(x + 320, y, "毫米", 13, DIM, "end")
    for ly, nm in (("met1", "第 1 层（横）"), ("met2", "第 2 层（竖）"), ("met3", "第 3 层（横）"), ("met4", "第 4 层（竖）"), ("met5", "第 5 层（横）")):
        y += 24
        s.rect(x, y - 13, x + 15, y + 2, fill=LAYER_COLOR[ly])
        s.text(x + 24, y, nm, 14)
        s.text(x + 320, y, f"{length[ly] / 1000:,.1f}", 14, INK, "end", mono=True)
    s.scalebar(v, 50)
    out(s, "rv32_route")


def layers(ds: Design) -> None:
    """五层金属分开看，再加一格标准单元。"""
    d = ds.final
    pw, gap = 298, 16
    v0 = die_view(d, pw)
    s = Sheet(3 * pw + 4 * gap, 2 * (v0.h + 62) + 14, title="五层金属，一层一层分开看")
    note = {"met1": "横着走；电源轨也在这一层", "met2": "竖着走，用得最多的一层", "met3": "横着走，连得远一些", "met4": "竖着的电源条，空处也走信号", "met5": "横着的电源条，和很少几段信号线"}
    cells = [ds.box(i, d) for i in d.insts.values() if role(i) not in ("fill", "tap", "end")]
    for k, ly in enumerate(("cells", *METALS)):
        v = die_view(d, pw, gap + (k % 3) * (pw + gap), 14 + (k // 3) * (v0.h + 62))
        rects = cells if ly == "cells" else wires(ds, d, ly)
        raster(s, v, [("#a9b5c4" if ly == "cells" else LAYER_COLOR[ly], 1, rects)], 1.6, levels=6, gain=1 if ly == "cells" else 1.9)
        frame(s, v, LINE)
        s.text(v.ox, v.oy + v.h + 22, "标准单元" if ly == "cells" else f"第 {ly[3]} 层金属 {ly}", 15, bold=True)
        s.text(v.ox, v.oy + v.h + 42, f"{len(cells):,} 个，占格子的 {sum((r[2] - r[0]) * (r[3] - r[1]) for r in cells) / ((d.um(d.core[2] - d.core[0])) * d.um(d.core[3] - d.core[1])) * 100:.0f}%" if ly == "cells" else note[ly], 13, DIM)
    out(s, "rv32_layers")


def density(ds: Design) -> None:
    """布线有多挤：第 1 到第 4 层，每个小方格里信号线占了多少条走线轨道。"""
    d = ds.final
    tile = 11.0
    nx, ny = int(d.um(d.die[2]) / tile + 0.999), int(d.um(d.die[3]) / tile + 0.999)
    use = {ly: [[0.0] * nx for _ in range(ny)] for ly in METALS[:4]}
    for n in d.nets.values():
        for g in n.segs:
            if g.via or g.w == -1 or g.layer not in use:
                continue
            x0, x1 = sorted((d.um(g.x0), d.um(g.x1)))
            y0, y1 = sorted((d.um(g.y0), d.um(g.y1)))
            grid = use[g.layer]
            if x1 > x0:
                r = min(ny - 1, int(y0 / tile))
                for k in range(int(x0 / tile), min(nx - 1, int(x1 / tile)) + 1):
                    grid[r][k] += min(x1, (k + 1) * tile) - max(x0, k * tile)
            elif y1 > y0:
                k = min(nx - 1, int(x0 / tile))
                for r in range(int(y0 / tile), min(ny - 1, int(y1 / tile)) + 1):
                    grid[r][k] += min(y1, (r + 1) * tile) - max(y0, r * tile)
    pw, gap = 298, 16
    v0 = die_view(d, pw)
    s = Sheet(3 * pw + 4 * gap, v0.h + 96, title="布线有多挤")
    names = {"met1": "第 1 层", "met2": "第 2 层", "met3": "第 3 层"}
    for k, ly in enumerate(METALS[:3]):
        pitch = ds.lef.layers[ly]["pitch"]
        cap = tile * tile / pitch                    # 一格里能放下多长的线：轨道数 × 格子边长
        v = die_view(d, pw, gap + k * (pw + gap), 14)
        vals = [f / cap for row in use[ly] for f in row]
        s.add(f'<clipPath id="d{k}"><rect x="{v.ox}" y="{v.oy}" width="{v.w}" height="{v.h:.1f}"/></clipPath><g clip-path="url(#d{k})">')
        heat(s, v, [[f / cap / 0.8 for f in row] for row in use[ly]], (0, 0, nx * tile, ny * tile))
        s.add("</g>")
        frame(s, v, LINE)
        core = [f for f in vals if f > 0.02]
        s.text(v.ox, v.oy + v.h + 24, f"{names[ly]}金属 {ly}", 15, bold=True)
        s.text(v.ox, v.oy + v.h + 44, f"平均占 {sum(core) / len(core) * 100:.0f}%，最挤的一格 {max(vals) * 100:.0f}%", 13, DIM)
    x, y = gap, v0.h + 72
    s.text(x, y + 12, "每格 11 × 11 µm；颜色：信号线占了这一格里几成的走线位置", 13, DIM)
    bx = s.w - gap - 330
    for k in range(60):
        s.rect(bx + 40 + k * 4, y, bx + 44.5 + k * 4, y + 14, fill=ramp(SEQ, k / 59))
    s.text(bx + 34, y + 12, "0", 13, DIM, "end")
    s.text(bx + 286, y + 12, "80%", 13, DIM)
    out(s, "rv32_density")


def net_route(d: Def, net, a: tuple[float, float], b: tuple[float, float]) -> list[tuple[str, float, float, float, float]]:
    """一条线从 a 点（驱动）到 b 点（负载）经过的那几段（微米）。线是一棵树，只取这两点之间的一支。"""
    nodes: dict[tuple, dict] = {}

    def link(p: tuple, q: tuple, w: float) -> None:
        nodes.setdefault(p, {})[q] = min(w, nodes.get(p, {}).get(q, 9e9))
        nodes.setdefault(q, {})[p] = min(w, nodes.get(q, {}).get(p, 9e9))
    segs = [g for g in net.segs if not g.via and g.w != -1]
    ends: dict[str, set] = {}
    vias = []
    for g in net.segs:
        if g.via:
            lo = {"L1M1": "li1", "M1M2": "met1", "M2M3": "met2", "M3M4": "met3", "M4M5": "met4"}.get(g.via.split("_")[0], g.layer)
            up = {"li1": "met1", "met1": "met2", "met2": "met3", "met3": "met4", "met4": "met5"}[lo]
            vias.append((lo, up, g.x0, g.y0))
            ends.setdefault(lo, set()).add((g.x0, g.y0))
            ends.setdefault(up, set()).add((g.x0, g.y0))
        elif g.w != -1:
            ends.setdefault(g.layer, set()).update({(g.x0, g.y0), (g.x1, g.y1)})
    for g in segs:                                   # 线段中间可能接着别的线：按落在上面的端点切开
        on = sorted(p for p in ends[g.layer] if min(g.x0, g.x1) <= p[0] <= max(g.x0, g.x1) and min(g.y0, g.y1) <= p[1] <= max(g.y0, g.y1))
        for p, q in zip(on, on[1:]):
            link((g.layer, *p), (g.layer, *q), abs(p[0] - q[0]) + abs(p[1] - q[1]) + 1)
    for lo, up, x, y in vias:
        link((lo, x, y), (up, x, y), 200)
    if not nodes:
        return []

    def near(p: tuple[float, float]) -> tuple:
        return min(nodes, key=lambda n: abs(d.um(n[1]) - p[0]) + abs(d.um(n[2]) - p[1]) + (0 if n[0] in ("li1", "met1") else 0.5))
    s, t = near(a), near(b)
    dist, prev, heap = {s: 0.0}, {}, [(0.0, s)]
    while heap:
        c, n = heapq.heappop(heap)
        if n == t:
            break
        if c > dist[n]:
            continue
        for m, w in nodes[n].items():
            if c + w < dist.get(m, 9e18):
                dist[m], prev[m] = c + w, n
                heapq.heappush(heap, (c + w, m))
    res, n = [], t
    while n in prev:
        m = prev[n]
        if m[0] == n[0]:
            res.append((n[0], d.um(m[1]), d.um(m[2]), d.um(n[1]), d.um(n[2])))
        n = m
    return res[::-1]


def path(ds: Design) -> None:
    """触发器到触发器最慢的一条路径，画在版图上。引脚上的路径要看外面接什么，不在里面。"""
    d = ds.final
    corner = "max_ss_100C_1v60"
    p = parse_path(sta(ds.run, corner, "report_checks -path_delay max -from [all_registers -clock_pins] -to [all_registers -data_pins] "
                                       "-format full_clock_expanded -fields {slew cap input net fanout} -digits 6"))
    st = [x for x in p["stages"] if x["part"] == "data" and x["cell"] != "in"]
    k0 = next(k for k, x in enumerate(st) if x["pin"].endswith("/Q"))
    data = st[k0:]                                   # 从起点触发器的 Q 开始
    pins = {f"{i}/{q}": n.name for n in d.nets.values() for i, q in n.pins}
    port = {pins.get(f"{i}/A"): n for n in d.ports for i, q in (d.nets[n].pins if n in d.nets else []) if q == "X"}      # 输出缓冲器前面的线 → 引脚名
    show = lambda pin: port.get(pins.get(pin), pins.get(pin, pin.rsplit("/", 1)[0]))      # noqa: E731
    hops = []                                        # (线名, 驱动引脚, 负载引脚)
    for x, y in zip(data, data[1:]):
        if x["pin"].rsplit("/", 1)[0] != y["pin"].rsplit("/", 1)[0]:
            hops.append((pins[x["pin"]], x["pin"], y["pin"]))
    segs = []
    for net, a, b in hops:
        ia, pa = a.rsplit("/", 1)
        ib, pb = b.rsplit("/", 1)
        qa, qb = ds.pin_at(d.insts[ia], pa, d), ds.pin_at(d.insts[ib], pb, d)
        r = net_route(d, d.nets[net], qa, qb)
        segs.append(r or [("met1", *qa, *qb)])
    v = die_view(d, 610, 16, 16)
    s = Sheet(960, v.h + 32, title="最慢的一条路径")
    raster(s, v, [("#1d2733", 1, [ds.box(i, d) for i in d.insts.values() if role(i) not in ("fill", "tap", "end")])], 1.0)
    frame(s, v)
    length = sum(abs(q[1] - q[3]) + abs(q[2] - q[4]) for r in segs for q in r)
    insts = [data[0]["pin"].rsplit("/", 1)[0]] + [b.rsplit("/", 1)[0] for _, _, b in hops]
    t0, t1 = data[0]["at"], data[-1]["at"]
    for r in segs:
        for _, x0, y0, x1, y1 in r:
            s.path(f"M{v.x(x0):.1f} {v.y(y0):.1f}L{v.x(x1):.1f} {v.y(y1):.1f}", "#ffffff", 5, 0.16)
    for k, r in enumerate(segs):
        for _, x0, y0, x1, y1 in r:
            s.path(f"M{v.x(x0):.1f} {v.y(y0):.1f}L{v.x(x1):.1f} {v.y(y1):.1f}", "#6aabf1", 2.2)
    for name in insts:
        i = d.insts[name]
        s.rect(*v.rect(ds.box(i, d)), fill=BLUE if role(i) == "ff" else "#dfe6f0" if role(i) == "logic" else ROLE["buf"][0], tip=f"{name}：{short(i.cell)}")
    for name, text in ((insts[0], "起点"), (insts[-1], "终点")):
        b = v.rect(ds.box(d.insts[name], d))
        s.circle((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, 13, "none", BLUE, 2.5)
        fits = b[2] + 14 + 36 < v.x(d.um(d.die[2]))                # 右边放不下就写在圈的上面，不压旁边的说明，也不挡线
        s.text(b[2] + 14 if fits else b[2] + 6, (b[1] + b[3]) / 2 + (5 if fits else -20), text, 16, anchor="start" if fits else "end", bold=True, halo=True)
    x, y = 648, 46
    n_buf = sum(1 for n in insts[1:-1] if role(d.insts[n]) != "logic")
    s.text(x, y, "最慢的一条路径", 20, bold=True)
    for line in (f"从 {show(data[0]['pin'])}", f"到 {show(insts[-1] + '/Q')}", f"经过 {len(insts) - 2} 个单元，线走了 {length:,.0f} µm", f"其中 {n_buf} 个单元是流程加的缓冲器"):
        y += 26
        s.text(x, y, line, 14, DIM)
    y += 40
    delay_wire = sum(z["delay"] for z in data[1:] if z["pin"].rsplit("/", 1)[1] not in ("X", "Y", "Q", "HI", "LO"))
    clk = data[0]["at"] - data[0]["delay"]
    rows = [("时钟走到起点", clk), ("起点触发器", data[0]["delay"]), ("途中的逻辑单元", 0.0), ("途中加的缓冲器", 0.0), ("连线", delay_wire)]
    for z in data[1:]:
        i, q = z["pin"].rsplit("/", 1)
        if q in ("X", "Y"):
            j = 2 if role(d.insts[i]) == "logic" else 3
            rows[j] = (rows[j][0], rows[j][1] + z["delay"])
    for nm, t in rows:
        s.text(x, y, nm, 14)
        s.text(x + 296, y, f"{t:.2f} ns", 14, INK, "end", mono=True)
        s.rect(x, y + 6, x + 296 * t / t1, y + 10, fill=BLUE)
        y += 36
    s.path(f"M{x} {y - 12}H{x + 296}", LINE, 1)
    s.text(x, y + 8, "数据到达终点", 14, bold=True)
    s.text(x + 296, y + 8, f"{t1:.2f} ns", 14, INK, "end", mono=True, bold=True)
    s.text(x, y + 36, f"slack {p['slack']:+.2f} ns（{corner}）", 14, DIM)
    y += 72
    for c, nm in ((BLUE, "触发器"), ("#dfe6f0", "逻辑单元"), (ROLE["buf"][0], "流程加的缓冲器")):
        s.rect(x, y - 12, x + 14, y + 2, fill=c)
        s.text(x + 22, y, nm, 14)
        y += 24
    s.text(x, y + 10, "连线自己的时间很短；它的电容拖慢了", 13, DIM)
    s.text(x, y + 29, "驱动它的单元，那一部分算在单元里", 13, DIM)
    s.scalebar(v, 50)
    out(s, "rv32_path")


def irdrop(ds: Design) -> None:
    """每个单元实际拿到的电压比 1.8 V 低多少。"""
    d = ds.final
    f = find(ds.run, "OpenROAD.IRDropReport") / "net-VPWR.csv"
    pts = [(float(r["X location"]), float(r["Y location"]), 1.8 - float(r["Voltage"])) for r in csv.DictReader(open(f))]
    top = max(p[2] for p in pts)
    x0, y0, x1, y1 = (d.um(z) for z in d.core)
    tw, th = 6.9, 5.44                               # 一格宽 15 个格点、高两行
    nx, ny = int((x1 - x0) / tw + 0.999), int((y1 - y0) / th + 0.999)
    cell: list[list[list]] = [[[] for _ in range(nx)] for _ in range(ny)]
    for x, y, u in pts:
        cell[max(0, min(ny - 1, int((y - y0) / th)))][max(0, min(nx - 1, int((x - x0) / tw)))].append(u)
    v = die_view(d, 610, 16, 16)
    s = Sheet(960, v.h + 32, title="电源网格的压降")
    heat(s, v, [[max(us) / top if us else None for us in row] for row in cell], (x0, y0, x0 + nx * tw, y0 + ny * th))
    for g in d.snets["VPWR"].segs:
        if not g.via and g.layer in ("met4", "met5"):
            s.rect(*v.rect(seg_rect(d, ds.lef, g)), stroke="#ffffff", sw=0.8, op=0.5)
    frame(s, v)
    x, y = 648, 46
    s.text(x, y, "电源网格的压降", 20, bold=True)
    for line in (f"最多降 {top * 1000:.2f} mV，是 1.8 V 的 {top / 1.8 * 100:.3f}%", "白框：VPWR 的电源条（第 4、5 层金属）", "离电源条越远，压降越大"):
        y += 28
        s.text(x, y, line, 14, DIM)
    y += 30
    for k in range(60):
        s.rect(x + k * 5, y, x + k * 5 + 5.5, y + 16, fill=ramp(SEQ, k / 59))
    s.text(x, y + 36, "0", 13, DIM)
    s.text(x + 296, y + 36, f"{top * 1000:.2f} mV", 13, DIM, "end")
    s.scalebar(v, 50)
    out(s, "rv32_irdrop")


BIG = {"steps": steps, "place": place, "clock": clock, "route": route, "layers": layers, "density": density, "path": path, "irdrop": irdrop}
