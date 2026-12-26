"""平面上切一道缝，走线从上面跨过去：回流只好绕到缝的另一头。
数据：pcb/si 里的平面求解器（四层板，走线离平面 0.21 mm，平面 40 × 30 mm，1 mm 一格，电流足够快）算出来的，
    python3 -B pcb/si/scene_data.py src/scenes/data
平面上的长和宽是毫米，按比例；高度是电流密度，0.1 A/mm 画成 1.4 mm，尖顶削到 0.8 A/mm。走线抬高了，好露出下面。
真的山脊比图上更窄更高：一格 1 mm，画不出 0.2 mm 宽的影子。"""
# data: src/scenes/data/si_slot.json
import json
from pathlib import Path

from _si_relief import bands, finer, quads, skirt
from kit import Scene

D = json.loads((Path(__file__).resolve().parent / "data/si_slot.json").read_text(encoding="utf-8"))
NX, NY, ROW, TIP, UP, HIGH = D["nx"], D["ny"], D["row"], D["tip"], 14.0, 14.5
LEVELS = (0.02, 0.09, 0.2, 0.36)
TINTS = ("#e4ebf4", "#b9d2ee", "#f3d38a", "#ee9a48", "#d8413c")
s = Scene(azim=-38, elev=36, size=(1500, 1080))
(COL, TOP), (_, END) = D["trace"]


def relief(name, skip=(), until=None):
    n = 2
    grid = [[min(v, 0.8) * UP for v in r] for r in finer(D[name], n)]
    gone = {(j, i) for r, c in skip for j in range(r * n, r * n + n) for i in range(c * n, c * n + n)}
    with s.group("flow", "平面里的电流"):
        for (verts, faces), tint in zip(bands(quads(grid, lambda i: i / n, lambda j: NY - j / n, gone), [v * UP for v in LEVELS]), TINTS):
            if faces:
                s.mesh("white", verts, faces, smooth=True, tint=tint, name=name, until=until)
        s.mesh("white", *skirt(grid, lambda i: i / n, lambda j: NY - j / n, -0.15), tint="#c3cfde", name=name + "_side", until=until)


s.step("完整的平面", "时钟从左后方走到右前方，回流是走线正下方的一道山脊")
with s.group("plane", "铜平面"):
    s.box("copper", (0, 0, -0.9), (NX, NY, -0.15), bevel=0.1, until=1)
with s.group("trace", "走线", lift=(0, 0, 5)):
    s.box("met1", (COL - 0.4, NY - END - 0.4, HIGH), (COL + 0.4, NY - TOP + 0.4, HIGH + 0.5), bevel=0.1)
    for j in (TOP, END):
        s.cyl("copper", (COL, NY - j), 0.4, -0.1, HIGH, segments=20)
relief("whole", until=1)
s.label("走线", (COL, NY - 12, HIGH + 0.5), sub="画高了，好看见下面", side="L")
s.label("回流", (COL + 0.5, NY - 17, 0.45 * UP), sub="贴着走线", side="R", steps=(1, 1))
s.step("切一道缝", "铜断开 1 mm 宽。走线没有断，两边的铜在右边还连着，电流绕了过去")
with s.group("plane", "铜平面"):
    s.box("copper", (0, 0, -0.9), (NX, NY - ROW - 1, -0.15), bevel=0.05)
    s.box("copper", (0, NY - ROW, -0.9), (NX, NY, -0.15), bevel=0.05)
    s.box("copper", (TIP, NY - ROW - 1, -0.9), (NX, NY - ROW, -0.15), bevel=0.05)
relief("cut", skip=[(ROW, i) for i in range(TIP)])
s.label("缝", (4, NY - ROW - 0.5, -0.2), side="L", steps=(2, 2))
s.label("绕过去", (TIP + 0.6, NY - ROW - 0.5, 0.3 * UP), sub="这一头还连着", side="R", steps=(2, 2))
s.label("沿着缝走", (27, NY - ROW - 1.4, 0.16 * UP), sub="贴着边，挤成一条", side="B", steps=(2, 2))
s.done()
