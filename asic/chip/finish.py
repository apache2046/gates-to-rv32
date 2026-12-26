"""整芯片收尾：往空地方填金属，再查每一层够不够满。要用版图虚拟环境里的 Python 跑。

    python finish.py fill 芯片.gds 输出.gds        填充：每一层都填上不接任何东西的小方块
    python finish.py density 芯片.gds              密度：整片算一遍，再用 800 × 800 µm 的窗口扫一遍
    python finish.py probe 芯片.gds                像用万用表那样，一个焊盘一个焊盘地量：谁和谁是通的
    python finish.py pads 芯片.gds 清单.csv 输出.csv     打线焊盘在哪：从做好的版图里量出来，和 gen/ring.csv 对一遍次序
    python finish.py selftest                      拿 PDK 自带的密度考题考一考这里的算法

为什么要填：每做完一层都要把硅片磨平。一处金属密、一处空着，磨出来就高低不平，下一层就光刻不准了。
填充的图案由 PDK 里的 generate_fill.py 生成，它调用 Magic。它见空就填，芯片空的时候会填得太满，这里再均匀地抽掉一些；
布线密的地方它又放不进去，这里再往线缝里补一些短线。
各层的上下限从 PDK 的规则文件里读，和 IHP 自己的 density.drc 用的是同一份数。
"""
from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import klayout.db as kdb

TECH = Path(os.environ["PDK_ROOT"]) / os.environ.get("PDK", "ihp-sg13g2") / "libs.tech"
# 每层的 GDS 编号；类型 0 是画的，22 是填的，24 是开的槽，Activ 还有 20
LAYERS = {"Activ": 1, "GatPoly": 5, "Metal1": 8, "Metal2": 10, "Metal3": 30, "Metal4": 50, "Metal5": 67, "TopMetal1": 126, "TopMetal2": 134}
# 每层四条规则：整片至少、整片至多、窗口至少、窗口至多
RULES = {"Activ": ("AFil.g", "AFil.g1", "AFil.g2", "AFil.g3"), "GatPoly": ("GFil.g", "", "", ""),
         **{f"Metal{n}": (f"M{n}.j", f"M{n}.k", f"M{n}Fil.h", f"M{n}Fil.k") for n in range(1, 6)},
         "TopMetal1": ("TM1.c", "TM1.d", "", ""), "TopMetal2": ("TM2.c", "TM2.d", "", "")}
SAY = ("整片少于", "整片多于", "窗口少于", "窗口多于")
WINDOW = 800.0
# 填充块最窄能有多窄，µm：版图规则手册的 5.6、5.9、5.18、5.23、5.26 节
NARROWEST = {"Activ": 1.0, "GatPoly": 0.7, **{f"Metal{n}": 1.0 for n in range(1, 6)}, "TopMetal1": 5.0, "TopMetal2": 5.0}


def rule_values() -> dict[str, float]:
    base = json.loads((TECH / "klayout/tech/drc/rule_decks/sg13g2_tech_default.json").read_text())["drc_rules"]
    return base | json.loads((TECH / "klayout/python/sg13g2_pycell_lib/sg13g2_tech_mod.json").read_text())["drc_rules"]


def limits(lay: str) -> list[float | None]:
    """这一层四条规则的数值，百分之几。规则文件里 Metal2 到 Metal5 合用 Mn_，填充合用 MFil_。"""
    v = rule_values()
    out = []
    for r in RULES[lay]:
        k = r.replace(".", "_")
        if k and k not in v:
            k = ("MFil" if "Fil" in k else "Mn") + k[k.index("_"):]
        out.append(v[k] * 100 if k else None)
    return out


