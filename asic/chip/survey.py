"""从真的版图里量出插图要用的形状，存进 rec/，这样没有装工艺库也能画。由 chip.py 运行：

    python3 chip.py tool python survey.py cells                 两个 IO 单元在硅面上的图形             → rec/shapes_cells.json
    python3 chip.py tool python survey.py floor hello           平面图：焊盘、IO 单元、宏、标准单元    → rec/shapes_floor_hello.json
    python3 chip.py tool python survey.py cut hello             从芯片的边缘往里切一刀                 → rec/shapes_cut.json
    python3 chip.py tool python survey.py fill sram             每一格里有多少金属，填充以前和以后      → rec/shapes_fill_sram.json
    python3 chip.py tool python survey.py scene hello           三维图要的：整颗芯片，和左下角的一小块  → rec/shapes_scene_hello.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import klayout.db as kdb

import chip
import finish

HERE = Path(__file__).resolve().parent
REC = HERE / "rec"
R = kdb.Region
IO = chip.PDK_ROOT / chip.PDK / "libs.ref/sg13g2_io/gds/sg13g2_io.gds"
# 从下往上：名字，GDS 层号
STACK = [("Activ", 1), ("Cont", 6), ("Metal1", 8), ("Via1", 19), ("Metal2", 10), ("Via2", 29), ("Metal3", 30), ("Via3", 49), ("Metal4", 50), ("Via4", 66), ("Metal5", 67),
         ("TopVia1", 125), ("TopMetal1", 126), ("TopVia2", 133), ("TopMetal2", 134)]


def load(path: Path) -> kdb.Layout:
    ly = kdb.Layout(True)
    ly.read(str(path))
    return ly


def step(design: str, part: str) -> Path:
    """某一步写出的版图。"""
    ds = sorted((HERE / "build" / design / "run").glob(f"*-{part}/chip_top.gds"), key=lambda p: int(p.parent.name.split("-")[0]))
    if not ds:
        sys.exit(f"先把 {design} 跑完：make chip D={design}")
    return ds[-1]


def save(name: str, data) -> None:
    REC.mkdir(exist_ok=True)
    f = REC / f"shapes_{name}.json"
    f.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"rec/{f.name}  {f.stat().st_size / 1024:.0f} KB")


def polys(r: kdb.Region, dbu: float) -> list:
    """每个多边形：外圈一串坐标，后面跟着洞。单位 µm。"""
    out = []
    for p in r.merged().each():
        rings = [[(q.x, q.y) for q in p.each_point_hull()]] + [[(q.x, q.y) for q in p.each_point_hole(k)] for k in range(p.holes())]
        out.append([[round(v * dbu, 2) for q in ring for v in q] for ring in rings])
    return out


def cells() -> None:
    """硅面上的图形，按用途分开：阱、阱的抽头、衬底的抽头、晶体管、栅极、多晶硅电阻。"""
    ly, out = load(IO), {}
    for name in ("sg13g2_IOPadOut16mA", "sg13g2_IOPadIOVdd"):
        c = ly.cell(name)
        g = lambda n, d=0: R(c.begin_shapes_rec(ly.layer(n, d))).merged()  # noqa: B023,E731
        activ, psd, well, poly = g(1), g(14), g(31), g(5)
        n, p = activ - psd, activ & psd
        gate = poly & activ
        chan = gate.sized(round(2 / ly.dbu))                     # 离栅极 2 µm 以内的扩散区算晶体管的，其余的是抽头和二极管
        near = lambda r: r & chan  # noqa: B023,E731
        out[name[7:]] = {"box": [80, 180], "well": polys(well, ly.dbu), "ntap": polys((n & well) - near(n & well), ly.dbu), "ptap": polys((p - well) - near(p - well), ly.dbu),
                         "ndio": polys((n - well) - near(n - well), ly.dbu), "pdio": polys((p & well) - near(p & well), ly.dbu),
                         "nmos": polys(near(n - well), ly.dbu), "pmos": polys(near(p & well), ly.dbu), "gate": polys(gate, ly.dbu), "res": polys(poly - poly.interacting(gate), ly.dbu)}
    save("cells", out)


def floor(design: str) -> None:
    ly = load(step(design, "chip-filler"))
    top, w = ly.top_cell(), ly.dbu
    die = finish.chip_box(ly, top)
    out: dict = {"die": [round(die.width(), 1), round(die.height(), 1)], "io": [], "pad": [], "ram": [], "seal": []}
    grid, cell = 20.0, {}
    for i in top.each_inst():
        b, n = i.bbox().to_dtype(w), i.cell.name
        box = [round(v, 2) for v in (b.left - die.left, b.bottom - die.bottom, b.right - die.left, b.top - die.bottom)]
        if n.startswith("sg13g2_IOPad"):
            out["io"].append([n[12:], *box])
        elif n.startswith("bondpad"):
            out["pad"].append(box)
        elif n.startswith("RM_IHPSG13"):
            out["ram"].append([n, *box])
        elif n.startswith("sealring"):
            out["seal"] = box
        elif n.startswith("sg13g2_") and not n.startswith(("sg13g2_Corner", "sg13g2_Filler", "sg13g2_fill", "sg13g2_decap")):
            k = (int((box[0] + box[2]) / 2 // grid), int((box[1] + box[3]) / 2 // grid))
            cell[k] = cell.get(k, 0) + (box[2] - box[0]) * (box[3] - box[1])
    out["grid"], out["cells"] = grid, [[x, y, round(a / grid ** 2, 2)] for (x, y), a in sorted(cell.items())]
    save(f"floor_{design}", out)


def cut(design: str) -> None:
    """在左边的一个 3.3 V 焊盘正中间、和两个焊盘之间，各从边缘往里切一刀：每一层从哪里到哪里有图形。"""
    ly = load(step(design, "chip-filler"))
    top, w = ly.top_cell(), ly.dbu
    die = finish.chip_box(ly, top)
    io = [i.bbox().to_dtype(w) for i in top.each_inst() if i.cell.name.startswith("sg13g2_IOPad") and i.bbox().to_dtype(w).left - die.left < 200]
    mid = min(io, key=lambda b: abs(b.center().y - die.center().y))
    out = {}
    for name, y in (("pad", mid.center().y), ("seal", mid.top + 21.3)):
        line = kdb.DBox(die.left, y - 0.005, die.left + 420, y + 0.005).to_itype(w)
        rows = {}
        for layer, num in [*STACK, ("Passiv", 9), ("NWell", 31), ("pSD", 14)]:
            r = R()
            for d in (0,):
                r.insert(top.begin_shapes_rec_touching(ly.layer(num, d), line))
            r = (r & R(line)).merged()
            rows[layer] = [[round(b.left * w - die.left, 2), round(b.right * w - die.left, 2)] for b in sorted((p.bbox() for p in r.each()), key=lambda b: b.left)]
        out[name] = rows
    save("cut", out)


def squares(ly: kdb.Layout, top: kdb.Cell, num: int, die: kdb.DBox) -> dict:
    """一层金属：每 100 µm 见方有百分之几；另外照规则用 800 µm 的窗口量一遍。"""
    total, wins = finish.measure(ly, top, num, die)
    r = R()
    for d in (0, 22):
        r.insert(top.begin_shapes_rec(ly.layer(num, d)))
    r.merge()
    n = round(die.width() / 100)
    size, rows = die.width() / n, []
    for j in range(n):
        strip = r & R(kdb.DBox(die.left, die.bottom + j * size, die.right, die.bottom + (j + 1) * size).to_itype(ly.dbu))
        rows.append([round((strip & R(kdb.DBox(die.left + i * size, die.bottom + j * size, die.left + (i + 1) * size, die.bottom + (j + 1) * size).to_itype(ly.dbu))).area() * ly.dbu ** 2
                           / size ** 2 * 100) for i in range(n)])
    return {"total": round(total, 1), "low": round(min(wins)[0], 1), "high": round(max(wins)[0], 1), "size": size, "rows": rows}


def fill(design: str) -> None:
    """Metal2 和 Metal3 的密度，填充以前和以后。finish.py 在线缝里补过短线的，再量一次补以前的样子：
    短线画在填充单元里、用的是布线的类型 0，填充块是类型 22，去掉前一种就行。"""
    out: dict = {}
    for when, part in (("before", "chip-sealring"), ("after", "chip-filler")):
        ly = load(step(design, part))
        top = ly.top_cell()
        die = finish.chip_box(ly, top)
        for lay, num in (("Metal2", 10), ("Metal3", 30)):
            out.setdefault(lay, {})[when] = squares(ly, top, num, die)
            for c in ly.each_cell():
                own = c.shapes(ly.layer(num, 0))
                if c.name.endswith("_fill") and own.size():
                    out[lay]["lines"] = own.size()
                    own.clear()
                    out[lay]["blocks"] = squares(ly, top, num, die)
    save(f"fill_{design}", out)


def bricks(r: kdb.Region, w: float, x0: float, y0: float, *, unit: float = 0.1) -> dict:
    """一层图形切成长方形，坐标从 (x0, y0) 量起，取整到 unit 微米；带斜边的单独留成多边形。"""
    out: dict = {"r": [], "p": []}
    for p in r.merged().decompose_trapezoids_to_region(kdb.Polygon.TD_htrapezoids).each():
        k = lambda v, o: round((v * w - o) / unit)  # noqa: B023,E731
        b = p.bbox()
        if p.is_box():
            out["r"].append([k(b.left, x0), k(b.bottom, y0), k(b.right, x0), k(b.top, y0)])
        else:
            out["p"].append([v for q in p.each_point_hull() for v in (k(q.x, x0), k(q.y, y0))])
    return out


def scene(design: str) -> None:
    """填充以前的版图（填充块会把什么都盖住）。整颗芯片只取看得见的几层；左下角 560 µm 见方的一块取全部金属。"""
    ly = load(step(design, "chip-sealring"))
    top, w = ly.top_cell(), ly.dbu
    die = finish.chip_box(ly, top)
    um = lambda v: round(v / w)  # noqa: E731
    cx, cy = die.center().x, die.center().y
    layer = lambda n, box: (R(top.begin_shapes_rec_touching(ly.layer(n, 0), box.to_itype(w))) & R(box.to_itype(w))).merged()  # noqa: E731
    whole = kdb.DBox(die.left, die.bottom, die.right, die.top)
    out: dict = {"die": [round(die.width(), 1), round(die.height(), 1)], "io": [], "pad": [], "ram": [], "unit": 0.1}
    cells = R()
    for i in top.each_inst():
        b, n = i.bbox().to_dtype(w), i.cell.name
        box = [round((v - o) * 10) for v, o in ((b.left, cx), (b.bottom, cy), (b.right, cx), (b.top, cy))]
        if n.startswith("sg13g2_IOPad"):
            out["io"].append([n[12:], *box])
        elif n.startswith("bondpad"):
            out["pad"].append(box)
        elif n.startswith("RM_IHPSG13"):
            out["ram"].append([n, *box])
        elif n.startswith("sg13g2_") and not n.startswith(("sg13g2_Corner", "sg13g2_Filler", "sg13g2_fill", "sg13g2_decap")):
            cells.insert(i.bbox())
    near = um(1.6)                                             # 隔得很近的单元并成一条，再去掉零星的缝
    out["cells"] = bricks(cells.merged().sized(near, 0, 2).merged().sized(-near, 0, 2), w, cx, cy)["r"]
    tm2, tm1 = layer(134, whole), layer(126, whole)
    pads = R([i.bbox() for i in top.each_inst() if i.cell.name.startswith("bondpad")])
    core = R(kdb.DBox(die.left + 322, die.bottom + 322, die.right - 322, die.top - 322).to_itype(w))
    out["open"] = bricks(layer(9, whole) & pads, w, cx, cy)["r"]
    out["tm2"] = bricks(tm2 - pads, w, cx, cy)
    out["tm1"] = bricks(tm1 & core, w, cx, cy)
    rams = R([i.bbox() for i in top.each_inst() if i.cell.name.startswith("RM_IHPSG13")])
    out["m5"] = bricks(layer(67, whole) & rams, w, cx, cy)["r"]
    # 左下角
    side, ox, oy = 560.0, die.left, die.bottom
    frame = kdb.DBox(ox, oy, ox + side, oy + side)
    out["corner"] = {"side": side}
    for name, num in STACK:
        r = layer(num, frame)
        if "ia" in name or name == "Cont":                     # 过孔只留连成线的（封口环），别的太小，看不见
            r = r & (R(frame.to_itype(w)) - R(kdb.DBox(ox + 60, oy + 60, ox + side, oy + side).to_itype(w)))
        elif name != "TopMetal2":
            r = r.sized(um(0.9)).sized(-um(0.9)).sized(-um(0.6)).sized(um(0.6))      # 挨得近的并起来，太细的去掉
        out["corner"][name] = bricks(r, w, ox, oy)
    out["corner"]["Passiv"] = bricks(layer(9, frame), w, ox, oy)
    save(f"scene_{design}", out)


if __name__ == "__main__":
    what, more = sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2:]
    if (what, len(more)) not in (("cells", 0), ("floor", 1), ("cut", 1), ("fill", 1), ("scene", 1)):
        sys.exit(__doc__)
    {"cells": cells, "floor": floor, "cut": cut, "fill": fill, "scene": scene}[what](*more)
