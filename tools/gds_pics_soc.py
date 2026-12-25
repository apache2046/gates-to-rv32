"""另外两个设计的图（由 tools/gds_pics.py soc、tools/gds_pics.py tt 调用）。

soc，带一块 SRAM 宏的芯片：
    floorplan   宏放在哪，单元的行在哪里断开，电源条怎么绕过去
    layout      做完的版图：上面是别人画好的存储器，下面是我们自己的处理器
tt，Tiny Tapeout 的一格：
    tile        外形、引脚、电源条都是规定好的，自己的电路放在里面
"""
from __future__ import annotations

from gds_draw import LAYER_COLOR, Plane, Sheet, View, compose, png_bytes
from gds_pics import DIM, INK, LINE, PINS_DONE, ROLE, VGND, VPWR, Design, out, role, seg_rect, short, um
from gds_pics_cpu import AQUA, BLUE, NAVY, ORANGE, blocks, die_view, frame, raster
from gds_read import flatten, read_gds
from setup_gds import PDK, PDK_ROOT

RAM = "sky130_sram_1kbyte_1rw1r_32x256_8"


def macro_box(ds: Design, d) -> tuple[float, float, float, float]:
    i = next(i for i in d.insts.values() if i.cell == RAM)
    return ds.box(i, d)


def floorplan(ds: Design) -> None:
    """floorplan：宏、行、电源条、引脚。"""
    d = ds.step_def(*PINS_DONE)
    v = die_view(d, 560, 24, 24)
    s = Sheet(960, v.h + 48, title="带一块存储器宏的 floorplan")
    s.rect(v.ox, v.oy, v.ox + v.w, v.oy + v.h, fill="#141a22")
    for _, x, y, _, n, st in d.rows:
        s.rect(*v.rect((d.um(x), d.um(y) + 0.3, d.um(x + n * st), d.um(y) + 2.42)), fill="#28323f")
    m = macro_box(ds, d)
    for net, color in (("VGND", VGND), ("VPWR", VPWR)):
        for g in d.snets[net].segs:
            if not g.via and g.layer in ("met4", "met5"):
                s.rect(*v.rect(seg_rect(d, ds.lef, g)), fill=color, op=0.75)
    s.rect(*v.rect(m), fill="#3b4a63", stroke="#ffffff", sw=1.5, op=0.85)
    cx, cy = v.x((m[0] + m[2]) / 2), v.y((m[1] + m[3]) / 2)
    s.text(cx, cy - 6, "SRAM 宏", 22, anchor="middle", bold=True)
    s.text(cx, cy + 20, f"256 × 32 位，{um(m[2] - m[0])} × {um(m[3] - m[1])} µm", 14, INK, "middle")
    frame(s, v)
    x, y = 612, 60
    s.text(x, y, "先放宏，再划行", 20, bold=True)
    for t in (f"芯片 {um(d.um(d.die[2]))} × {um(d.um(d.die[3]))} µm", "灰色横线是摆单元的行，遇到宏就断开", "下面一大片放处理器", "上面一窄条放缓冲器：宏的顶边也有引脚"):
        y += 28
        s.text(x, y, t, 14, DIM)
    y += 40
    for c, t in ((VPWR, "电源条 VPWR"), (VGND, "电源条 VGND")):
        s.rect(x, y - 12, x + 14, y + 2, fill=c)
        s.text(x + 22, y, t, 14)
        y += 26
    s.text(x, y + 6, "竖条遇到宏就断开，靠横条接过去", 14, DIM)
    s.scalebar(v, 100)
    out(s, "soc_floorplan")


def layout(ds: Design) -> None:
    """做完的版图：宏里面是存储单元的阵列，下面是标准单元。"""
    d = ds.final
    v = die_view(d, 610, 16, 16)
    s = Sheet(960, v.h + 32, title="处理器和一块 SRAM 做在一起")
    b = blocks(ds, d)
    groups: dict[str, list] = {}
    for i in d.insts.values():
        if i.cell != RAM:
            groups.setdefault(b[i.name], []).append(ds.box(i, d))
    raster(s, v, [("#39444f", 1, groups.get("logic", []) + groups.get("extra", []) + groups.get("other_ff", [])), (NAVY, 1, groups.get("read", [])), (BLUE, 1, groups.get("regs", [])),
                  (ORANGE, 1, groups.get("pipe", [])), (AQUA, 1, groups.get("csr", []))], 1.5)
    m = macro_box(ds, d)
    g = read_gds(PDK_ROOT / PDK / "libs.ref" / "sky130_sram_macros" / "gds" / f"{RAM}.gds")
    r = v.rect(m)
    w, h = round((r[2] - r[0]) * 1.6), round((r[3] - r[1]) * 1.6)
    mv = View((0, 0, m[2] - m[0], m[3] - m[1]), w, h)
    want = {(65, 20): "diff", (66, 20): "poly", (68, 20): "met1", (69, 20): "met2"}
    pl = {n: Plane(w, h) for n in want.values()}
    for ly, dt, pts, _ in flatten(g, RAM, set(want)):
        pl[want[(ly, dt)]].poly([(mv.x(x * g.dbu), mv.y(y * g.dbu)) for x, y in pts])
    idx, pal = compose([(pl["diff"], LAYER_COLOR["diff"], 0.8), (pl["poly"], LAYER_COLOR["poly"], 0.7), (pl["met1"], LAYER_COLOR["met1"], 0.55), (pl["met2"], LAYER_COLOR["met2"], 0.45)], levels=3)
    s.image(png_bytes(w, h, idx, pal), r[0], r[1], r[2] - r[0], r[3] - r[1])
    s.rect(*r, stroke="#ffffff", sw=1.4)
    frame(s, v)
    x, y = 648, 46
    s.text(x, y, "一整台小计算机", 20, bold=True)
    cells = sum((q[2] - q[0]) * (q[3] - q[1]) for k, qs in groups.items() if k not in ("fill", "tap", "end") for q in qs)
    ram = (m[2] - m[0]) * (m[3] - m[1])
    for t in (f"{um(d.um(d.die[2]))} × {um(d.um(d.die[3]))} µm = {d.um(d.die[2]) * d.um(d.die[3]) / 1e6:.2f} mm²", f"存储器 1 KB：{ram / 1e6:.3f} mm²", f"处理器的单元：{cells / 1e6:.3f} mm²"):
        y += 28
        s.text(x, y, t, 14, DIM)
    y += 40
    for c, t in ((BLUE, "寄存器堆"), (ORANGE, "pc 和流水线寄存器"), (AQUA, "CSR"), ("#39444f", "其余的逻辑和缓冲器")):
        s.rect(x, y - 12, x + 14, y + 2, fill=c)
        s.text(x + 22, y, t, 14)
        y += 26
    regs = sum((q[2] - q[0]) * (q[3] - q[1]) for k in ("regs", "read") for q in groups.get(k, []))
    y += 12
    s.text(x, y, "存一位要多大", 16, bold=True)
    s.text(x, y + 26, f"SRAM 宏：{ram / 8192:.1f} µm²（连外围电路）", 14)
    s.text(x, y + 50, f"触发器搭的寄存器堆：{regs / 1024:.0f} µm²", 14)
    s.scalebar(v, 100)
    out(s, "soc_layout")


