"""小电脑 G1 的整块板，90 × 70 mm：焊好的样子，工厂送来的光板，再一层一层揭开，看四层铜。
铜、焊盘、孔来自送去工厂的 Gerber 和钻孔文件（pcb/g1/out/fab）；器件是 pcb/g1/bodies.py 做的简单形状：外壳的长宽取自封装，高度是这种封装通常的值，插座只求认得出。
没有按真实画的地方：铜画成 0.1 mm 厚（真的是 0.035 和 0.015）；电源层的三块铜涂成三种颜色，好分清是哪一种电；丝印只画了大字，没有画位号；光板上绿油下面只画了走线，没有画铺地。"""
# data: src/scenes/_pcb.py
# data: pcb/g1/out/bodies.json
# data: pcb/g1/out/board.json
# data: pcb/g1/out/routes.json
# data: pcb/g1/out/layers/F_Silkscreen.svg
# data: pcb/g1/out/fab/g1-F_Cu.gtl
# data: pcb/g1/out/fab/g1-In1_Cu.g1
# data: pcb/g1/out/fab/g1-In2_Cu.g2
# data: pcb/g1/out/fab/g1-B_Cu.gbl
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import _pcb as P
from kit import Scene

OUT = Path(__file__).resolve().parents[2] / "pcb/g1/out"
SVG = "{http://www.w3.org/2000/svg}"
board, routes, bodies = (json.loads((OUT / f"{n}.json").read_text(encoding="utf-8")) for n in ("board", "routes", "bodies"))
W, H = board["size"]
TOP = 1.6                                                              # 板面的高度，板子放在地上
WORDS = {"USB", "VGA", "KEYBOARD", "EXT", "SOUND", "SD CARD", "PROG", "JTAG", "UP", "DOWN", "LEFT", "RIGHT", "A", "RESET", "G1", "REV 1", "POWER", "DONE"}

s = Scene(azim=-28, elev=38, size=(1080, 760), margin=0.03, exposure=0.1)


