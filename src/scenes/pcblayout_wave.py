"""小板 count4 的正面，只有焊盘，还没有线。给 CLR_N 找路：水波从芯片 U2 的 1 脚出发，走到右下角的按键 SW2。
地图和圈数由 pcb/layout 里的 board_map.py 和 lee.py 算，格子 0.5 mm：第几圈，台阶就有几级高，每级 0.15 mm。深色的柱子是别人的焊盘，已经描胖了一圈，线的中心不许进去。
高度不是实物，是“走到这里要几步”。"""
# data: src/scenes/_layout.py
# data: pcb/layout/lee.py
# data: pcb/layout/board_map.py
# data: pcb/layout/parts.py
# data: pcb/flow/lib/walls.py
# data: pcb/flow/out/count4/board.json
import sys

import _layout as L
from kit import Scene

sys.path.insert(0, str(L.ROOT / "pcb/layout"))
import lee  # noqa: E402
from board_map import around_net  # noqa: E402

G, DZ = 0.5, 0.15
free, start, goal = around_net("count4", "/CLR_N", G, routed=False)
free = free[:1]                                                        # 只看正面
ring = lee.wave(free, start, goal)
path = lee.back(ring, goal)
last = ring[goal]
print("WAVE", len(free[0][0]), "x", len(free[0]), "goal ring", last, "cells", len(ring))
rows, cols = len(free[0]), len(free[0][0])
s = Scene(azim=-24, elev=50, size=(1500, 1130), margin=0.05)


def at(y, x):
    """格子的中心，mm；y 翻过来，板子的上边在远处。"""
    return x * G, (rows - 1 - y) * G


def patch(cells):
    """这几圈的台阶：每格一个顶面；邻居比它低，中间就有一道立着的边。"""
    vs, fs = [], []
    for (sd, y, x), r in cells:
        (cx, cy), z, h = at(y, x), (r + 1) * DZ, G / 2
        n = len(vs)
        vs += [(cx - h, cy - h, z), (cx + h, cy - h, z), (cx + h, cy + h, z), (cx - h, cy + h, z)]
        fs.append((n, n + 1, n + 2, n + 3))
        for (dy, dx), (i, j) in (((1, 0), (0, 1)), ((0, 1), (1, 2)), ((-1, 0), (2, 3)), ((0, -1), (3, 0))):
            low = ring.get((sd, y + dy, x + dx), -1 if not free[sd][y + dy][x + dx] else r + 1)
            if low < r and (dy, dx) not in ((-1, 0), (0, -1) if s.azim > 0 else (0, 1)):          # 背着相机的边看不见，不画
                m, zl = len(vs), max(0.0, (low + 1) * DZ)
                a, b = vs[n + i], vs[n + j]
                vs += [(a[0], a[1], zl), (b[0], b[1], zl), b, a]
                fs.append((m, m + 1, m + 2, m + 3))
    return vs, fs


W, H = (cols - 1) * G, (rows - 1) * G
BAND = 6
TINTS = ["#d7f0ee", "#bfe5e2", "#a4d8d4", "#86cac5", "#66b9b4", "#49a7a1", "#2f938d", "#1d7d78", "#126863", "#0b544f", "#07443f", "#053833"]
with s.group("board", "电路板"):
    s.box("fr4", (0, 0, -1.2), (W, H, 0), bevel=0.25, tint="#e4dcc0")
with s.group("walls", "别人的焊盘"):
    done, blocks = set(), []
    for y in range(1, rows - 1):
        for x in range(1, cols - 1):
            edge = x * G < 0.7 or y * G < 0.7 or x * G > W - 0.7 or y * G > H - 0.7
            if free[0][y][x] or (y, x) in done or edge:
                continue
            x1 = x
            while x1 + 1 < cols - 1 and not free[0][y][x1 + 1] and (y, x1 + 1) not in done:
                x1 += 1
            y1 = y
            while y1 + 1 < rows - 1 and all(not free[0][y1 + 1][k] and (y1 + 1, k) not in done for k in range(x, x1 + 1)):
                y1 += 1
            done |= {(j, k) for j in range(y, y1 + 1) for k in range(x, x1 + 1)}
            high = max([ring[c] for j in range(y - 1, y1 + 2) for k in range(x - 1, x1 + 2) for c in [(0, j, k)] if c in ring] or [2])
            (ax, ay), (bx, by) = at(y1, x), at(y, x1)
            blocks.append(((ax - G / 2, ay - G / 2, 0), (bx + G / 2, by + G / 2, (high + 1) * DZ + 0.3)))
    for a, b in blocks:
        s.box("dark", a, b, bevel=0.08, tint="#4c5767")

(sx, sy), (gx, gy) = at(*start[1:]), at(*goal[1:])
with s.group("ends", "起点和终点"):
    s.cyl("gold", (sx, sy), 0.4, 0, 3.4, segments=20)
    s.cyl("gold", (gx, gy), 0.4, 0, (last + 1) * DZ + 2.2, segments=20)
stops = [last // 3, 2 * last // 3, last]
notes = ("第一圈是起点旁边的四格，再往外一圈一圈走。碰到焊盘就绕过去", "没有方向，哪边都去。大半块板都看过了", "碰到终点就停。终点在第几圈，最短就是几步")
for k, stop in enumerate(stops):
    s.step(("水波出发", "漫开", "碰到终点")[k], notes[k])
    lo = stops[k - 1] + 1 if k else 0
    for b0 in range(lo // BAND, stop // BAND + 1):
        cells = [(c, r) for c, r in ring.items() if r // BAND == b0 and lo <= r <= stop]
        if cells:
            vs, fs = patch(cells)
            with s.group(f"b{b0}", f"第 {b0 * BAND} – {b0 * BAND + BAND - 1} 圈"):
                s.mesh("white", vs, fs, tint=TINTS[min(b0, len(TINTS) - 1)])
s.label("起点", (sx, sy, 3.4), side="L", sub="U2 的 1 脚，第 0 圈", steps=(1, 4))
s.label("终点", (gx, gy, (last + 1) * DZ + 2.2), side="R", sub=f"SW2，第 {last} 圈", steps=(1, 4))
s.label("别人的焊盘", (*at(*next((round(6.0 / G), round(4.0 / G)) for _ in (0,))), 6.0), side="L", sub="线走不过去", steps=(1, 2))

s.step("往回走，一步下一级台阶", "从终点出发，每一步都去低一级的邻居。台阶一级一级地少，不会迷路，走到最底下就是起点")
with s.group("path", "最短的路"):
    s.tube("red", [(*at(y, x), (ring[sd, y, x] + 1) * DZ + 0.22) for sd, y, x in path], 0.2, sides=8, smooth=False)
s.done()
