"""整台电脑的板（pcb/g1）布好以后的样子，把正反两面拉开。线、焊盘、过孔、两座岛都是真的位置，来自 pcb/g1/out 里的 board.json 和 routes.json。
夸大的地方：正反两面的铜其实只隔 1.6 mm，这里拉开到 22 mm；线画宽了一半，不然太细看不清；接地和接电源的过孔本来也打穿整块板，这里只画到接上的那一层。
第一步的板躺在桌上，厚度是真的；从第二步起，正面的铜升上去。
红色的那根线由程序挑：只连两块焊盘、正反面来回换得最多的信号。"""
# data: src/scenes/_layout.py
# data: pcb/g1/out/board.json
# data: pcb/g1/out/routes.json
# data: pcb/g1/g1.py
import math
import re

import _layout as L
from kit import Scene

b = L.Board("g1")
TOP, GND, PWR, BOT = 11.0, 3.6, -3.6, -11.0
COPPER, PAD, BACK, VIA = "#c8693a", "#e9c06a", "#3a74df", "#d9a21f"
s = Scene(azim=-26, elev=39, size=(1040, 826), margin=0.04)
W, H = b.w, b.h
text = (L.ROOT / "pcb/g1/g1.py").read_text(encoding="utf-8")
islands = [eval(re.search(rf"^{n} = (\[.*?\])\n", text, re.M | re.S)[1]) for n in ("CORE", "BRIDGE")]      # 两座岛的顶点，写在板子的描述里

pins = {}
for p in b.b["pads"]:
    pins.setdefault(p["net"], set()).add((p["ref"], p["pad"], *b.up(p["at"])))
inner = {"GND": GND, "+3V3": PWR, "+1V2": PWR, "+3V3_IN": PWR}          # 在内层有铜的网络，和那片铜的高度
power = {*inner, "+5V", "/VBUS"}


def far(n):
    return sum(math.dist(p, q) for sd in "FB" for p, q, _ in b.tracks(sd, n))


net = max((n for n in b.b["nets"] if len(pins.get(n, ())) == 2 and n not in power), key=lambda n: (len(b.vias(n)), far(n)))
start, goal = sorted(pins[net], key=lambda q: q[2])
print("NET", net, start, goal, len(b.vias(net)), "vias", round(far(net)), "mm")
R, F = W * 0.985, H * 0.03


def frame(z, tint, **kw):
    """板子的外框，一圈细线：拉开以后好认上下对着的位置。"""
    s.tube("white", [(0, 0, z), (W, 0, z), (W, H, z), (0, H, z), (0, 0, z)], 0.16, sides=4, smooth=False, tint=tint, **kw)

s.step("布好了，还没有拉开", "从上面只看得见正面的铜。板子只有 1.6 毫米厚，反面的线、中间的两片铜都藏在里面")
with s.group("whole", "没有拉开的板"):
    s.box("mask", (0, 0, BOT), (W, H, BOT + 1.6), bevel=0.4, until=1)
    L.ribbons(s, "white", b.tracks("F"), BOT + 1.66, fat=1.5, until=1, tint=COPPER)
    L.plates(s, "white", b.pads("F"), BOT + 1.7, until=1, tint=PAD)
s.label("正面", (R, F, BOT + 1.6), side="R", sub="焊盘和一多半的线", steps=(1, 1))

s.step("把正反两面拉开", "每一根柱子是一个过孔。红色的这根线从一只脚出发，钻下去，再钻上来，绕过别人，才到另一头")
with s.group("front", "正面的铜"):
    frame(TOP, "#d9a487")
    L.ribbons(s, "white", b.tracks("F"), TOP, fat=1.5, tint=COPPER)
    L.plates(s, "white", b.pads("F"), TOP + 0.04, tint=PAD)
s.label("正面", (R, F, TOP), side="R", sub="焊盘和一多半的线", steps=(2, 3))
with s.group("vias", "信号的过孔"):
    for n in {v["net"] for v in b.r["vias"]} - set(inner):
        L.pillars(s, "white", b.vias(n), BOT, TOP + 0.02, fat=0.62, tint=VIA)
with s.group("back", "反面的铜"):
    frame(BOT, "#8fa9dd")
    L.ribbons(s, "white", b.tracks("B"), BOT, fat=1.5, tint=BACK)
    L.plates(s, "white", b.pads("B"), BOT + 0.04, tint="#b9c6da")
s.label("反面", (R, F, BOT), side="R", sub="从上面透过来看", steps=(2, 3))
left = min((v for n in {v["net"] for v in b.r["vias"]} - set(inner) for v in b.vias(n)), key=lambda v: 0.6 * v[0] + v[1])
s.label("过孔", (left[0], left[1], BOT + 5), side="L", steps=(2, 2))

with s.group("one", "一根线"):
    L.ribbons(s, "red", b.tracks("F", net), TOP + 0.3, fat=5.0, thick=0.3, until=2)
    L.ribbons(s, "red", b.tracks("B", net), BOT + 0.3, fat=5.0, thick=0.3, until=2)
    L.pillars(s, "red", b.vias(net), BOT, TOP + 0.3, fat=1.7, sides=10, until=2)
s.label(f"{start[0]} 的 {start[1]} 脚", (start[2], start[3], TOP + 0.3), side="L", sub="从这里出发", steps=(2, 2))
s.label(f"{goal[0]} 的 {goal[1]} 脚", (goal[2], goal[3], TOP + 0.3), side="R" if goal[2] > W / 2 else "L", sub="到这里", steps=(2, 2))

s.step("中间还有两片铜", "上面一片全是地，下面一片是电源，里面挖出两座岛。接地、接电源的脚就近打一个过孔，往下走一小段就到了")
with s.group("gnd", "地平面"):
    s.box("green", (0.4, 0.4, GND - 0.1), (W - 0.4, H - 0.4, GND + 0.1), bevel=0, until=3, tint="#3fae74", alpha=0.13)
with s.group("pwr", "电源平面"):
    s.box("grey", (0.4, 0.4, PWR - 0.1), (W - 0.4, H - 0.4, PWR + 0.1), bevel=0, until=3, tint="#9c84c9", alpha=0.3)
    for ring, tint in zip(islands, ("#f0b42c", "#e5863a")):
        L.plates(s, "yellow", [[b.up(p) for p in ring]], PWR + 0.16, until=3, tint=tint, alpha=0.9)
with s.group("drops", "接到内层的过孔"):
    for n, z in inner.items():
        L.pillars(s, "white", b.vias(n), z, TOP + 0.02, fat=0.62, until=3, tint="#2f9563" if n == "GND" else "#8468bd")
s.label("地", (R, F, GND), side="R", sub="一整片", steps=(3, 3))
s.label("电源", (R, F, PWR), side="R", sub="3.3 V 和两座岛", steps=(3, 3))
x0, y1 = min(p[0] for p in islands[0]), max(p[1] for p in islands[0])
s.label("1.2 V 的岛", (*b.up((x0 + 1.5, y1 - 1)), PWR + 0.2), side="L", steps=(3, 3))

s.done()
