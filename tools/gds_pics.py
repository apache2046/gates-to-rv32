"""把流程的结果画成书里用的图（SVG；元件多的图里嵌一张调色板 PNG 当底图）。只用标准库。

    python3 tools/gds_pics.py counter [--tag run] [--only place,route]     小设计：全部是矢量图
    python3 tools/gds_pics.py rv32 [--tag run] [--only place,clock,path]   处理器：光栅底图加矢量标注
    python3 tools/gds_pics.py rv32 --tag t1_default --only path --suffix _before     用另一次运行再画一份
    python3 tools/gds_pics.py soc | tt                                     带 SRAM 宏的芯片；Tiny Tapeout 的一格
    python3 tools/gds_pics.py list                                         有哪些图

输出到 asic/gds/pics/。数据来自 build/<设计>/<名字>/ 里各步的 DEF、最后的 GDS 和时序报告。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gds import sram_missing, NO_SRAM, BUILD, GDS  # noqa: E402
from gds_draw import BG, LAYER_COLOR, SKY130, Plane, Sheet, View, compose, png_bytes  # noqa: E402
from gds_read import Def, Inst, Lef, flatten, read_def, read_gds, read_lef  # noqa: E402
from gds_report import find, parse_path  # noqa: E402, F401  后一个是给 gds_pics_cpu.py 用的
from setup_gds import PDK, PDK_ROOT  # noqa: E402

PICS = GDS / "pics"
REF = PDK_ROOT / PDK / "libs.ref" / "sky130_fd_sc_hd"

# 单元按“干什么用的”分类上色；全章同一套颜色。设计里本来就有的：触发器蓝、逻辑灰；流程自己加的：橙、青、黄
ROLE = {
    "ff": ("#338ced", "触发器"), "logic": ("#a9b5c4", "组合逻辑"), "clk": ("#e76624", "时钟缓冲器"), "hold": ("#00a888", "修 hold 的延迟单元"),
    "buf": ("#d28e05", "流程加的缓冲器"), "tie": ("#dfe6f0", "常数 0 / 1"), "diode": ("#e24d8b", "天线二极管"),
    "tap": ("#7a6bb8", "阱接触"), "end": ("#5d6b80", "行首行尾"), "fill": ("#2b3542", "填充"),
}
FLOPS = ("df", "edf", "sdf", "dl", "sedf")
PINS_DONE = ("Odb.ApplyDEFTemplate", "Odb.CustomIOPlacement", "OpenROAD.IOPlacement")      # 引脚由这几步之一放好
INK, DIM, LINE = "#e6ebf2", "#9aa7b8", "#4a5869"
VPWR, VGND = "#eb6263", "#338ced"


def short(cell: str) -> str:
    return cell.split("__", 1)[1] if "__" in cell else cell


def role(i: Inst) -> str:
    c, n = short(i.cell), i.name
    if c.startswith("fill") or (c.startswith("decap") and n.startswith("FILLER")):
        return "fill"
    if c.startswith("tap"):
        return "tap"
    if c.startswith("decap"):
        return "end"
    if c.startswith("diode") or n.startswith("ANTENNA"):
        return "diode"
    if c.startswith("conb"):
        return "tie"
    if re.match(r"clkbuf_|clkload|delaybuf|clkinv_", n) or n.startswith("clkbuf"):
        return "clk"
    if c.startswith(FLOPS) and not c.startswith("dlygate") and not c.startswith("dlymetal"):
        return "ff"
    if n.startswith("hold"):
        return "hold"
    if re.match(r"(fanout|max_cap|max_length|wire|input|output|rebuffer|place|split|repeater|load_slew)\d*", n):
        return "buf"
    return "logic"


class Design:
    """一次流程运行的数据，用到哪样读哪样。"""

    def __init__(self, design: str, tag: str):
        self.name, self.tag = design, tag
        self.run = BUILD / design / tag
        if not self.run.exists():
            sys.exit(f"{design} 还没有跑完的版图（{tag}）：先运行 make gds D={design}")
        self._lef: Lef | None = None
        self._def: dict = {}
        self._gds = None

    @property
    def lef(self) -> Lef:
        if self._lef is None:
            self._lef = read_lef(REF / "techlef" / "sky130_fd_sc_hd__nom.tlef")
            read_lef(REF / "lef" / "sky130_fd_sc_hd.lef", self._lef)
            for f in sorted((PDK_ROOT / PDK / "libs.ref").glob("sky130_sram_macros/lef/*.lef")):
                read_lef(f, self._lef)
        return self._lef

    def step_def(self, *sids: str, nth: int = -1) -> Def:
        """某一步写出的 DEF。给几个名字时，取第一个真的写了 DEF 的（同一件事可能由不同的步骤做）。"""
        for sid in sids:
            d = find(self.run, sid, nth)
            f = next(d.glob("*.def"), None) if d else None
            if f:
                break
        else:
            sys.exit(f"{self.run.name} 里没有 {'、'.join(sids)} 的结果")
        if f not in self._def:
            self._def[f] = read_def(f)
        return self._def[f]

    @property
    def final(self) -> Def:
        f = next((self.run / "final" / "def").glob("*.def"))
        if f not in self._def:
            self._def[f] = read_def(f)
        return self._def[f]

    @property
    def gds(self):
        if self._gds is None:
            self._gds = read_gds(next((self.run / "final" / "gds").glob("*.gds")))
        return self._gds

    def box(self, i: Inst, d: Def) -> tuple[float, float, float, float]:
        m = self.lef.macros[i.cell]
        w, h = (m.w, m.h) if i.orient in ("N", "S", "FN", "FS") else (m.h, m.w)
        return d.um(i.x), d.um(i.y), d.um(i.x) + w, d.um(i.y) + h

    def pin_at(self, i: Inst, pin: str, d: Def) -> tuple[float, float]:
        """引脚中心在芯片上的位置（微米）。"""
        m = self.lef.macros[i.cell]
        r = [q for q in m.pins.get(pin, {"rects": []})["rects"] if q[0] in ("li1", "met1", "met2", "met3", "met4")]
        x0, y0, x1, y1 = self.box(i, d)
        if not r:
            return (x0 + x1) / 2, (y0 + y1) / 2
        cx, cy = (r[0][1] + r[0][3]) / 2, (r[0][2] + r[0][4]) / 2
        if i.orient in ("FN", "S"):
            cx = m.w - cx
        if i.orient in ("FS", "S"):
            cy = m.h - cy
        return x0 + cx, y0 + cy


def um(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def die_frame(s: Sheet, v: View, d: Def) -> None:
    s.rect(*v.rect((d.um(d.die[0]), d.um(d.die[1]), d.um(d.die[2]), d.um(d.die[3]))), stroke=DIM, sw=1.5)


def seg_rect(d: Def, lef: Lef, g) -> tuple[float, float, float, float]:
    """一段连线占的矩形（微米）。"""
    if g.w == -1:
        return d.um(g.x0), d.um(g.y0), d.um(g.x1), d.um(g.y1)
    w = d.um(g.w) if g.w else lef.layers.get(g.layer, {}).get("width", 0.14)
    h = w / 2
    return d.um(min(g.x0, g.x1)) - h, d.um(min(g.y0, g.y1)) - h, d.um(max(g.x0, g.x1)) + h, d.um(max(g.y0, g.y1)) + h


# ═════════════════════════════════ 小设计：矢量图 ═════════════════════════════════
def small_floorplan(ds: Design) -> None:
    """floorplan 做完：芯片外框、一行行的格子、电源条、阱接触单元、引脚。逻辑单元还一个都没有放。"""
    d = ds.step_def(*PINS_DONE)
    W, H = 960, 656
    s = Sheet(W, H, title="计数器：floorplan 和电源网格")
    v = View((0, 0, d.um(d.die[2]), d.um(d.die[3])), 600, ox=28, oy=28)
    for k, (_, x, y, o, n, st) in enumerate(d.rows):
        s.rect(*v.rect((d.um(x), d.um(y), d.um(x + n * st), d.um(y) + 2.72)), fill="#1a222d" if k % 2 else "#212b38")
    for i in d.insts.values():
        r = role(i)
        if r in ("tap", "end"):
            s.rect(*v.rect(ds.box(i, d)), fill=ROLE[r][0], op=0.9, tip=f"{i.name}（{short(i.cell)}）")
    for net, color in (("VGND", VGND), ("VPWR", VPWR)):
        for g in d.snets[net].segs:
            if g.via:
                continue
            r = seg_rect(d, ds.lef, g)
            if g.layer == "met1":
                s.rect(*v.rect(r), fill=color, op=0.75)
            elif g.layer in ("met4", "met5"):
                s.rect(*v.rect(r), fill=color, op=0.42, stroke=color, sw=1)
    die_frame(s, v, d)
    for n, p in d.ports.items():
        if n in ("VPWR", "VGND"):
            continue
        ly, x0, y0, x1, y1 = p["rects"][0]
        r = v.rect((d.um(x0), d.um(y0), d.um(x1), d.um(y1)))
        s.rect(*r, fill="#ffd866")
        cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        if cx < v.ox + 60:
            s.text(r[2] + 6, cy + 5, n, 14, mono=True, halo=True)
        elif cx > v.ox + v.w - 60:
            s.text(r[0] - 6, cy + 5, n, 14, anchor="end", mono=True, halo=True)
        elif cy < v.oy + 60:
            s.text(cx, r[3] + 16, n, 14, anchor="middle", mono=True, halo=True)
        else:
            s.text(cx, r[1] - 8, n, 14, anchor="middle", mono=True, halo=True)
    x = 652
    s.text(x, 48, "floorplan 做完", 20, bold=True)
    core = d.core
    y = 80
    for t in (f"芯片 {um(d.um(d.die[2]))} × {um(d.um(d.die[3]))} µm", f"摆单元的区域 {um(d.um(core[2] - core[0]))} × {um(d.um(core[3] - core[1]))} µm",
              f"{len(d.rows)} 行，每行高 2.72 µm、{d.rows[0][4]} 格"):
        s.text(x, y, t, 14, DIM)
        y += 24
    y = s.legend(x, y + 16, [(VPWR, "电源 VPWR（1.8 V）"), (VGND, "地 VGND")])
    y += 10
    for t in ("细横线：第 1 层，每行上下各一条", "竖条：第 4 层金属", "宽横条：第 5 层金属", "同一种电源在交叉处打通孔相连"):
        s.text(x + 21, y, t, 13.5, DIM)
        y += 23
    y = s.legend(x, y + 8, [(ROLE["tap"][0], "阱接触单元"), (ROLE["end"][0], "行首行尾的单元"), ("#ffd866", "引脚")])
    s.text(x, y + 26, "逻辑单元还一个都没有放", 14, INK)
    s.scalebar(v, 10)
    out(s, "counter_floorplan")


def small_place(ds: Design) -> None:
    """placement 的最后结果：每个单元写上名字，按用途上色。"""
    d = ds.final
    W, H = 960, 826
    c = [d.um(z) for z in d.core]
    s = Sheet(W, H, title="计数器：每一个标准单元")
    v = View((c[0] - 1, c[1] - 1, c[2] + 1, c[3] + 1), 940, ox=10, oy=78)
    s.rect(*v.rect(tuple(c)), fill="#161d27")
    count: dict[str, int] = {}
    area: dict[str, float] = {}
    q_of = {}
    drives = {}                                      # 缓冲器的输入线 → 输出线
    for n in d.nets.values():
        for inst, pin in n.pins:
            if pin == "X" and inst != "PIN" and role(d.insts[inst]) == "buf":
                drives[next(m.name for m in d.nets.values() if (inst, "A") in m.pins)] = n.name
    for n in d.nets.values():                        # 触发器存的是哪一位：看它的 Q（隔着输出缓冲器）接到哪个端口
        for inst, pin in n.pins:
            if pin == "Q":
                q_of[inst] = n.name if n.name in d.ports else drives.get(n.name, n.name)
    for i in d.insts.values():
        r = role(i)
        b = ds.box(i, d)
        count[r] = count.get(r, 0) + 1
        area[r] = area.get(r, 0) + (b[2] - b[0]) * (b[3] - b[1])
        x0, y0, x1, y1 = v.rect(b)
        s.rect(x0, y0, x1, y1, fill=ROLE[r][0], op=0.35 if r == "fill" else 0.92, stroke=BG, sw=1.2, tip=f"{i.name}：{short(i.cell)}")
        if r in ("fill", "tap", "end"):
            continue
        t, w = short(i.cell), x1 - x0
        if len(t) * 8.2 > w:                         # 放不下就先去掉末尾的驱动强度，再不行就竖着写
            t = t.rsplit("_", 1)[0]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        fs = min(13.2, w / len(t) / 0.605)
        if fs >= 12.4:
            s.text(cx, cy + (-4 if r == "ff" else 4.5), t, round(fs, 1), "#0c1117", "middle", mono=True, bold=True)
        elif w > 13:
            s.text(cx + 4.5, cy, t, 13.2, "#0c1117", "middle", mono=True, bold=True, rot=-90)
        if r == "ff":
            s.text(cx, cy + 16, q_of.get(i.name, ""), 14, "#0c1117", "middle", mono=True)
    s.text(20, 34, "placement 和 CTS 做完", 20, bold=True)
    s.text(20, 61, f"{len(d.rows)} 行；单元都高 2.72 µm，宽度不同。相邻两行上下颠倒，共用一条电源轨", 14, DIM)
    k, top = 0, v.oy + v.h + 14
    for r in ("ff", "logic", "clk", "hold", "buf", "tie", "diode", "tap", "end", "fill"):
        if r in count:
            x, y = 20 + (k % 4) * 236, top + (k // 4) * 27
            s.rect(x, y, x + 14, y + 14, fill=ROLE[r][0], op=0.5 if r == "fill" else 1)
            s.text(x + 22, y + 12, f"{ROLE[r][1]} {count[r]}", 14)
            k += 1
    tot = (c[2] - c[0]) * (c[3] - c[1])
    used = sum(a for r, a in area.items() if r != "fill")
    s.text(940, 34, f"不算填充，占了 {used / tot * 100:.0f}% 的格子", 14, DIM, "end")
    s.scalebar(v, 5, x=812, y=62)
    out(s, "counter_place")


def small_route(ds: Design) -> None:
    """routing：每一层金属一种颜色，单元退到背景里。"""
    d = ds.final
    W, H = 960, 656
    s = Sheet(W, H, title="计数器：routing")
    v = View((0, 0, d.um(d.die[2]), d.um(d.die[3])), 600, ox=28, oy=28)
    for i in d.insts.values():
        r = role(i)
        if r != "fill":
            s.rect(*v.rect(ds.box(i, d)), fill="#26303d", stroke="#3a4757", sw=0.7)
    die_frame(s, v, d)
    length: dict[str, float] = {}
    nvia: dict[str, int] = {}
    for ly in ("li1", "met1", "met2", "met3", "met4", "met5"):
        for n in d.nets.values():
            for g in n.segs:
                if g.layer != ly or g.via:
                    continue
                s.rect(*v.rect(seg_rect(d, ds.lef, g)), fill=LAYER_COLOR[ly], op=0.95, tip=n.name)
                if g.w != -1:
                    length[ly] = length.get(ly, 0) + d.um(abs(g.x1 - g.x0) + abs(g.y1 - g.y0))
    for n in d.nets.values():
        for g in n.segs:
            if g.via:
                nvia[g.via.split("_")[0]] = nvia.get(g.via.split("_")[0], 0) + 1
                if not g.via.startswith("L1M1"):
                    x, y = v.x(d.um(g.x0)), v.y(d.um(g.y0))
                    s.rect(x - 1.6, y - 1.6, x + 1.6, y + 1.6, fill="#ffffff")
    for n, p in d.ports.items():
        if n in ("VPWR", "VGND"):
            continue
        ly, x0, y0, x1, y1 = p["rects"][0]
        s.rect(*v.rect((d.um(x0), d.um(y0), d.um(x1), d.um(y1))), fill="#ffd866")
    x, y = 652, 48
    s.text(x, y, "routing 做完", 20, bold=True)
    s.text(x, y + 30, f"{len(d.nets)} 条线，一共 {sum(length.values()):,.0f} µm", 14, DIM)
    y += 62
    for ly, nm in (("met1", "第 1 层金属（横）"), ("met2", "第 2 层金属（竖）"), ("met3", "第 3 层金属（横）"), ("met4", "第 4 层金属（竖）")):
        if ly in length:
            s.rect(x, y, x + 14, y + 14, fill=LAYER_COLOR[ly])
            s.text(x + 22, y + 12, nm, 14)
            s.text(x + 284, y + 12, f"{length[ly]:,.0f} µm", 14, DIM, "end")
            y += 27
    s.rect(x + 4, y + 4, x + 10, y + 10, fill="#ffffff")
    s.text(x + 22, y + 12, "通孔：上下两层在这里接通", 14)
    y += 27
    s.rect(x, y, x + 14, y + 14, fill="#26303d", stroke="#3a4757")
    s.text(x + 22, y + 12, "标准单元", 14)
    s.text(x, y + 56, "相邻两层走线方向垂直：", 14, DIM)
    s.text(x, y + 78, "要拐弯，就换一层", 14, DIM)
    s.text(x, y + 112, "电源条没有画出来", 14, DIM)
    s.scalebar(v, 10)
    out(s, "counter_route")


PANELS = [   # 分层图的八格：标题、说明、里面有哪些层
    ("晶体管", "红压着绿，就是一个晶体管", ("nwell", "diff", "tap", "poly")),
    ("局部互连 li1", "单元里面的连线", ("li1", "licon1")),
    ("第 1 层金属", "每行两条电源轨；横走的短线", ("met1", "mcon")),
    ("第 2 层金属", "竖着走", ("met2", "via")),
    ("第 3 层金属", "横着走，连到两边的引脚", ("met3", "via2")),
    ("第 4 层金属", "竖着的电源条", ("met4", "via3")),
    ("第 5 层金属", "横着的电源条", ("met5", "via4")),
    ("叠在一起", "从芯片上方往下看", ("diff", "poly", "li1", "met1", "met2", "met3", "met4", "met5")),
]


def small_layers(ds: Design) -> None:
    """同一块版图，一层一层拆开看。每一格就是工厂的一张（或几张）光罩。"""
    g, d = ds.gds, ds.final
    top = g.tops()[0]
    want = dict(SKY130)
    c = [d.um(z) for z in d.core]
    bb = (c[0] - 2.5, c[1] - 1.5, c[2] + 2.5, c[3] + 1.5)
    polys: dict[str, list] = {}
    for ly, dt, pts, _ in flatten(g, top, set(want)):
        polys.setdefault(want[(ly, dt)], []).append([(x * g.dbu, y * g.dbu) for x, y in pts])
    W, pw, gap = 960, 221, 15
    ph = round(pw * (bb[3] - bb[1]) / (bb[2] - bb[0]))
    s = Sheet(W, 56 + 2 * (ph + 62), title="计数器的版图，一层一层拆开")
    s.text(gap, 36, "同一块版图，一层一层拆开", 20, bold=True)
    s.text(W - gap, 36, f"中间 {um(c[2] - c[0])} × {um(c[3] - c[1])} µm，一共 {sum(len(v) for v in polys.values()):,} 个图形", 14, DIM, "end")
    px, py = pw * 3, ph * 3                          # 底图按三倍分辨率画，放大看也清楚
    for k, (name, note, layers) in enumerate(PANELS):
        ox, oy = gap + (k % 4) * (pw + gap), 54 + (k // 4) * (ph + 62)
        v = View(bb, px, py)
        planes = []
        for ly in layers:
            pl = Plane(px, py)
            for pts in polys.get(ly, []):
                pl.poly([(v.x(x), v.y(y)) for x, y in pts])
            alpha = {"nwell": 0.55, "met4": 0.8, "met5": 0.8}.get(ly, 1.0) if k < 7 else {"met4": 0.45, "met5": 0.45, "diff": 0.7}.get(ly, 0.85)
            planes.append((pl, LAYER_COLOR[ly], alpha))
        a, pa = compose(planes[:5], levels=3 if len(planes) > 5 else None)
        s.image(png_bytes(px, py, a, pa), ox, oy, pw, ph)
        for pl, color, alpha in planes[5:]:          # 一张调色板图最多合成五层，其余的叠在上面
            idx, pal = compose([(pl, color, 1.0)], bg="#000000", levels=2)
            s.add(f'<g style="mix-blend-mode:screen" opacity="{alpha}">')
            s.image(png_bytes(px, py, idx, pal), ox, oy, pw, ph)
            s.add("</g>")
        s.rect(ox, oy, ox + pw, oy + ph, stroke=LINE)
        s.text(ox, oy + ph + 22, name, 15, bold=True)
        s.text(ox, oy + ph + 42, note, 13.5, DIM)
    out(s, "counter_layers")


def mos(s: Sheet, x: float, y: float, kind: str, name: str, gate_left: bool = True) -> None:
    """画一个 MOS 管的符号：(x, y) 是沟道的中心，源漏在上下两头，栅极在一侧。"""
    red, green = LAYER_COLOR["poly"], LAYER_COLOR["diff"]
    k = -1 if gate_left else 1
    s.path(f"M{x} {y - 34}V{y - 20}M{x} {y + 20}V{y + 34}", green, 5)
    s.path(f"M{x} {y - 20}V{y + 20}", green, 9)
    s.path(f"M{x + k * 11} {y - 19}V{y + 19}", red, 5)
    if kind == "p":
        s.circle(x + k * 18, y, 5, BG, red, 2.5)
        s.path(f"M{x + k * 23} {y}H{x + k * 52}", red, 3)
    else:
        s.path(f"M{x + k * 13} {y}H{x + k * 52}", red, 3)
    s.text(x + k * 60, y + 6, name, 17, anchor="end" if gate_left else "start", bold=True, mono=True)


def small_zoom(ds: Design) -> None:
    """一个与非门：左边是版图，右边是同样四个晶体管的原理图，颜色一一对应。"""
    g = ds.gds
    name = "sky130_fd_sc_hd__nand2_1"
    W, H = 960, 746
    s = Sheet(W, H, title="一个与非门的版图和原理图")
    s.text(24, 36, "一个标准单元：两输入与非门 nand2_1", 20, bold=True)
    s.text(24, 62, "宽 1.38 µm，高 2.72 µm，四个晶体管", 14, DIM)
    v = View((-0.06, -0.3, 1.44, 3.02), 284, ox=146, oy=84)
    s.add(f'<clipPath id="z"><rect x="{v.ox}" y="{v.oy}" width="{v.w}" height="{v.h:.1f}"/></clipPath><g clip-path="url(#z)">')
    items: dict[str, list] = {}
    for ly, dt, pts, _ in flatten(g, name, set(SKY130)):
        items.setdefault(SKY130[(ly, dt)], []).append([(v.x(x * g.dbu), v.y(y * g.dbu)) for x, y in pts])
    for ly, op in (("nwell", 0.5), ("diff", 0.9), ("poly", 0.9), ("li1", 0.5), ("met1", 0.45)):
        for pts in items.get(ly, []):
            s.poly(pts, LAYER_COLOR[ly], op)
    for pts in items.get("licon1", []):
        s.poly(pts, LAYER_COLOR["licon1"], 0.95)
    for pts in items.get("mcon", []):
        s.poly(pts, "none", 1, "#ffffff", 1.6)
    s.add("</g>")
    s.rect(*v.rect((0, 0, 1.38, 2.72)), stroke="#ffffff", sw=1.4, extra='stroke-dasharray="6 5"')

    def call(x: float, y: float, tx: float, label: str, sub_: str = "") -> None:
        """从版图上的一点拉一条线到旁边的说明。"""
        px, py = v.x(x), v.y(y)
        s.circle(px, py, 3.6, "#ffffff")
        s.path(f"M{px:.1f} {py:.1f}H{tx:.1f}", "#ffffff", 1.2, 0.9)
        end = "end" if tx < px else "start"
        dx = -8 if tx < px else 8
        s.text(tx + dx, py + 5, label, 15, anchor=end, bold=True)
        if sub_:
            s.text(tx + dx, py + 24, sub_, 13.5, DIM, end)
    L, R = 128, 448
    call(0.49, 2.0, L, "P 管 B", "宽 1.0 µm")
    call(0.49, 0.56, L, "N 管 B", "宽 0.65 µm")
    call(0.91, 1.83, R, "P 管 A", "宽 1.0 µm")
    call(0.91, 0.7, R, "N 管 A", "宽 0.65 µm")
    call(0.26, 1.19, L, "输入 B")
    call(1.11, 1.25, R, "输入 A")
    call(1.2, 0.38, R, "输出 Y", "紫色那一片")
    call(0.2, 2.72, L, "电源 VPWR")
    call(0.2, 0.0, L, "地 VGND")
    # 原理图
    cx, ty = 740, 96
    blue, vio = LAYER_COLOR["met1"], LAYER_COLOR["li1"]
    s.path(f"M{cx - 100} {ty}H{cx + 100}", blue, 6)
    s.text(cx + 112, ty + 6, "VPWR", 15, mono=True)
    for dx, nm, left in ((-60, "B", True), (60, "A", False)):
        s.path(f"M{cx + dx} {ty}V{ty + 42}", blue, 4)
        mos(s, cx + dx, ty + 76, "p", nm, left)
        s.path(f"M{cx + dx} {ty + 110}V{ty + 150}", vio, 4)
    s.path(f"M{cx - 62} {ty + 150}H{cx + 62}M{cx} {ty + 150}V{ty + 200}M{cx} {ty + 172}H{cx + 90}", vio, 4)
    s.circle(cx, ty + 172, 5, vio)
    s.text(cx + 98, ty + 178, "Y", 17, bold=True, mono=True)
    mos(s, cx, ty + 234, "n", "A", True)
    s.path(f"M{cx} {ty + 268}V{ty + 290}", LAYER_COLOR["diff"], 5)
    mos(s, cx, ty + 324, "n", "B", True)
    s.path(f"M{cx} {ty + 358}V{ty + 396}", blue, 4)
    s.path(f"M{cx - 50} {ty + 396}H{cx + 50}", blue, 6)
    s.text(cx + 62, ty + 402, "VGND", 15, mono=True)
    s.text(cx + 20, ty + 281, "两管之间没有触点：", 13.5, DIM)
    s.text(cx + 20, ty + 301, "扩散区自己就连上了", 13.5, DIM)
    x, y = 590, 544
    for color, a, n in ((LAYER_COLOR["diff"], "扩散区", "晶体管的源极和漏极"), (LAYER_COLOR["poly"], "多晶硅", "栅极；压着扩散区的一段是沟道"), ("#f2f2f2", "触点", "把硅接到上面的连线"),
                        (vio, "局部互连", "单元内部的连线"), (blue, "第 1 层金属", "电源轨；白框是下到互连的孔"), (LAYER_COLOR["nwell"], "N 阱", "P 管做在里面")):
        s.rect(x, y, x + 14, y + 14, fill=color)
        s.text(x + 22, y + 12, a, 14, bold=True)
        s.text(x + 116, y + 12, n, 13.5, DIM)
        y += 27
    s.scalebar(v, 0.5, x=v.ox + 8, y=v.oy + v.h + 18)
    out(s, "cell_nand2")


def small_broken(ds: Design) -> None:
    """故意弄坏的几处：上面四样 DRC 查得出来，下面两样只有 LVS 查得出来。红框是 Magic 报告里写的位置。"""
    import gds_break as gb
    root = BUILD / "counter" / "broken"
    if not (root / "short" / "counter.gds").exists():
        print("  counter_broken.svg 跳过：它画的是弄坏的例子，先运行 make broken")
        return
    RED = "#ff5d5d"
    W, gap = 960, 16
    pw = (W - 5 * gap) / 4
    s = Sheet(W, 632, title="DRC 查得出的错和 LVS 查得出的错")

    def window(gds: Path, box: tuple, x: float, y: float, w: float, layers: tuple, marks: list = ()) -> View:
        g = read_gds(gds)
        v = View(box, w, ox=x, oy=y)
        cid = f"b{len(s.out)}"
        s.add(f'<clipPath id="{cid}"><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{v.h:.1f}"/></clipPath><g clip-path="url(#{cid})">')
        s.rect(x, y, x + w, y + v.h, fill="#161d27")
        got: dict[str, list] = {}
        for ly, dt, pts, _ in flatten(g, "counter", {k for k, n in SKY130.items() if n in layers}, tuple(z / g.dbu for z in box)):
            got.setdefault(SKY130[(ly, dt)], []).append([(v.x(a * g.dbu), v.y(b * g.dbu)) for a, b in pts])
        for ly in layers:
            for pts in got.get(ly, []):
                s.poly(pts, LAYER_COLOR[ly], 0.95 if ly.startswith("via") else 0.72)
        for m in marks:
            r = v.rect(m)
            s.rect(r[0] - 3, r[1] - 3, r[2] + 3, r[3] + 3, stroke=RED, sw=2, extra='stroke-dasharray="5 4"')
        s.add("</g>")
        s.rect(x, y, x + w, y + v.h, stroke=LINE)
        return v
    s.text(gap, 38, "DRC 查得出来：形状不合规则", 20, bold=True)
    rep = gb.magic_drc(root / "drc" / "magic-drc" / "reports" / "drc.magic.rpt")
    boxes = [b for bs in rep.values() for b in bs]
    names = [("met1.1", "宽 0.10 µm，至少要 0.14"), ("met1.2", "相隔 0.10 µm，至少要 0.14"), ("met1.6", "0.04 µm²，至少要 0.083"), ("via.4a、met2.4", "通孔露出一半，应包住 0.055")]
    for k, ((title, _, rects, _), (rule, note)) in enumerate(zip(gb.BAD, names)):
        cx, cy = sum(r[0] + r[2] for r in rects) / len(rects) / 2, sum(r[1] + r[3] for r in rects) / len(rects) / 2
        box = (cx - 1.3, cy - 1.15, cx + 1.3, cy + 1.15)
        hit = [b for b in boxes if box[0] < b[0] and b[2] < box[2] and box[1] < b[1] and b[3] < box[3]]
        v = window(root / "drc" / "counter.gds", box, gap + k * (pw + gap), 56, pw, ("met1", "met2", "via"), hit)
        y = v.oy + v.h + 24
        s.text(v.ox, y, title, 15, bold=True)
        s.text(v.ox, y + 22, note, 13.5, DIM)
        s.text(v.ox, y + 43, f"规则 {rule}", 13.5, DIM)
        if k == 0:
            s.scalebar(v, 0.5)
    y0 = 56 + pw * 2.3 / 2.6 + 110
    s.text(gap, y0, "只有 LVS 查得出来：形状样样合格，电路却不对", 20, bold=True)
    hw = (W - 3 * gap) / 2
    (cx, _), (c0, c1) = gb.CUT_AT, gb.CUT
    v = window(root / "open" / "counter.gds", (cx - 3.6, c0 - 1.0, cx + 3.6, c1 + 1.6), gap, y0 + 18, hw, ("met1", "met2", "via"))
    r = v.rect((cx - 0.14, c0, cx + 0.14, c1))
    s.rect(r[0] - 8, r[1], r[2] + 8, r[3], stroke="#ffffff", sw=1.6, extra='stroke-dasharray="5 4"')
    s.text(r[2] + 18, (r[1] + r[3]) / 2 + 5, "clk 在这里断开 0.4 µm", 15, bold=True, halo=True)
    s.text(v.ox, v.oy + v.h + 26, "DRC：0 处。LVS：引脚 clk 和里面的时钟树对不上", 14)
    s.scalebar(v, 1)
    b = gb.BRIDGE
    mx, my = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    v = window(root / "short" / "counter.gds", (mx - 3.6, my - 1.5, mx + 3.6, my + 1.5), 2 * gap + hw, y0 + 18, hw, ("met1", "met2", "via"))
    r = v.rect(b)
    s.rect(r[0], r[1], r[2], r[3], stroke="#ffffff", sw=1.6, extra='stroke-dasharray="5 4"')
    s.text(r[2] + 14, (r[1] + r[3]) / 2 + 5, "多出来的一小块金属", 15, bold=True, halo=True)
    s.text(r[0] - 10, v.oy + v.h - 18, "net2", 14, anchor="end", mono=True, halo=True)
    s.text(r[2] + 10, v.oy + v.h - 18, "_21_", 14, mono=True, halo=True)
    s.text(v.ox, v.oy + v.h + 26, "DRC：0 处。LVS：版图里的一条线，在网表里是两条", 14)
    s.scalebar(v, 1)
    out(s, "counter_broken")


SUFFIX = ""                                       # --suffix：同一张图用另一次运行再画一份时，文件名后面加的字


def out(s: Sheet, name: str) -> None:
    f = PICS / f"{name}{SUFFIX}.svg"
    n = s.save(f)
    print(f"  {f.relative_to(GDS.parent.parent)}  {n / 1024:.0f} KB")


SMALL = {"floorplan": small_floorplan, "place": small_place, "route": small_route, "layers": small_layers, "zoom": small_zoom, "broken": small_broken}


def pictures(design: str) -> dict:
    """每个设计有哪些图；后两个设计的画法在另外两个文件里，用到才 import。"""
    if design == "counter":
        return SMALL
    from gds_pics_soc import SOC, TT
    if design == "soc":
        return SOC
    if design == "tt" or list((BUILD / design).glob("*/final/def/tt_um_*.def")):         # Tiny Tapeout 的项目都画成一格
        return TT
    from gds_pics_cpu import BIG
    return BIG


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "list":
        for name in ("counter", "rv32", "soc", "tt"):
            for k, fn in pictures(name).items():
                print(f"{name:8} {k:12} {(fn.__doc__ or '').splitlines()[0]}")
        return 0
    design = argv[0]
    tag = argv[argv.index("--tag") + 1] if "--tag" in argv else "run"
    only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else None
    if "--suffix" in argv:
        sys.modules["gds_pics"].SUFFIX = argv[argv.index("--suffix") + 1]
    if sram_missing(design):
        print(NO_SRAM)
        return 0
    ds = Design(design, tag)
    tab = pictures(design)
    for k, fn in tab.items():
        if only is None or k in only:
            fn(ds)
    return 0


if __name__ == "__main__":
    import gds_pics                                # 处理器那几张图也 import 这个模块；大家用同一份
    sys.exit(gds_pics.main(sys.argv[1:]))
