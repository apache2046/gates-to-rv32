"""从掩膜到胶：上面是修过的掩膜（锤头），中间是晶圆上算出来的亮度，下面是留下来的胶。
数据全部来自 asic/fab/litho2d.py（KrF 248 nm，NA 0.70，圆形光源 0.6，修了八轮）：
    python3 -B asic/fab/litho2d.py opc 8 src/scenes/data/fab_opc.json
平面上是微米，三样东西同一个比例。亮度画成高低，而且倒过来：越暗越高，像影子堆成的山，紫色的部分比门槛暗。
高度只是示意；掩膜和晶圆之间的距离随便取的，真的掩膜大四倍，中间还隔着镜头。"""
# data: src/scenes/data/fab_opc.json
import json
from pathlib import Path

from kit import Scene

D = json.loads((Path(__file__).resolve().parent / "data/fab_opc.json").read_text(encoding="utf-8"))
W, H, LEVEL, IMG = D["w"], D["h"], D["level"], D["image"]
NY, NX = len(IMG), len(IMG[0])
HILL, RISE, TOP = 1.02, 0.42, 2.30                              # 山脚、一个单位的亮度画多高、掩膜的高度
s = Scene(azim=58, elev=33, size=(1400, 1250))


def closed(pieces):
    """一段段短线接成一圈。"""
    left = [tuple(map(tuple, p)) for p in pieces]
    a, b = left.pop()
    loop = [a, b]

    def far(p):
        return (p[0] - loop[-1][0]) ** 2 + (p[1] - loop[-1][1]) ** 2
    while left:
        k = min(range(len(left)), key=lambda i: min(far(left[i][0]), far(left[i][1])))
        p, q = left.pop(k)
        loop.append(q if far(p) <= far(q) else p)
    out = [loop[0]]                                             # 去掉挨得太近的点
    for p in loop[1:-1]:
        if (p[0] - out[-1][0]) ** 2 + (p[1] - out[-1][1]) ** 2 > 0.012 ** 2:
            out.append(p)
    return out


def relief():
    """把亮度变成一张起伏的面，沿着门槛剪成暗、亮两半：{暗: (顶点, 面), 亮: …}。"""
    parts = {True: ({}, [], []), False: ({}, [], [])}           # 每一半：{点: 编号}，顶点，面

    def put(dark, pts):
        index, verts, faces = parts[dark]
        f = []
        for p in pts:
            key = (round(p[0], 5), round(p[1], 5))
            if key not in index:
                index[key] = len(verts)
                verts.append((p[0], p[1], HILL + RISE * (1.1 - p[2])))
            f.append(index[key])
        if len(set(f)) > 2:
            faces.append(tuple(f))
    for j in range(NY - 1):
        for i in range(NX - 1):
            q = [(W * a / (NX - 1), H * b / (NY - 1), IMG[b][a]) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            halves = {True: [], False: []}
            for p, n in zip(q, q[1:] + q[:1]):
                halves[p[2] < LEVEL].append(p)
                if (p[2] < LEVEL) != (n[2] < LEVEL):
                    t = (LEVEL - p[2]) / (n[2] - p[2])
                    m = (p[0] + t * (n[0] - p[0]), p[1] + t * (n[1] - p[1]), LEVEL)
                    halves[True].append(m)
                    halves[False].append(m)
            for dark, pts in halves.items():
                if len(pts) > 2:
                    put(dark, pts)
    return {d: (v, f) for d, (_, v, f) in parts.items()}


a = s.step("掩膜", "玻璃板上的铬挡住光。锤头和拐角上的小方块，都是修正程序自己长出来的；晶圆上涂满了胶")
with s.group("mask", "掩膜", lift=0.5):
    s.box("glass", (0, 0, TOP + 0.02), (W, H, TOP + 0.09), alpha=0.10)
    s.prism("dark", D["mask"], TOP, TOP + 0.02, bevel=0)
with s.group("wafer", "晶圆"):
    s.box("silicon", (0, 0, -0.22), (W, H, -0.10), bevel=0)
    s.box("poly", (0, 0, -0.10), (W, H, 0.0), bevel=0)
with s.group("resist", "光刻胶", lift=0.15):
    s.box("resist", (0, 0, 0.0), (W, H, 0.14), bevel=0, until=2)
s.label("锤头", (0.80, 0.09, TOP + 0.02), sub="没有它，线头会缩短", side="L")
s.label("锤头", (0.80, 2.64, TOP + 0.02), side="R")
s.label("掩膜", (W, 1.75, TOP + 0.05), sub="玻璃加铬", side="R")
s.label("光刻胶", (W, 0.7, 0.07), sub="整片都有", side="L", steps=(1, 2))
s.step("光", "晶圆上有多暗，画成多高。铬的影子是一条圆滚滚的山脊，尖角一个也没有留下")
with s.group("light", "影子", lift=0.25):
    for dark, (v, f) in relief().items():
        s.mesh("white", v, f, smooth=True, tint="#6a5ac8" if dark else "#f8e6b0")
s.label("暗", (0.675, 0.75, HILL + RISE * 0.95), sub="紫色：比门槛暗", side="L")
s.label("亮", (1.25, 1.9, HILL + RISE * 0.12), sub="没有图形的地方", side="R")
s.step("胶", "比门槛暗的地方，胶留了下来：线头没有缩短，拐角是圆的")
with s.group("resist", "光刻胶", lift=0.15):
    s.prism("resist", closed(D["after"]), 0.0, 0.14, bevel=0)
s.label("留下的胶", (0.75, 0.55, 0.14), sub="接着就拿它当挡板", side="L")
s.label("多晶硅", (W, 2.1, -0.05), sub="等着被刻", side="R")
s.done()
