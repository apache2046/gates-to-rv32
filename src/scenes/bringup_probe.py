"""示波器的探头点在 J7 的 6 号针上（存储器的时钟），地接在哪里：10 厘米的地线夹在 USB 插座的外壳上；换成针尖旁边的小弹簧，扎在 8 号针（地）上。
单位 mm，三个方向同一个比例。板子和器件的位置、大小来自 pcb/g1/out（bodies.json、board.json），没有画走线；探头照常见的 ×10 无源探头画，粗细是估的。
橙色的面不是实物：信号从针尖进去，从地线回来，这一圈围住的地方。地线从探头到夹子嘴一共 100 mm，和 pcb/bringup/probe.py 里算的那一根一样长。"""
# data: pcb/g1/out/bodies.json
# data: pcb/g1/out/board.json
import json
import math
from pathlib import Path

from kit import Scene

OUT = Path(__file__).resolve().parents[2] / "pcb/g1/out"
board, bodies = (json.loads((OUT / f"{n}.json").read_text(encoding="utf-8")) for n in ("board", "bodies"))
W, H = board["size"]
TOP = 1.6
where = {(q["ref"], q["pad"]): (q["at"][0], H - q["at"][1]) for q in board["pads"]}
pin = {q["pad"]: q["net"] for q in board["pads"] if q["ref"] == "J7"}
assert pin["6"] == "/QSPI_SCK" and pin["8"] == "GND", "J7 的针换了，图要跟着改"
SX, SY = where["J7", "6"]
GX, GY = where["J7", "8"]

s = Scene(azim=-30, elev=21, size=(1400, 960), margin=0.035, exposure=0.1)


def rim(r=2.0, n=5):
    out = []
    for cx, cy, a0 in ((W - r, r, -90), (W - r, H - r, 0), (r, H - r, 90), (r, r, 180)):
        out += [(cx + r * math.cos(math.radians(a0 + 90 * k / n)), cy + r * math.sin(math.radians(a0 + 90 * k / n))) for k in range(n + 1)]
    return out


k1 = s.step("地线夹在远处", "信号从针尖进探头，从地线回板子。10 厘米的地线，和板子一起围出一个大圈，就是一只电感")
with s.group("board", "电路板"):
    s.prism("mold", rim(), 0.0, TOP, bevel=0, tint="#0e6b45")
    s.boxes("enig", [(q["at"][0] - q["size"][0] / 2, H - q["at"][1] - q["size"][1] / 2, TOP, q["at"][0] + q["size"][0] / 2, H - q["at"][1] + q["size"][1] / 2, TOP + 0.03)
                     for q in board["pads"] if q["side"] == "F" and q["angle"] % 90 == 0 and q["ref"].startswith("TP")], bevel=0)
with s.group("parts", "器件"):
    same = {}
    for p in bodies:                                                        # 同样材料的盒子合成一块，圆的一个一个放
        for kind, mat, tint, *v in p["solids"]:
            if kind == "box":
                x0, y0, z0, x1, y1, z1 = v
                same.setdefault((mat, tint), []).append((x0, H - y1, TOP + z0, x1, H - y0, TOP + z1))
            elif kind == "cyl" and v[2] > 1.0:
                x, y, r, z0, z1 = v
                s.cyl(mat, (x, H - y), r, TOP + z0, TOP + z1, segments=20, bevel=0, tint=tint or None)
            elif kind not in ("box", "cyl"):
                axis, c, z, r, a, b = v
                (s.cyl(mat, (c, TOP + z), r, H - b, H - a, axis="y", segments=24, bevel=0, tint=tint or None) if axis == "y" else
                 s.cyl(mat, (H - c, TOP + z), r, a, b, axis="x", segments=24, bevel=0, tint=tint or None))
    for (mat, tint), boxes in same.items():
        s.boxes(mat, boxes, bevel=0, tint=tint or None)

TIP = TOP + 8.6                                                             # 针的顶
RING = TIP + 4.6                                                            # 探头的金属环从这里开始
with s.group("probe", "探头", lift=(0, 0, 25)):
    s.cyl("steel", (SX, SY), 0.06, TIP, TIP + 2.2, r2=0.42, segments=20, bevel=0)
    s.cyl("steel", (SX, SY), 0.42, TIP + 2.2, RING, segments=20, bevel=0)
    s.cyl("whiteplastic", (SX, SY), 1.5, TIP + 3.2, RING + 0.4, segments=32, bevel=0.2)
    s.cyl("steel", (SX, SY), 2.4, RING, RING + 7.5, segments=40, bevel=0.2)
    s.cyl("blackplastic", (SX, SY), 3.6, RING + 7.5, RING + 12, r2=4.6, segments=40, bevel=0.3)
    s.cyl("grey", (SX, SY), 4.6, RING + 12, RING + 40, segments=40, bevel=0.5, tint="#454e5c")
    s.cyl("blackplastic", (SX, SY), 4.4, RING + 40, RING + 47, r2=2.2, segments=40, bevel=0.4)
    s.tube("dark", [(SX, SY, RING + 46), (SX, SY, RING + 52), (SX + 3, SY, RING + 58), (SX + 10, SY, RING + 61)], 1.5, sides=3)

# ───────── 长地线：在经过两头的竖直平面里画，(离探头多远, 多高) ─────────
usb = next(p for p in bodies if p["ref"] == "J1")["solids"][0]
CX, CY, CZ = usb[6] - 0.9, H - (usb[4] + usb[7]) / 2, TOP + usb[8]           # 夹子嘴咬着外壳的上沿
far = math.hypot(CX - SX, CY - SY)
ux, uy = (CX - SX) / far, (CY - SY) / far
JAW = 20.0                                                                  # 夹子多长
tail = (far - 9.0, CZ + math.sqrt(JAW ** 2 - 9.0 ** 2))                     # 夹子尾巴在哪里


