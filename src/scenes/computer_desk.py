"""整台小电脑摆在桌上：G1 的板子、一台 8 英寸的 VGA 显示器、一把 PS/2 键盘、三根电缆。单位是毫米，都按真实的大小。
屏幕上的画面是仿真录下来的那一张（computer/rec/linux2.png，640 × 480，Linux 的登录提示），一个点也没有改，只把相邻的同色点并成长方形。
板子和上面的器件来自 pcb/g1/out：外壳的长宽取自封装，高度是这种封装通常的值。显示器、键盘和插头是照常见的样子画的，不是哪一种具体的产品。"""
# data: computer/rec/linux2.png
# data: pcb/g1/out/bodies.json
# data: pcb/g1/out/board.json
# data: pcb/g1/out/routes.json
# data: pcb/g1/out/layers/F_Silkscreen.svg
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import bpy
import numpy as np
from kit import Scene

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "pcb/g1/out"
SVG = "{http://www.w3.org/2000/svg}"
board, routes, bodies = (json.loads((OUT / f"{n}.json").read_text(encoding="utf-8")) for n in ("board", "routes", "bodies"))
W, H = board["size"]
BEIGE, CREAM, STONE = "#d9d2c1", "#efe9da", "#b7ae9b"                      # 老电脑外壳的颜色：放在亮的、暗的底上都看得清
BX, BY, TOP = 62.0, 40.0, 9.6                                            # 板子的左前角在哪里；板面多高（立在 8 mm 的铜柱上）

s = Scene(azim=-28, elev=31, size=(1500, 1130), margin=0.03, exposure=0.12)


def rounded(x0, y0, x1, y1, r, n=6):
    out = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        out += [(cx + r * math.cos(math.radians(a0 + 90 * k / n)), cy + r * math.sin(math.radians(a0 + 90 * k / n))) for k in range(n + 1)]
    return out


def on_board(x, y, z=0.0):
    """板上的坐标（KiCad 的，y 朝下）→ 桌上的坐标"""
    return BX + x, BY + H - y, TOP + z


def part(solids):
    """bodies.json 里的一个器件，办法和 g1_board.py 一样，多了一个平移。"""
    for kind, mat, tint, *v in solids:
        look = {"tint": tint or None}
        if kind == "box":
            x0, y0, z0, x1, y1, z1 = v
            s.box(mat, on_board(x0, y1, z0), on_board(x1, y0, z1), bevel=min(0.12, 0.06 * min(x1 - x0, y1 - y0, z1 - z0)), **look)
        elif kind == "cyl":
            x, y, r, z0, z1 = v
            s.cyl(mat, on_board(x, y)[:2], r, TOP + z0, TOP + z1, segments=20, bevel=0, **look)
        else:
            axis, c, z, r, a, b = v
            if axis == "y":
                s.cyl(mat, (BX + c, TOP + z), r, BY + H - b, BY + H - a, axis="y", segments=28, bevel=0, **look)
            else:
                s.cyl(mat, (BY + H - c, TOP + z), r, BX + a, BX + b, axis="x", segments=28, bevel=0, **look)


def strips(lines, z):
    vs, fs = [], []
    for w, (x0, y0), (x1, y1) in lines:
        d = math.dist((x0, y0), (x1, y1))
        if d:
            ux, uy, n = (x1 - x0) / d * w / 2, (y1 - y0) / d * w / 2, len(vs)
            vs += [on_board(x, y, z) for x, y in ((x0 - ux - uy, y0 - uy + ux), (x1 + ux - uy, y1 + uy + ux), (x1 + ux + uy, y1 + uy - ux), (x0 - ux + uy, y0 - uy - ux))]
            fs.append((n, n + 1, n + 2, n + 3))
    return vs, fs