def tile(ds: Design) -> None:
    """Tiny Tapeout 的一格：引脚全在上边，位置由模板定；计数器只用了一小块地方。"""
    d = ds.final
    v = die_view(d, 900, 30, 84)
    s = Sheet(960, v.h + 206, title="Tiny Tapeout 的一格")
    s.rect(v.ox, v.oy, v.ox + v.w, v.oy + v.h, fill="#141a22")
    fills, area = 0, 0.0
    for i in d.insts.values():                       # 先画填充，再画别的，小单元不会被盖住
        if role(i) == "fill":
            s.rect(*v.rect(ds.box(i, d)), fill="#1d2530")
            fills += 1
    for net, color in (("VGND", VGND), ("VPWR", VPWR)):
        for g in d.snets[net].segs:
            if not g.via and g.layer == "met4":
                s.rect(*v.rect(seg_rect(d, ds.lef, g)), fill=color, op=0.5)
    for n in d.nets.values():
        for g in n.segs:
            if not g.via and g.layer != "li1":
                a, b, c, e = v.rect(seg_rect(d, ds.lef, g))
                s.rect(a, b, max(c, a + 0.8), max(e, b + 0.8), fill="#8b98a9", op=0.7)
    seen = []
    for i in d.insts.values():
        r = role(i)
        if r in ("fill", "tap", "end"):
            continue
        q = ds.box(i, d)
        area += (q[2] - q[0]) * (q[3] - q[1])
        s.rect(*v.rect(q), fill=ROLE[r][0], tip=f"{i.name}（{short(i.cell)}）")
        if r not in seen:
            seen.append(r)
    frame(s, v)
    pins = {n: v.x(d.um((p["rects"][0][1] + p["rects"][0][3]) / 2)) for n, p in d.ports.items() if n not in ("VPWR", "VGND")}
    for n, x in pins.items():
        s.rect(x - 1.6, v.oy - 5, x + 1.6, v.oy + 7, fill="#ffffff")
    for g, zh in (("uio_oe", "双向：方向"), ("uio_out", "双向：输出"), ("uo_out", "8 个输出"), ("uio_in", "双向：输入"), ("ui_in", "8 个输入")):
        xs = [x for n, x in pins.items() if n.startswith(g + "[")]
        s.path(f"M{min(xs):.1f} {v.oy - 12:.1f}v-6H{max(xs):.1f}v6", DIM, 1.2)
        s.text((min(xs) + max(xs)) / 2, v.oy - 26, f"{g}[7:0]", 13, INK, "middle", mono=True)
        s.text((min(xs) + max(xs)) / 2, v.oy - 45, zh, 13, DIM, "middle")
    xs = [pins[n] for n in ("rst_n", "clk", "ena")]
    s.path(f"M{min(xs):.1f} {v.oy - 12:.1f}v-6H{max(xs):.1f}v6", DIM, 1.2)
    s.text(min(xs) - 4, v.oy - 26, "rst_n clk ena", 13, INK, mono=True)
    s.scalebar(v, 20)
    y = v.oy + v.h + 34
    core = d.core
    ca = (d.um(core[2]) - d.um(core[0])) * (d.um(core[3]) - d.um(core[1]))
    s.text(30, y, f"一格 {um(d.um(d.die[2]))} × {d.um(d.die[3]):.1f} µm，43 个引脚全在上边。自己的电路占了 {area / ca * 100:.0f}% 的地方，其余是填充。", 15)
    x = 30
    for r in seen:
        s.rect(x, y + 20, x + 14, y + 34, fill=ROLE[r][0])
        s.text(x + 21, y + 32, ROLE[r][1], 14)
        x += 21 + 15 * len(ROLE[r][1]) + 26
    x = 30
    for c, t in ((VPWR, "电源条 VPWR"), (VGND, "电源条 VGND"), ("#8b98a9", "连线"), ("#1d2530", "填充")):
        s.rect(x, y + 52, x + 14, y + 66, fill=c, stroke=LINE, sw=0.8)
        s.text(x + 21, y + 64, t, 14)
        x += 21 + 11 * len(t) + 34
    out(s, f"{ds.name}_tile")


SOC = {"floorplan": floorplan, "layout": layout}
TT = {"tile": tile}
