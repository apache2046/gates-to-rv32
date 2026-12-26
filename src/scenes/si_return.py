"""U 形走线下面的回流：电流在平面里有多密，就把那里画多高。
数据：pcb/si 里的平面求解器（两层板，走线离平面 1.5 mm，平面 40 × 30 mm，1 mm 一格）算出来的，
    python3 -B pcb/si/scene_data.py src/scenes/data
平面上的长和宽是毫米，按比例；高度是电流密度，0.1 A/mm 画成 3.6 mm。走线抬高了，好露出下面。
两个过孔的尖顶削到 0.24 A/mm：电流从一个点钻进平面，那里算出来多高，只看格子有多细。"""
# data: src/scenes/data/si_return.json
import json
from pathlib import Path

from _si_relief import bands, finer, quads, skirt
from kit import Scene

D = json.loads((Path(__file__).resolve().parent / "data/si_return.json").read_text(encoding="utf-8"))
NX, NY, UP, HIGH = D["nx"], D["ny"], 36.0, 12.5               # 一个 A/mm 画多高；走线抬到多高
LEVELS = (0.02, 0.045, 0.08, 0.13)
TINTS = ("#e4ebf4", "#b9d2ee", "#f3d38a", "#ee9a48", "#d8413c")
s = Scene(azim=-34, elev=34, size=(1500, 1040))


def spot(i, j):
    return i, NY - j                                          # 第 0 行画在远处


def relief(name, n, until=None):
    """n：每一格再分成几份。平缓的两张不用分。"""
    grid = [[min(v, 0.24) * UP for v in r] for r in finer(D[name], n)]
    with s.group("flow", "平面里的电流"):
        for (verts, faces), tint in zip(bands(quads(grid, lambda i: i / n, lambda j: NY - j / n), [v * UP for v in LEVELS]), TINTS):
            if faces:
                s.mesh("white", verts, faces, smooth=True, tint=tint, name=name, until=until)
        s.mesh("white", *skirt(grid, lambda i: i / n, lambda j: NY - j / n, -0.15), tint="#c3cfde", name=name + "_side", until=until)


k = s.step("一圈电流", "左边是驱动器，右边是负载。电流从走线过去，从下面的铜平面回来")
with s.group("plane", "铜平面"):
    s.box("copper", (0, 0, -0.9), (NX, NY, -0.15), bevel=0.1)
with s.group("trace", "走线", lift=(0, 0, 5)):
    path = [spot(*p) for p in D["trace"]]
    for a, b in zip(path, path[1:]):
        x0, x1, y0, y1 = min(a[0], b[0]) - 0.5, max(a[0], b[0]) + 0.5, min(a[1], b[1]) - 0.5, max(a[1], b[1]) + 0.5
        s.box("met1", (x0, y0, HIGH), (x1, y1, HIGH + 0.5), bevel=0.1)
    for x, y in (path[0], path[-1]):
        s.cyl("copper", (x, y), 0.45, -0.1, HIGH, segments=20)
s.label("走线", (32, spot(32, 15)[1], HIGH + 0.5), sub="画高了，好看见下面", side="R")
s.label("驱动器", (path[0][0], path[0][1], HIGH + 0.5), side="L")
s.label("负载", (path[-1][0], path[-1][1], HIGH + 0.5), side="R")
s.step("直流", "哪里电阻小走哪里：从开口直着回去，铺得很开，只有 16% 走在走线下面")
relief("dc", 1, until=2)
s.label("抄近路", (20, spot(20, 5)[1], 0.056 * UP), sub="负载直着回驱动器", side="R", steps=(2, 2))
s.step("30 kHz", "电感开始说话：一部分电流离开近路，往走线下面挪")
relief("mid", 1, until=3)
s.step("足够快", "1 MHz 以上都是这样：一道山脊，正好贴在走线下面，像它的影子")
relief("fast", 2)
s.label("山脊", (24, spot(24, 24.6)[1], 0.17 * UP), sub="走线的影子", side="B", steps=(4, 4))
s.label("这里几乎没有电流", (20, spot(20, 12)[1], 0.3), side="L", steps=(4, 4))
s.done()