def picture(path):
    """截图 → {颜色: [长方形 (x0, y0, x1, y1)]}，单位是点，y 朝下。最多的那种颜色是底，不画。"""
    im = bpy.data.images.load(str(path))
    w, h = im.size
    px = np.round(np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3] * 255).astype(int)
    bpy.data.images.remove(im)
    code = px[:, :, 0] << 16 | px[:, :, 1] << 8 | px[:, :, 2]
    kinds, count = np.unique(code, return_counts=True)
    ground, out, live = int(kinds[count.argmax()]), {}, {}
    for y in range(h + 1):
        runs = set()
        if y < h:
            row = code[y]
            cuts = [0, *(np.flatnonzero(np.diff(row)) + 1).tolist(), w]
            runs = {(a, b, int(row[a])) for a, b in zip(cuts, cuts[1:]) if row[a] != ground}
        for k in [k for k in live if k not in runs]:
            out.setdefault(k[2], []).append((k[0], live.pop(k), k[1], y))
        for k in runs:
            live.setdefault(k, y)
    return w, h, out


s.step("整台电脑", "一块板、一台 VGA 显示器、一把 PS/2 键盘。USB 线送来 5 V，也是控制台")

# ───────────────────────── 显示器 ─────────────────────────
MX, MY, MZ, MW, MD, MH = -150.0, 98.0, 30.0, 200.0, 20.0, 160.0          # 外壳的左、前、下，宽、厚、高
SW, SH = 163.2, 122.4                                                    # 画面：8 英寸，4:3
SX, SZ = MX + (MW - SW) / 2, MZ + 21.0
with s.group("screen", "显示器", lift=70):
    with s.cutaway((SX - 1.2, MY - 5, SZ - 1.2), (SX + SW + 1.2, MY + 3.2, SZ + SH + 1.2)):
        s.box("whiteplastic", (MX, MY, MZ), (MX + MW, MY + MD, MZ + MH), bevel=2.2, tint=BEIGE)
    s.box("whiteplastic", (MX + 22, MY + MD - 1, MZ + 18), (MX + MW - 22, MY + MD + 16, MZ + MH - 22), bevel=4, tint=STONE)
    s.box("whiteplastic", (MX + MW / 2 - 19, MY + 6, 5), (MX + MW / 2 + 19, MY + 17, MZ + 26), bevel=2, tint=STONE)
    s.cyl("whiteplastic", (MX + MW / 2, MY + 4), 54, 0, 6, segments=72, bevel=1.6, tint=BEIGE)
    s.box("dark", (SX - 1.2, MY + 3.0, SZ - 1.2), (SX + SW + 1.2, MY + 3.4, SZ + SH + 1.2), bevel=0, tint="#07090c")
    s.box("green", (MX + MW - 21, MY - 0.5, MZ + 9), (MX + MW - 15, MY + 1, MZ + 11), bevel=0.3, tint="#39d67c")
    w, h, colors = picture(ROOT / "computer/rec/linux2.png")
    u, v = SW / w, SH / h
    for rgb, rects in colors.items():
        lit = "#" + "".join(f"{min(255, round(c * 1.38)):02x}" for c in (rgb >> 16, rgb >> 8 & 255, rgb & 255))      # 屏幕自己会发光，这里只能把颜色调亮一些
        s.boxes("white", [(SX + x0 * u, MY + 2.75, SZ + (h - y1) * v, SX + x1 * u, MY + 3.0, SZ + (h - y0) * v) for x0, y0, x1, y1 in rects], bevel=0, tint=lit)
    s.label("显示器", (MX + 34, MY, MZ + MH - 7), sub="仿真录下来的画面", side="L", steps=(1, 1))