def circle(x, y, r, n):
    return [(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def rim(r=2.0, n=5):
    """板子的外形：圆角矩形。"""
    out = []
    for cx, cy, a0 in ((W - r, r, -90), (W - r, H - r, 0), (r, H - r, 90), (r, r, 180)):
        out += [(cx + r * math.cos(math.radians(a0 + 90 * k / n)), cy + r * math.sin(math.radians(a0 + 90 * k / n))) for k in range(n + 1)]
    return out


def strips(lines, z):
    """很多有宽度的线，每段一个四边形：[(宽, (x0, y0), (x1, y1)), …]，坐标 y 朝下。"""
    vs, fs = [], []
    for w, (x0, y0), (x1, y1) in lines:
        d = math.dist((x0, y0), (x1, y1))
        if not d:
            continue
        ux, uy, n = (x1 - x0) / d * w / 2, (y1 - y0) / d * w / 2, len(vs)
        vs += [(x, H - y, z) for x, y in ((x0 - ux - uy, y0 - uy + ux), (x1 + ux - uy, y1 + uy + ux), (x1 + ux + uy, y1 + uy - ux), (x0 - ux + uy, y0 - uy - ux))]
        fs.append((n, n + 1, n + 2, n + 3))
    return vs, fs


def part(solids):
    """bodies.json 里的一个器件：y 翻成朝上，放到板面上。"""
    for kind, mat, tint, *v in solids:
        look = {"tint": tint or None, "until": 1}
        if kind == "box":
            x0, y0, z0, x1, y1, z1 = v
            s.box(mat, (x0, H - y1, TOP + z0), (x1, H - y0, TOP + z1), bevel=min(0.12, 0.06 * min(x1 - x0, y1 - y0, z1 - z0)), **look)
        elif kind == "cyl":
            x, y, r, z0, z1 = v
            s.cyl(mat, (x, H - y), r, TOP + z0, TOP + z1, segments=24, bevel=0, **look)
        else:
            axis, c, z, r, a, b = v
            if axis == "y":
                s.cyl(mat, (c, TOP + z), r, H - b, H - a, axis="y", segments=32, bevel=0, **look)
            else:
                s.cyl(mat, (H - c, TOP + z), r, a, b, axis="x", segments=32, bevel=0, **look)


def slot(m):
    """USB 插座的长孔（G85：从一点铣到另一点）换成一串圆孔，读钻孔文件的程序只认得圆的。"""
    x0, y0, x1, y1 = map(float, m.groups())
    return "\n".join(f"X{x0 + (x1 - x0) * k / 6:.3f}Y{y0 + (y1 - y0) * k / 6:.3f}" for k in range(7))


round_only = P.files.drill.read
P.files.drill.read = lambda text: round_only(re.sub(r"X([-\d.]+)Y([-\d.]+)G85X([-\d.]+)Y([-\d.]+)", slot, text))
art = P.files.Files(res=20, folder=OUT / "fab")
bare = [q for q in board["holes"] if not q["plated"]]                  # 没有铜的孔：螺丝孔、定位孔
big = [circle(q["at"][0], H - q["at"][1], q["drill"] / 2, 20) for q in bare if q["drill"] > 2.5]


def layer(name):
    b = art.layer(name)
    for q in bare:
        b.fill(P.files.circle(q["at"][0], H - q["at"][1], q["drill"] + 0.05), False)
    return b


one = {p["ref"]: p["at"] for p in board["parts"]}


def at(ref, dx=0.0, dy=0.0, z=0.0):
    x, y = one[ref]
    return x + dx, H - y - dy, TOP + z


# ── 全部东西一开始就在，藏在焊好的板里；后面每一步只拿走一样（until：留到第几步）。
#    说明文字写在它指着的那一组里，拆开的时候才会跟着走 ──
s.step("焊好的板", "90 × 70 毫米，133 个器件，全在正面。插座都在边上，口朝外")
SMALL = {"cap", "res", "bead", "led", "fuse", "rgb"}
CHIPS = {"chip", "flat", "can"}
for gid, title, lift, mine in (("sockets", "插座和按键", 48, lambda k: k not in SMALL | CHIPS), ("chips", "芯片", 43, CHIPS.__contains__), ("small", "电阻、电容、灯", 38, SMALL.__contains__)):
    with s.group(gid, title, lift=lift):
        for p in bodies:
            if mine(p["kind"]):
                part(p["solids"])

with s.group("oil", "绿油、焊盘、丝印", lift=32):
    s.prism("mold", rim(), TOP - 0.03, TOP, holes=big, bevel=0, until=2, tint="#0e6b45")
    s.mesh("mold", *strips([(t["width"], t["a"], t["b"]) for t in routes["tracks"] if t["side"] == "F"], TOP + 0.006), tint="#1f8d60", until=2)
    P.plate(s, "enig", P.trace(layer("SolderMask,Top"), 0.2, 0, 0, 0.05), TOP, TOP + 0.012, sides=99, until=2)
    s.mesh("dark", *strips([(q["drill"] * 0.8, (q["at"][0] - q["drill"] * 0.1, q["at"][1]), (q["at"][0] + q["drill"] * 0.1, q["at"][1]))
                            for q in board["holes"] if q["plated"]], TOP + 0.02), until=2)
    ink = []
    for g in ET.parse(OUT / "layers/F_Silkscreen.svg").getroot().iter(f"{SVG}g"):
        if g.get("class") == "stroked-text" and (g.findtext(f"{SVG}desc") or "") in WORDS:
            for p in g.iter(f"{SVG}path"):
                n = [float(v) for v in p.get("d").replace("M", " ").replace("L", " ").split()]
                ink += [(0.17, (a, b), (c, d)) for a, b, c, d in zip(n[0::2], n[1::2], n[2::2], n[3::2])]
    s.mesh("silk", *strips(ink, TOP + 0.02), until=2)

L1, L2, L3, L4 = art.copper()
DEEP = [TOP - 0.05, TOP - 0.28, TOP - 1.36, 0.1]                      # 每层铜的上表面有多高


def insulation(gid, title, k, lift, mat):
    """第 k 层铜底下的绝缘。"""
    with s.group(gid, title, lift=lift):
        s.prism(mat, rim(), DEEP[k + 1], DEEP[k] - 0.1, holes=big, bevel=0, until=3 + k)


def holding(ref):
    """电源层上，这个器件底下的那一块：装得下它的几块里最小的。"""
    x, y, _ = at(ref)
    return lambda polys: [min((q for q in polys if P.size(q[0]) > 60 and P.inside(x, y, q[0])), key=lambda q: P.size(q[0]))]


def largest(polys):
    return [max(polys, key=lambda q: P.size(q[0]))]


def copper(gid, title, name, k, lift, tol, colors=((None, lambda polys: polys),)):
    with s.group(gid, title, lift=lift):
        polys = P.trace(art.drilled(layer(name)), tol, 0, 0, 0.3)
        for tint, pick in colors:
            P.plate(s, "mold", pick(polys), DEEP[k] - 0.1, DEEP[k], sides=99, tint=tint or "#c87443", until=3 + k)


copper("cu1", "第 1 层铜：信号", L1, 0, 27, 0.2)
insulation("pp1", "上面的绝缘", 0, 23, "prepreg")
copper("cu2", "第 2 层铜：地", L2, 1, 18, 0.16)
insulation("core", "芯板", 1, 14, "laminate")
copper("cu3", "第 3 层铜：电源", L3, 2, 9, 0.16, ((None, largest), ("#3f7fd0", holding("U1")), ("#d9a032", holding("U4"))))
insulation("pp2", "下面的绝缘", 2, 5, "prepreg")
with s.group("cu4", "第 4 层铜：信号"):
    s.prism("mold", rim(), -0.05, 0.0, holes=big, bevel=0, tint="#0e6b45")
copper("cu4", "第 4 层铜：信号", L4, 3, 0, 0.2)

with s.group("sockets"):
    s.label("USB", at("J1", -2, 0, 3.2), sub="电、控制台、烧写", side="L", steps=(1, 1))
    s.label("显示器", at("J2", 4, -3, 11.6), sub="VGA 插座", side="T", steps=(1, 1))
    s.label("键盘", at("J3", 1.3, -3, 13), sub="PS/2 插座", side="R", steps=(1, 1))
    s.label("存储卡", at("J4", 0, 8, 0.9), side="R", steps=(1, 1))
    s.label("方向键", at("SW2", 0, 0, 1.5), side="L", steps=(1, 1))
with s.group("chips"):
    s.label("稳压器", at("U5", 0, 0, 0.8), sub="5 V 变 1.2 V 和 3.3 V", side="L", steps=(1, 1))
    s.label("USB 桥", at("U4", 0, 0, 1.4), sub="FT2232HL", side="L", steps=(1, 1))
    s.label("FPGA", at("U1", 0, 0, 0.9), sub="或者自己的芯片", side="R", steps=(1, 1))
    s.label("flash 和 PSRAM", at("U3", 1, 0, 1.5), sub="挨着芯片，线短", side="R", steps=(1, 1))

s.step("光板", "工厂送来时就是这样：绿油盖住走线，只露出镀了金的焊盘")
with s.group("oil"):
    s.label("焊盘", at("U4", -5.6, 2), sub="铜上镀了金", side="L", steps=(2, 2))
    s.label("走线", at("R25", 1.6, 9), sub="在绿油下面", side="R", steps=(2, 2))
    s.label("芯片的散热焊盘", at("U1"), sub="九个过孔通到地", side="R", steps=(2, 2))
    s.label("测试点", at("TP10"), sub="给表笔用", side="L", steps=(2, 2))
    s.label("螺丝孔", at("H4", 0, 1.6), sub="3.2 mm", side="R", steps=(2, 2))

s.step("揭掉绿油：正面的铜", "器件和大部分信号在这一层。空着的地方也不浪费，铺满了接地的铜")
with s.group("cu1"):
    s.label("USB 的一对", at("U10", 4.4, 0), sub="一样长，并排走", side="L", steps=(3, 3))
    s.label("5 V", (30, H - 10.4, TOP), sub="0.5 mm 宽", side="L", steps=(3, 3))
    s.label("颜色线", at("R25", 1.6, 9), sub="0.15 mm 宽", side="R", steps=(3, 3))
    s.label("铺地", (80, 8, TOP), side="R", steps=(3, 3))

s.step("第 2 层：整片的地", "信号的电流从上面的线走过去，从这一层走回来，所以中间不许有缝。圆圈是别的线穿过去的地方")
with s.group("cu2"):
    s.label("地", (12, 8, DEEP[1]), sub="在正面的铜下面 0.21 mm", side="L", steps=(4, 4))
    s.label("不许碰的孔", at("J6", 0, 2.5, DEEP[1] - TOP), sub="四周挖掉一圈铜", side="R", steps=(4, 4))

s.step("第 3 层：电源", "大部分是 3.3 V。挖出两块岛：芯片的 1.2 V，和 USB 桥自己的 3.3 V，它要比别人先有电")
with s.group("cu3"):
    s.label("3.3 V", (12, 8, DEEP[2]), sub="开关后面的，大家用", side="L", steps=(5, 5))
    s.label("1.2 V", at("U1", 0, 1, DEEP[2] - TOP), sub="芯片的内核", side="R", steps=(5, 5))
    s.label("另一路 3.3 V", at("U4", 0, 0, DEEP[2] - TOP), sub="USB 桥，先来电", side="L", steps=(5, 5))

s.step("第 4 层：反面的铜", "正面交叉不开的线，从过孔下来，在这里走一段。空处也铺了地")
with s.group("cu4"):
    s.label("5 V", (52, H - 10.4, DEEP[3]), sub="从颜色线底下穿过", side="T", steps=(6, 6))
    s.label("1.2 V", (36.4, H - 22, DEEP[3]), sub="去芯片", side="L", steps=(6, 6))
    s.label("过孔", (43, 24, DEEP[3]), sub=f"一共 {len(routes['vias'])} 个", side="R", steps=(6, 6))
s.done()
