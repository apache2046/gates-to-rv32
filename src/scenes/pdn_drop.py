"""处理器的电源网，画成一张往下沉的网：每一条带子是一行单元的电源轨道，沉得越深，那里的电压比 1.8 V 低得越多。
高低是 asic/pdn/grid.py 当场解出来的（单元的电流、电源条的位置都取自做完的版图）。1 毫伏画成 7 微米高。
81 条轨道每三条画一条，画成 12 微米宽（真的只有 0.48）；电源条画成直径 4 微米（真的 1.6 微米宽）。"""
# data: asic/pdn/grid.py
# data: asic/pdn/mesh.py
# data: asic/pdn/data/rv32_cells.csv
# data: asic/pdn/data/rv32_grid.csv
import sys
from bisect import bisect_right
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "asic" / "pdn")]
from grid import solve  # noqa: E402
from kit import Scene  # noqa: E402

UP, HALF, POINTS, FULL = 7000.0, 6.0, 25, 0.0165          # 每伏多少微米；带子的半宽；取几个点；颜色的满格，伏
TINTS = ["#d6e7fb", "#b2d1f7", "#86b8f2", "#5b9dec", "#357fdc", "#1d5fb8", "#123f80"]
s = Scene(azim=-33, elev=27, margin=0.07, size=(1080, 720))


def at(xs, vs, x):
    k = min(max(bisect_right(xs, x) - 1, 0), len(xs) - 2)
    return vs[k] + (vs[k + 1] - vs[k]) * (x - xs[k]) / (xs[k + 1] - xs[k])


def sheet(entries, until, **how):
    """一种供电方案：轨道、两层电源条、入口。返回沉得最深的一点和它低了多少伏，以及两层电源条各处的高低。"""
    g, m, v = solve("VPWR", entries, **how)
    rail, m4, m5 = {}, {}, {}
    for k, u in v.items():
        {"m1": rail, "m4": m4, "m5": m5}[k[0]].setdefault(k[1], []).append((k[2], u - 1.8))
    x0, y0, x1, y1 = g.core
    parts, low = [([], []) for _ in TINTS], (0.0, None)
    for n, (y, row) in enumerate(sorted(rail.items())):
        row.sort()
        xs, vs = [p[0] for p in row], [p[1] for p in row]
        zs = [at(xs, vs, x0 + (x1 - x0) * k / (POINTS - 1)) for k in range(POINTS)]
        low = min([low] + [(u, (x, y)) for x, u in row])
        if n % 3 != 1:                                    # 每三条画中间那一条
            continue
        for k in range(POINTS - 1):
            verts, faces = parts[min(len(TINTS) - 1, int(-(zs[k] + zs[k + 1]) / 2 / FULL * len(TINTS)))]
            c, a, b = len(verts), x0 + (x1 - x0) * k / (POINTS - 1), x0 + (x1 - x0) * (k + 1) / (POINTS - 1)
            verts += [(a, y - HALF, zs[k] * UP), (b, y - HALF, zs[k + 1] * UP), (b, y + HALF, zs[k + 1] * UP), (a, y + HALF, zs[k] * UP)]
            faces.append((c, c + 1, c + 2, c + 3))
    with s.group("rails", "第 1 层的轨道"):
        for (verts, faces), tint in zip(parts, TINTS):
            if faces:
                s.mesh("met1", verts, faces, tint=tint, until=until)
    with s.group("m4", "第 4 层的电源条", lift=(0, 0, 40)):
        for x, row in m4.items():
            row.sort()
            pts = row[::6] + ([row[-1]] if row[::6][-1] != row[-1] else [])
            s.tube("met4", [(x, y, u * UP + 2.8) for y, u in pts], 2.0, until=until, sides=3, smooth=False)
    with s.group("m5", "第 5 层的电源条", lift=(0, 0, 80)):
        for y, row in m5.items():
            row.sort()
            s.tube("met5", [(x, y, u * UP + 6.4) for x, u in row], 2.0, until=until, sides=3, smooth=False)
    with s.group("pads", "电源入口", lift=(0, 0, 80)):
        for k in m.v0:
            s.cyl("copper", (k[2], k[1]), 5.5, 0, 26, until=until, segments=32)
    return low, m4, m5


with s.group("frame", "1.8 V 的高度"):
    x0, y0, x1, y1 = 5.5, 10.9, 443.4, 448.8
    for a, b in (((x0 - 4, y0 - 5), (x1 + 4, y0 - 3)), ((x0 - 4, y1 + 3), (x1 + 4, y1 + 5)), ((x0 - 6, y0 - 5), (x0 - 4, y1 + 5)), ((x1 + 4, y0 - 5), (x1 + 6, y1 + 5))):
        s.box("grey", (*a, -1), (*b, 1), bevel=0)

edge = [(x, y) for x in (0, 1) for y in (0.038, 0.388, 0.738)]
PLANS = [("一个入口，在左下角", "整张网往右上角一路沉下去，最远的单元低了 {:.1f} 毫伏。", "corner", {}), ("左右各一个入口", "中间那根横条两头都有电，沉得最深的地方挪到了最上面一行，低 {:.1f} 毫伏。", [(0, 0.5), (1, 0.5)], {}),
         ("三根横条，两头都接", "六个入口，最深的地方只低 {:.1f} 毫伏。", edge, {}), ("电源条再加密一倍", "竖条和横条各六根，最深 {:.2f} 毫伏，网几乎是平的。代价是更多走线的轨道。", [(x, 0.038 + 0.175 * k) for x in (0, 1) for k in range(6)], {"pitch": 0.5})]
for n, (title, note, entries, how) in enumerate(PLANS, 1):
    s.step(title, "")
    (u, (x, y)), m4, m5 = sheet(entries, n if n < len(PLANS) else None, **how)
    s.steps[-1]["note"] = note.format(-u * 1e3)
    s.label("最远的单元", (x, y, u * UP), sub=f"低 {-u * 1e3:.{2 if n == 4 else 1}f} mV", side="L" if x < 200 else "R", steps=(n, n))
    if n == 1:
        s.dim(f"{-u * 1e3:.1f} mV", (x1 + 5, y1 + 4, 0), (x1 + 5, y1 + 4, u * UP), steps=(1, 1))
    if n == 2:
        y5, row = min(m5.items())
        s.label("第 5 层的电源条", (110, y5, at([p[0] for p in row], [p[1] for p in row], 110) * UP + 6), side="B", steps=(2, 2))
        x4, row = max(m4.items())
        s.label("第 4 层的电源条", (x4, 420, at([p[0] for p in row], [p[1] for p in row], 420) * UP + 3), side="R", steps=(2, 2))
s.label("电源入口", (x0, 10.9 + 0.039 * 438, 26), sub="这里正好是 1.8 V", side="L", steps=(1, 1))
s.label("电源入口", (x0, 180.7, 26), side="L", steps=(2, 2))
s.label("电源入口", (x0, 27.5, 26), sub="左右各三个", side="L", steps=(3, 3))
s.label("第 1 层的轨道", (443, 150, -8), sub="每三条画一条", side="R", steps=(3, 3))
s.label("每层六根", (120, 27.5, 5), side="B", steps=(4, 4))
s.label("1.8 V 的高度", (x0 - 4, y1, 1), side="T", steps=(1, 4))
s.done()