# ───────────────────────────────── 密度 ─────────────────────────────────
def starts(length: float) -> list[float]:
    """窗口从哪里开始：每次挪半个窗口，最后补一个，正好贴着另一头。"""
    if length <= WINDOW:
        return [0.0]
    out = [k * WINDOW / 2 for k in range(int((length - WINDOW) // (WINDOW / 2)) + 1)]
    return out if abs(out[-1] + WINDOW - length) < 1e-6 else [*out, length - WINDOW]


def chip_box(ly: kdb.Layout, top: kdb.Cell) -> kdb.DBox:
    """芯片的边界：封口环外面的那个框（39/4）；没有就用整个版图的外框。"""
    for layer in ((189, 0), (39, 4)):
        b = kdb.Region(top.begin_shapes_rec(ly.layer(*layer))).bbox().to_dtype(ly.dbu)
        if not b.empty():
            return b
    return top.dbbox()


def measure(ly: kdb.Layout, top: kdb.Cell, num: int, box: kdb.DBox) -> tuple[float, list[tuple[float, float, float]]]:
    """（整片的密度，每个窗口的密度和左下角），百分之几。

    把芯片按所有窗口的边切成小格，每格的面积只算一次；一个窗口的面积就是几格相加。"""
    xs = sorted({x for s in starts(box.width()) for x in (s, min(s + WINDOW, box.width()))})
    ys = sorted({y for s in starts(box.height()) for y in (s, min(s + WINDOW, box.height()))})
    area = {}
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            b = kdb.DBox(box.left + xs[i], box.bottom + ys[j], box.left + xs[i + 1], box.bottom + ys[j + 1]).to_itype(ly.dbu)
            r = kdb.Region()
            for d in ((0, 22, 20) if num == 1 else (0, 22)):
                r.insert(top.begin_shapes_rec_touching(ly.layer(num, d), b))
            r &= kdb.Region(b)
            slit = kdb.Region(top.begin_shapes_rec_touching(ly.layer(num, 24), b))
            area[i, j] = (r if slit.is_empty() else r - slit).area() * ly.dbu ** 2
    wins = []
    w, h = min(WINDOW, box.width()), min(WINDOW, box.height())
    for x in starts(box.width()):
        for y in starts(box.height()):
            a = sum(v for (i, j), v in area.items() if x - 1e-6 <= xs[i] < x + w - 1e-6 and y - 1e-6 <= ys[j] < y + h - 1e-6)
            wins.append((a / (w * h) * 100, x, y))
    return sum(area.values()) / (box.width() * box.height()) * 100, wins


def broken(lay: str, total: float, wins: list) -> list[tuple[str, str]]:
    """哪几条规则没有满足：（规则名，说明）。"""
    lo, hi, wlo, whi = limits(lay)
    a, b = min(wins), max(wins)
    wrong = (lo is not None and total < lo, hi is not None and total > hi, wlo is not None and a[0] < wlo, whi is not None and b[0] > whi)
    return [(r, f"{say} {v:g} %") for r, say, v, bad in zip(RULES[lay], SAY, (lo, hi, wlo, whi), wrong) if bad]


def density(src: Path) -> int:
    ly = kdb.Layout(True)
    ly.read(str(src))
    top = ly.top_cell()
    box = chip_box(ly, top)
    print(f"芯片 {box.width():g} × {box.height():g} µm，窗口 {WINDOW:g} × {WINDOW:g} µm")
    print("  层            整片   要在            最空的窗口   最满的窗口   要在")
    bad = 0
    for lay, num in LAYERS.items():
        lo, hi, wlo, whi = limits(lay)
        total, wins = measure(ly, top, num, box)
        no = broken(lay, total, wins)
        bad += len(no)
        rng = f"{lo:g} – {hi:g} %" if hi else f"≥ {lo:g} %"
        wr = f"{wlo:g} – {whi:g} %" if wlo else "—"
        print(f"  {lay:<10}{total:7.1f} %   {rng:<12}{min(wins)[0]:10.1f} %{max(wins)[0]:12.1f} %   {wr:<12}" + "；".join(f"错 {r}：{t}" for r, t in no))
        print(f"%OL_METRIC_F chip__density__layer:{lay.lower()} {total / 100:.4f}")
    print(f"%OL_METRIC_I klayout__density_error__count {bad}")
    print("PASS  密度都在范围里" if not bad else f"FAIL  密度有 {bad} 处超出范围")
    return 0


def selftest() -> int:
    """PDK 的考题：顶层单元的名字就是一条规则，pass 里的不该报这一条，fail 里的应当报。"""
    names = {r: lay for lay, rs in RULES.items() for r in rs if r}
    n = wrong = 0
    for kind in ("pass", "fail"):
        ly = kdb.Layout(True)
        ly.read(str(TECH / f"klayout/tech/drc/testing/testcases/unit/density/{kind}/density_{kind}.gds"))
        for top in ly.top_cells():
            if top.name not in names:
                continue
            lay = names[top.name]
            got = top.name in [r for r, _ in broken(lay, *measure(ly, top, LAYERS[lay], chip_box(ly, top)))]
            n += 1
            if got != (kind == "fail"):
                wrong += 1
                print(f"错  {top.name}：{kind} 的这一份{'报了' if got else '没有报'}")
    print(f"{'FAIL' if wrong else 'PASS'}  密度的考题 {n} 道，{wrong} 道不对")
    return bool(wrong)


# ───────────────────────────────── 填充 ─────────────────────────────────
def thin(ly: kdb.Layout, top: kdb.Cell, cell: kdb.Cell, lay: str) -> float:
    """离上限不到五个百分点，就把填充块均匀地抽掉一些，让出这五个点。返回留下几成。

    不能抽得更狠：焊盘环里画的金属本来就密，填充块大多在内核，内核会先空得不像话。"""
    hi = limits(lay)[1]
    box, li = chip_box(ly, top), ly.layer(LAYERS[lay], 22)
    if hi is None or (total := measure(ly, top, LAYERS[lay], box)[0]) <= hi - 5:
        return 1.0
    filled = kdb.Region(cell.begin_shapes_rec(li)).area() * ly.dbu ** 2 / (box.width() * box.height()) * 100
    drop = min(1.0, (total - hi + 5) / filled)
    owe = 0.0                                                   # 还欠着多少面积没有抽。块有大有小，按面积算，抽得才匀
    for c in (cell, *(ly.cell(k) for k in cell.called_cells())):
        gone = []
        for s in c.shapes(li).each():
            owe += drop * s.area()
            if owe >= s.area() / 2:
                owe -= s.area()
                gone.append(s.dup())
        for s in gone:
            c.shapes(li).erase(s)
    return 1 - drop


def sweep(ly: kdb.Layout, cell: kdb.Cell, lay: str) -> int:
    """扫掉比规则还窄的碎片，返回扫掉几块。

    Magic 有时把一块写成挨在一起的两个方块，一个 1.200 × 1.195 µm，一个 1.195 × 0.005 µm。上面抽的时候只看见方块，
    抽掉大的，剩下的那条只有 5 nm 宽，谁也做不出来。所以抽完以后把挨着的并起来，再量一遍宽度。"""
    li, least = ly.layer(LAYERS[lay], 22), round(NARROWEST[lay] / ly.dbu)

    def narrow() -> kdb.Region:
        r = kdb.Region(cell.begin_shapes_rec(li)).merged()
        return r.interacting(r.width_check(least).polygons(10))
    bad = list(narrow().each())
    for q in bad:
        gone, it = [], cell.begin_shapes_rec_overlapping(li, q.bbox())
        while not it.at_end():
            gone.append((it.cell_index(), it.shape().dup()))
            it.next()
        for c, s in gone:
            ly.cell(c).shapes(li).erase(s)
    if narrow().count():
        sys.exit(f"{lay} 的填充里还有比 {NARROWEST[lay]:g} µm 窄的碎片")
    return len(bad)


def top_up(ly: kdb.Layout, top: kdb.Cell, cell: kdb.Cell, lay: str) -> int:
    """布线密的地方，Magic 的方块放不进线和线之间：填充块最窄也要 1 µm（规则 MFil.a1），两边还要各空 0.42 µm。窗口里于是太空。
    这里把剩下的缝切成一根根短线，缝有多宽就多宽，离别的金属同样是 0.42 µm。它们比 1 µm 窄，不能算填充块，只能算画出来的金属，
    要守布线的规则：至少 0.2 µm 宽，互相隔开 0.24 µm，面积至少 0.144 µm²。返回补了几根。

    手册 5.18 节要求窗口里至少 25 %，又说低于 30 % 时细线的电阻会高一成，所以不到 30 % 的窗口都补。"""
    if lay not in ("Metal2", "Metal3", "Metal4", "Metal5"):
        return 0
    num, low, box = LAYERS[lay], limits(lay)[2], chip_box(ly, top)
    poor = [kdb.DBox(x, y, x + WINDOW, y + WINDOW).moved(box.left, box.bottom).to_itype(ly.dbu) for d, x, y in measure(ly, top, num, box)[1] if d < low + 5]
    if not poor:
        return 0
    area = kdb.Region(poor).merged() & kdb.Region(box.enlarged(-320, -320).to_itype(ly.dbu))       # 只在焊盘环里面补：IO 单元的里侧离芯片边 320 µm
    area -= kdb.Region([i.bbox() for i in top.each_inst() if i.cell.name.startswith("RM_")])       # SRAM 宏是别人画好的，不往里面放
    near, cut, gap = area.bbox().enlarged(1000, 1000), 10_000, 240                                 # 单位是 nm。多看 1 µm：边界外面的线也要躲开

    def shapes(layer: int, *types: int) -> kdb.Region:
        return sum((kdb.Region(top.begin_shapes_rec_touching(ly.layer(layer, d), near)) for d in types), kdb.Region())

    metal = shapes(num, 0, 22).merged()
    free = area - metal.sized(420) - shapes(num, 23) - shapes(160, 0)                              # 后两层标的是“这里不许填”
    free -= kdb.Region([kdb.Box(near.left, y, near.right, y + gap) for y in range(near.bottom, near.top, cut)])         # 每 10 µm 断开一次，
    free -= kdb.Region([kdb.Box(x, near.bottom, x + gap, near.top) for x in range(near.left, near.right, cut)])         # 免得一根短线挨着很远的两处
    turn = kdb.Trans(kdb.Trans.R0 if lay in ("Metal2", "Metal4") else kdb.Trans.R90)               # 缝在哪里变宽变窄，就在哪里横着切一刀。
    slabs = free.sized(-100).sized(100).transformed(turn).decompose_trapezoids_to_region(kdb.Polygon.TD_simple)         # Metal3、Metal5 的线横着走，先转过来再切
    slabs.merged_semantics = False                                                                 # 切开的两块是挨着的，不能又并回去
    lines = kdb.Region([q for q in slabs.sized(0, -gap // 2, 2).each() if q.area() >= 150_000 and min(q.bbox().width(), q.bbox().height()) >= 200])
    lines.transform(turn.inverted())
    lines -= lines.interacting(lines.space_check(gap).polygons(10))                                # 还有靠得太近的，两根都不要。斜着相对的两根，标记没有面积，先放大 10 nm
    wrong = lines.width_check(200).count() + lines.space_check(gap).count() + lines.separation_check(metal, 420).count() + lines.interacting(metal).count()
    if wrong:
        sys.exit(f"{lay} 补的短线有 {wrong} 处不合规则")
    cell.shapes(ly.layer(num, 0)).insert(lines)
    return lines.count()


def fill(src: Path, out: Path) -> int:
    work = out.resolve().parent / "fill"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    name = out.stem
    shutil.copy(src, work / f"{name}.gds")                      # 那个脚本把中间文件写在 GDS 旁边，给它单独一个目录
    t0 = time.time()
    cmd = [sys.executable, "-B", str(TECH / "magic" / "generate_fill.py"), f"{name}.gds", f"{name}_fill.gds"]
    with open(work / "magic.log", "w", encoding="utf-8") as log:
        subprocess.run(cmd, cwd=work, stdout=log, stderr=subprocess.STDOUT, check=True)
    if not (work / f"{name}_fill.gds").exists():
        sys.exit(f"没有生成填充图案，看 {work / 'magic.log'}")
    (work / f"{name}.gds").unlink()
    ly, fl = kdb.Layout(True), kdb.Layout(True)
    ly.read(str(src))
    fl.read(str(work / f"{name}_fill.gds"))
    top, cell = ly.top_cell(), ly.create_cell(f"{name}_fill")
    cell.copy_tree(fl.top_cell())
    top.insert(kdb.CellInstArray(cell, kdb.Trans()))
    for li in ly.layer_infos():                                 # Magic 用一层注释标出每块的边界，留着没有用
        if li.datatype != 22:
            for c in (cell, *(ly.cell(k) for k in cell.called_cells())):
                c.clear(ly.layer(li))
    print(f"Magic 用了 {time.time() - t0:.0f} 秒")
    for lay, num in LAYERS.items():
        keep = thin(ly, top, cell, lay)
        dust = sweep(ly, cell, lay)
        more = top_up(ly, top, cell, lay)
        n = kdb.Region(cell.begin_shapes_rec(ly.layer(num, 22))).count()
        print(f"  {lay:<10}{n:>8} 块" + (f"   填得太满，只留下 {keep:.0%}" if keep < 1 else "") + (f"   扫掉 {dust} 处太窄的碎片" if dust else "") + (f"   有的窗口太空，在线缝里补了 {more} 根短线" if more else ""))
        print(f"%OL_METRIC_I chip__fill__count__layer:{lay.lower()} {n}")
    opt = kdb.SaveLayoutOptions()
    opt.write_context_info = False
    ly.write(str(out), opt)
    print(f"一共用了 {time.time() - t0:.0f} 秒")
    return 0


# ───────────────────────────────── 通断 ─────────────────────────────────
METALS = [(8, "Metal1"), (19, ""), (10, "Metal2"), (29, ""), (30, "Metal3"), (49, ""), (50, "Metal4"), (66, ""), (67, "Metal5"), (125, ""), (126, "TopMetal1"),
          (133, ""), (134, "TopMetal2")]


def probe(ly: kdb.Layout) -> tuple[bool, str]:
    """只看金属和过孔，不看晶体管：从每个焊盘出发，沿着真实的图形走，能走到哪些别的焊盘。

    LVS 管不到这件事。它用的是 IO 单元的抽象视图，里面电源的几条金属是分开的，怎么连的不画；同名的焊盘又被当成同一根线，
    所以有一个电源焊盘根本没接上，它也看不出来。"""
    top = ly.top_cell()
    l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, top, []))
    l2n.threads = int(os.environ.get("_OPENLANE_MAX_CORES", "4"))
    layers = [l2n.make_layer(ly.layer(n, 0), f"l{n}") for n, _ in METALS]
    for a in layers:
        l2n.connect(a)
    for a, b in zip(layers, layers[1:]):
        l2n.connect(a, b)
    l2n.extract_netlist()
    group: dict[str, list[str]] = {}
    n = 0
    for s in top.shapes(ly.layer(134, 25)).each(kdb.Shapes.STexts):
        net = l2n.probe_net(layers[-1], s.text_dpos, None, None)
        group.setdefault(net.qname() if net else f"空的 {n}", []).append(s.text_string)
        n += 1
    bad = []
    for names in group.values():
        if len(set(names)) > 1:
            bad.append("短路：" + " 和 ".join(sorted(set(names))))
    where: dict[str, int] = {}
    for names in group.values():
        for x in set(names):
            where[x] = where.get(x, 0) + 1
    bad += [f"{x} 的焊盘分成了 {k} 伙，互相不通" for x, k in where.items() if k > 1]
    many = [f"{g[0]} {len(g)} 个" for g in group.values() if len(g) > 1]
    return not bad, "；".join(bad) if bad else f"{n} 个焊盘：" + "、".join(sorted(many)) + "，各自通着；其余的谁和谁都不通"


def probe_file(src: Path) -> int:
    ly = kdb.Layout(True)
    ly.read(str(src))
    ok, say = probe(ly)
    print(f"%OL_METRIC_I chip__probe_error__count {0 if ok else 1}")
    print(("PASS  " if ok else "FAIL  ") + say)
    return 0


# ───────────────────────────────── 焊盘的位置 ─────────────────────────────────
def pads(src: Path, ring: Path, out: Path) -> int:
    """封装那一章照这张表打线。不从设计文件里抄，从最后的 GDS 里量：顶层金属上的名字，落在哪个开窗里。"""
    ly = kdb.Layout(True)
    ly.read(str(src))
    top = ly.top_cell()
    box = chip_box(ly, top)
    w, h = box.width(), box.height()
    holes = [p.bbox().to_dtype(ly.dbu) for p in kdb.Region(top.begin_shapes_rec(ly.layer(9, 0))).merged().each() if p.holes() == 0]
    got = []
    for s in top.shapes(ly.layer(134, 25)).each(kdb.Shapes.STexts):
        hole = next((b for b in holes if b.contains(s.text_dpos)), None)
        if hole is None:
            sys.exit(f"{s.text_string} 的名字不在任何一个开窗里")
        x, y = hole.center().x - box.left, hole.center().y - box.bottom
        side = min((x, "west"), (y, "south"), (w - x, "east"), (h - y, "north"))[1]
        along = {"west": -y, "south": x, "east": y, "north": -x}[side]            # 从左上角开始，逆时针
        got.append((["west", "south", "east", "north"].index(side), along, s.text_string, x, y, hole))
    got.sort()
    want = list(csv.DictReader(open(ring, encoding="utf-8")))
    bad = [f"第 {k} 个是 {g[2]}，应当是 {r['net']}" for k, (g, r) in enumerate(zip(got, want), 1) if g[2] != r["net"]]
    if len(got) != len(want) or bad:
        print(f"FAIL  版图里有 {len(got)} 个焊盘，清单上 {len(want)} 个；" + "；".join(bad[:5]))
        return 1
    rows = [f"0,die,,,,{w:g},{h:g},,"]
    rows += [f"{r['n']},{r['side']},{r['pin']},{r['net']},{r['board']},{x:g},{y:g},{b.width():g},{r['cell']}" for (_, _, _, x, y, b), r in zip(got, want)]
    out.write_text("n,side,pin,net,board,x,y,open,cell\n" + "\n".join(rows) + "\n", encoding="utf-8")
    gap = min(abs(a[1] - b[1]) for a, b in zip(got, got[1:]) if a[0] == b[0])
    print(f"PASS  {len(got)} 个焊盘的次序和清单一致，开窗 {got[0][5].width():g} µm，最近的两个中心距 {gap:g} µm → {out.name}")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "fill":
        sys.exit(fill(Path(a[1]), Path(a[2])))
    if len(a) == 2 and a[0] == "density":
        sys.exit(density(Path(a[1])))
    if len(a) == 2 and a[0] == "probe":
        sys.exit(probe_file(Path(a[1])))
    if len(a) == 4 and a[0] == "pads":
        sys.exit(pads(Path(a[1]), Path(a[2]), Path(a[3])))
    if a == ["selftest"]:
        sys.exit(selftest())
    sys.exit(__doc__)