# ───────────────────────── 板子 ─────────────────────────
with s.group("board", "板子", lift=34):
    s.prism("mask", rounded(BX, BY, BX + W, BY + H, 2), TOP - 1.6, TOP, bevel=0)
    s.mesh("mask", *strips([(t["width"], t["a"], t["b"]) for t in routes["tracks"] if t["side"] == "F"], 0.03), tint="#1f8d60")
    ink = []
    for g in ET.parse(OUT / "layers/F_Silkscreen.svg").getroot().iter(f"{SVG}g"):
        if g.get("class") == "stroked-text" and (g.findtext(f"{SVG}desc") or "") in {"USB", "VGA", "KEYBOARD", "EXT", "SOUND", "SD CARD", "UP", "DOWN", "LEFT", "RIGHT", "A", "RESET", "G1", "REV 1"}:
            for p in g.iter(f"{SVG}path"):
                n = [float(q) for q in p.get("d").replace("M", " ").replace("L", " ").split()]
                ink += [(0.2, (a, b), (c, d)) for a, b, c, d in zip(n[0::2], n[1::2], n[2::2], n[3::2])]
    s.mesh("silk", *strips(ink, 0.05))
    for q in board["holes"]:
        if not q["plated"] and q["drill"] > 2.5:                            # 四只铜柱
            x, y, _ = on_board(*q["at"])
            s.cyl("gold", (x, y), 2.7, 0, TOP - 1.6, segments=6, bevel=0)
            s.cyl("steel", (x, y), 2.6, TOP, TOP + 1.7, segments=28, bevel=0.3)
    for p in bodies:
        part(p["solids"])
    s.box("blackplastic", on_board(56.7, 73.4, 0.35), on_board(67.7, 60, 1.05), bevel=0.15, tint="#30343b")        # 插着的 microSD 卡

# ───────────────────────── 键盘：15 个键宽，6 排，键距 19 mm ─────────────────────────
KX, KY, P = -150.0, -128.0, 19.0
ROWS = [[1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1], [1] * 13 + [2], [1.5] + [1] * 12 + [1.5], [1.75] + [1] * 11 + [2.25], [2.25] + [1] * 10 + [1.75, 1], [1.25, 1.25, 1.25, 6.25, 1, 1, 1, 1, 1]]
with s.group("keyboard", "键盘", lift=0):
    s.prism("whiteplastic", rounded(KX, KY, KX + 15 * P + 12, KY + 6 * P + 14, 5), 0, 11.5, bevel=1.6, tint=BEIGE)
    light, dark = [], []
    for r, row in enumerate(ROWS):
        x, y = KX + 6, KY + 7 + (5 - r) * P
        for k, wide in enumerate(row):
            special = wide != 1 and wide != 6.25 or r == 0 and k in (0, 5, 6, 7, 8, 13, 14) or r == 5 and k > 3 or r == 4 and k == len(row) - 1
            z = 18.6 + (0.9 if r == 0 else 0.4 * abs(r - 3))                 # 每一排高一点点，按上去顺手
            (dark if special else light).append((x + 1, y + 1.2, 10, x + wide * P - 1, y + P - 0.8, z))
            x += wide * P
    s.boxes("whiteplastic", light, bevel=1.1, tint=CREAM)
    s.boxes("whiteplastic", dark, bevel=1.1, tint=STONE)
    s.label("键盘", (KX + 40, KY + 3, 11.5), sub="PS/2，一个字节 11 位", side="L", steps=(1, 1))

# ───────────────────────── 电缆 ─────────────────────────
back = BY + H
with s.group("wires", "电缆", lift=(0, 40, 0)):
    x, z = BX + 43.3, TOP + 6.2
    s.box("blackplastic", (x - 16.5, back + 6.8, z - 6), (x + 16.5, back + 34, z + 6), bevel=2, tint="#2b62c9")                              # VGA 插头，蓝的
    s.cyl("blackplastic", (x, z), 3.8, back + 33, back + 45, axis="y", segments=24, bevel=0.6, tint="#23262b")
    s.tube("whiteplastic", [(x, back + 44, z), (x, back + 60, z), (x - 14, back + 78, 8), (x - 60, back + 82, 4), (x - 110, back + 60, 6), (MX + 100, MY + MD + 26, 40), (MX + 100, MY + MD + 14, 62)], 3.2, tint="#565e69")
    x, z = BX + 68.8, TOP + 6.6
    s.cyl("blackplastic", (x, z), 6.6, back + 0.5, back + 21, axis="y", segments=36, bevel=1, tint="#7a52b8")                                # 键盘的插头，紫的
    s.cyl("blackplastic", (x, z), 3.4, back + 20, back + 30, axis="y", segments=24, bevel=0.6, tint="#5c3d8c")
    s.tube("whiteplastic", [(x, back + 29, z), (x, back + 44, z), (x + 14, back + 58, 6), (x + 38, back + 44, 3), (x + 41, back - 20, 3), (x + 40, BY + 6, 3), (x + 22, 14, 4), (x - 24, 14, 5), (x - 34, 4, 7), (x - 34, -2, 7)], 2.4, tint="#8d8778")
    y, z = back - 27, TOP + 1.75
    s.box("whiteplastic", (BX - 24, y - 5.8, z - 3), (BX - 1.2, y + 5.8, z + 3), bevel=1.4, tint="#e9ebee")                                    # USB-C
    s.box("steel", (BX - 1.4, y - 4.2, z - 1.2), (BX + 2, y + 4.2, z + 1.2), bevel=0.8)
    s.tube("whiteplastic", [(BX - 23, y, z), (BX - 38, y, z), (BX - 58, y + 4, 5), (BX - 68, y + 40, 3), (BX - 66, y + 74, 3), (BX - 92, y + 96, 3), (BX - 128, y + 96, 5)], 1.9, tint="#cfd3d9")
    s.box("whiteplastic", (BX - 152, y + 89, 1), (BX - 127, y + 103, 9), bevel=1.4, tint="#e9ebee")                                            # 另一头是 USB-A，插电脑或者充电器
    s.box("steel", (BX - 165, y + 90, 2.8), (BX - 151, y + 102, 7.3), bevel=0.4)