def arch(top, n=14):
    """从金属环到夹子尾巴的一段弧，最高的控制点在 top。"""
    p = [(2.4, RING + 4), (10, top), (far - 18, top), tail]
    out = []
    for k in range(n + 1):
        t = k / n
        c = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
        out.append(tuple(sum(w * q[i] for w, q in zip(c, p)) for i in (0, 1)))
    return out


def length(p):
    return sum(math.dist(a, b) for a, b in zip(p, p[1:]))


lo, hi = 10.0, 150.0
for _ in range(50):                                                         # 弧抬多高，地线才正好 100 mm
    mid = (lo + hi) / 2
    lo, hi = (mid, hi) if length(arch(mid)) + JAW < 100 else (lo, mid)
line = arch(lo)
at = lambda u, z: (SX + ux * u, SY + uy * u, z)                             # noqa: E731


def area(p):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))) / 2 / 100


with s.group("lead", "长地线", lift=(0, 0, 14)):
    s.cyl("steel", (SX, SY), 2.75, RING + 3.2, RING + 4.8, segments=32, bevel=0.1, until=k1)
    s.tube("red", [at(*q) for q in line], 0.75, until=k1, sides=2)
    a, b = at(*tail), (CX, CY, CZ)
    d = [(q - p) / JAW for p, q in zip(a, b)]                               # 夹子朝着哪边
    side = (-uy, ux, 0.0)
    up = (d[1] * side[2] - d[2] * side[1], d[2] * side[0] - d[0] * side[2], d[0] * side[1] - d[1] * side[0])
    for m in (-1, 1):                                                       # 两片嘴：尾巴张开一点，嘴合在外壳上
        ring = [(0.0, 1.7), (6.0, 2.6), (JAW, 0.55), (JAW, 0.05), (6.0, 1.7), (0.0, 0.9)]
        vs = [tuple(a[i] + d[i] * t + up[i] * m * h + side[i] * w for i in range(3)) for w in (-1.6, 1.6) for t, h in ring]
        n = len(ring)
        s.mesh("steel", vs, [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1)), *[(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]], until=k1)
    boot = [tuple(p + q * t for p, q in zip(a, d)) for t in (-4.0, 0.0, 7.0)]
    s.tube("red", boot, [1.0, 2.2, 2.4], until=k1, smooth=False, sides=3)
big = [(0.0, TOP + 0.4), (0.0, TIP), (0.0, RING), *line, (far, CZ), (far, TOP + 0.4)]
with s.group("loop", "围出来的圈"):
    s.mesh("heat", [at(*q) for q in big], [tuple(range(len(big)))], until=k1, alpha=0.30)
top = max(line, key=lambda q: q[1])
s.label("探头", (SX, SY - 4.6, RING + 30), sub="×10，输入电容约 10 pF", side="R", steps=(1, 1))
s.label("地线", at(*line[6]), sub="从头到尾 100 mm", side="T", steps=(1, 1))
s.label("夹在 USB 的外壳上", (CX, CY, CZ + 1.5), sub="外壳接着地", side="L", steps=(1, 1))
s.label("围出一个圈", at(far * 0.45, 24), sub=f"约 {area(big):.0f} 平方厘米", side="L", steps=(1, 1))
s.label("针尖", (SX, SY, TIP + 1.2), sub="J7 的 6 号针，时钟", side="R", steps=(1, 1))

k2 = s.step("换成小弹簧", "拔掉地线，在金属环上套一只弹簧，它的脚扎在旁边那根接地的针上。圈一下子小了")
turns, R0 = 3.0, 2.72
coil = [(SX + R0 * math.cos(2 * math.pi * t), SY + R0 * math.sin(2 * math.pi * t), RING + 4.6 - 0.95 * t) for t in (k / 8 for k in range(int(8 * turns) + 1))]
leg = [(SX + R0, SY, RING + 1.6), (GX + 0.1, GY, RING - 1.0), (GX, GY, TIP + 1.0), (GX, GY, TIP)]
with s.group("spring", "接地弹簧", lift=(0, 0, 25)):
    s.tube("gold", coil, 0.3, sides=1)
    s.tube("gold", leg, [0.3, 0.3, 0.28, 0.08], sides=1)
small = [(SX, TOP + 0.4), (SX, RING), (SX + R0, RING + 1.6), (GX, RING - 1.0), (GX, TIP), (GX, TOP + 0.4)]
with s.group("loop", "围出来的圈"):
    s.mesh("heat", [(x, SY, z) for x, z in small], [tuple(range(len(small)))], alpha=0.5)
s.label("弹簧", (SX + R0, SY, RING + 3.5), sub="套在金属环上", side="R", steps=(k2, k2))
s.label("USB 的外壳", (CX, CY, CZ), sub="不用再跑那么远", side="L", steps=(k2, k2))

k3 = s.step("凑近看", "针尖点着 6 号针，弹簧的脚点着旁边的 8 号针，两根针隔 2.54 毫米", near=((SX - 9, SY - 5, TOP), (SX + 9, SY + 4, RING + 8)))
s.label("针尖", (SX, SY, TIP + 0.8), sub="6 号针：时钟", side="L", steps=(k3, k3))
s.label("弹簧的脚", (GX, GY, TIP + 0.8), sub="8 号针：地", side="R", steps=(k3, k3))
s.label("剩下的圈", (SX + 1.3, SY, TIP - 2.2), sub=f"约 {area(small):.1f} 平方厘米", side="R", steps=(k3, k3))
s.label("金属环", (SX - 1.5, SY - 1.9, RING + 6.6), sub="探头自己的地", side="L", steps=(k3, k3))
s.done()