with s.group("board"):
    s.label("小电脑 G1", on_board(84, 66), sub="90 × 70 毫米", side="R", steps=(1, 1))
with s.group("wires"):
    s.label("键盘的插头", (BX + 68.8, back + 12, TOP + 13), sub="紫色的 PS/2", side="R", steps=(1, 1))
    s.label("VGA 电缆", (BX + 43.3, back + 24, TOP + 12), sub="蓝色的插头", side="T", steps=(1, 1))

# ───────────────────────── 凑近看 ─────────────────────────
s.step("屏幕", "放大。芯片只送出 8 根线：红、绿、蓝各两位，加上行、场两个同步；屏幕上的每一个点都是从这 8 根线上收下来的", near=((SX - 6, MY, SZ - 6), (SX + SW + 6, MY, SZ + SH + 6)))
with s.group("screen"):
    s.label("内核在说话", (SX + 100, MY + 2.7, SZ + SH - 55), sub="每行前面是开机以后的秒数", side="R", steps=(2, 2))
    s.label("登录提示", (SX + 24, MY + 2.7, SZ + 12), sub="在键盘上敲 root", side="L", steps=(2, 2))
    s.label("黑边", (SX + 60, MY + 2.7, SZ + SH - 4), sub="上下各空 40 条线", side="L", steps=(2, 2))

few = sum(p["kind"] in ("res", "cap", "bead") for p in bodies)
s.step("板子上的九样东西", f"放大。旁边还有 {few} 个电阻、电容、磁珠和两只稳压器，都是伺候这九样东西的", near=((BX - 6, BY - 4, 0), (BX + W + 4, BY + H + 16, TOP + 13)))
one = {p["ref"]: p["at"] for p in board["parts"]}
with s.group("board"):
    for text, sub, ref, dx, dy, z, side in (
            ("芯片", "FPGA，或者自己的", "U1", 0, 0, 0.9, "R"), ("flash，16 MB", "程序住在这里", "U2", -1, 0, 1.9, "L"), ("PSRAM，8 MB", "Linux 的内存", "U3", 1.5, 0.5, 1.5, "R"),
            ("USB 桥", "控制台和烧写", "U4", 0, 0, 1.4, "L"), ("显示器", "15 根针的 VGA", "J2", -6, -1, 12.3, "L"), ("键盘", "PS/2", "J3", 1, 1, 13, "R"),
            ("存储卡", "microSD", "J4", 0, 7, 1.0, "B"), ("六个键", "方向、A、复位", "SW2", 0, 0, 1.6, "L"), ("三色灯", "", "D1", 0, 0, 1.6, "R")):
        s.label(text, on_board(one[ref][0] + dx, one[ref][1] + dy, z), sub=sub, side=side, steps=(3, 3))
s.done()
