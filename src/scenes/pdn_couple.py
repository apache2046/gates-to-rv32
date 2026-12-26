"""第 2 层金属上两根并排的线，和它们之间的电场。左边一根 1.8 V，其余全部 0 V。
剖面上的颜色是电压，由 asic/pdn/cap2d.py 解出来（线宽、高度、绝缘层都取自 PDK，长宽高同一个比例）。
红线和灰线是电力线：从左边那根线的表面出发，每一根代表同样多的电荷，一共 24 根；落到隔壁那根线上的画成红色。所以数一数红线，就知道这根线的电容里有几成是和邻居之间的。
线从剖面往前伸出 0.35 微米、往后 1.6 微米，真的线有几十到几百微米。"""
# data: asic/pdn/cap2d.py
# data: asic/pdn/mesh.py
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "asic" / "pdn"), str(ROOT / "src" / "scenes")]
import cap2d  # noqa: E402
from _si_relief import bands  # noqa: E402
from kit import Scene  # noqa: E402

LINES, W, VIEW = 24, 0.14, (-0.95, 1.95, 3.35)             # 电力线几根；线宽；剖面画到哪里（左、右、上）
TINTS = ["#f3f6fa", "#fdeee6", "#fbddcd", "#f8c8b0", "#f4b092", "#ef9674", "#e87b58", "#dd5f3f", "#cc452b", "#b52f1c"]
Z0, Z1 = cap2d.METAL["met2"]
FRONT, BACK = -0.35, 1.6                                  # 线从剖面往前、往后伸多长
s = Scene(azim=22, elev=20, margin=0.06, exposure=0.75)


class Field:
    def __init__(self, wires):
        self.sec = cap2d.Section(wires, fine=0.016, side=2.2, top=2.4)
        self.c, self.v = self.sec.solve("a")

    def at(self, x, z):
        xs, ys = self.sec.xs, self.sec.ys
        i = min(max(next((k for k, q in enumerate(xs) if q > x), len(xs) - 1) - 1, 0), len(xs) - 2)
        j = min(max(next((k for k, q in enumerate(ys) if q > z), len(ys) - 1) - 1, 0), len(ys) - 2)
        u, w = (x - xs[i]) / (xs[i + 1] - xs[i]), (z - ys[j]) / (ys[j + 1] - ys[j])
        v = self.v
        return (1 - w) * ((1 - u) * v[i, j] + u * v[i + 1, j]) + w * ((1 - u) * v[i, j + 1] + u * v[i + 1, j + 1])

    def rim(self):
        """左边那根线的四周，每一小段带多少电荷；切成 LINES 份，每份正中间出发一根电力线。"""
        a, b, c, d = self.sec.wires["a"]
        eps = [next(k for h, k in cap2d.LAYERS if (p + q) / 2 < h) for p, q in zip(self.sec.ys, self.sec.ys[1:])]
        n, out = 160, []
        for k in range(n):
            t = (k + 0.5) / n * 2 * ((c - a) + (d - b))
            for length, p, step, normal in (((c - a), (a, d), (1, 0), (0, 1)), ((d - b), (c, d), (0, -1), (1, 0)), ((c - a), (c, b), (-1, 0), (0, -1)), ((d - b), (a, b), (0, 1), (-1, 0))):
                if t <= length:
                    x, z = p[0] + step[0] * t, p[1] + step[1] * t
                    break
                t -= length
            h = 0.012
            z2 = z + normal[1] * h
            e = eps[max(0, sum(q <= z2 for q in self.sec.ys) - 1)]
            out.append((e * (1 - self.at(x + normal[0] * h, z2)), x, z, normal))
        total, acc, starts, want = sum(q for q, *_ in out), 0.0, [], 0.5
        for q, x, z, m in out:
            acc += q / total * LINES
            while acc >= want and len(starts) < LINES:
                starts.append((x + m[0] * 0.004, z + m[1] * 0.004))
                want += 1
        return starts

    def line(self, x, z):
        """顺着电压下降最快的方向走。返回 (经过的点, 落在谁身上)。"""
        pts, h = [(x, z)], 0.006
        for _ in range(1500):
            def down(x, z):
                gx, gz = self.at(x + h, z) - self.at(x - h, z), self.at(x, z + h) - self.at(x, z - h)
                g = math.hypot(gx, gz) or 1.0
                return -gx / g, -gz / g
            u = down(x, z)
            m = down(x + u[0] * h, z + u[1] * h)
            x, z = x + m[0] * 2 * h, z + m[1] * 2 * h
            pts.append((x, z))
            if z <= 0.004:
                return pts, "sub"
            who = self.sec.owner(x, z)
            if who and who != "a":
                return pts, who
            if not (VIEW[0] - 1 < x < VIEW[1] + 1 and z < VIEW[2] + 1):
                return pts, "far"
        return pts, "far"


def inside(pts):
    """电力线走出画面就剪掉。"""
    out = []
    for p in pts:
        if not (VIEW[0] <= p[0] <= VIEW[1] and p[1] <= VIEW[2]):
            break
        out.append(p)
    return out


def thin(pts, tol=0.003):
    """几乎在一条直线上的点去掉。"""
    if len(pts) < 3:
        return pts
    (x0, z0), (x1, z1) = pts[0], pts[-1]
    n = math.hypot(x1 - x0, z1 - z0) or 1e-9
    far, at = max((abs((x1 - x0) * (z0 - z) - (x0 - x) * (z1 - z0)) / n, k) for k, (x, z) in enumerate(pts[1:-1], 1))
    return thin(pts[:at + 1], tol)[:-1] + thin(pts[at:], tol) if far > tol else [pts[0], pts[-1]]


def show(wires, until):
    f = Field(wires)
    polys = []
    xs = cap2d.lines(sorted({VIEW[0], VIEW[1], *(v for w in wires.values() for v in (w[0], w[2]))}), 0.045, 1.5)
    ys = cap2d.lines([0.0, Z0, Z1, VIEW[2]], 0.045, 1.5)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            a, b, c, d = xs[i], xs[i + 1], ys[j], ys[j + 1]
            mid = f.sec.owner((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2)
            if not mid:
                polys.append([(p, q, f.at(p, q)) for p, q in ((a, c), (b, c), (b, d), (a, d))])
    with s.group("field", "剖面上的电压"):
        for (verts, faces), tint in zip(bands(polys, [k / 10 for k in range(1, 10)]), TINTS):
            if faces:
                s.mesh("white", [(x, 0, z) for x, z, _ in verts], [t[::-1] for t in faces], tint=tint, until=until)
    hits = 0
    red, grey = [], []
    for x, z in f.rim():
        pts, who = f.line(x, z)
        hits += who == "b"
        (red if who == "b" else grey).append(thin(inside(pts)))
    with s.group("lines", "电力线", lift=(0, -0.5, 0)):
        for mat, tint, group in (("red", None, red), ("grey", "#5b6675", grey)):
            for pts in group:
                if len(pts) > 1:
                    s.tube(mat, [(x, -0.012, z) for x, z in pts], 0.0095, until=until, sides=1, smooth=False, tint=tint)
    with s.group("wires", "线", lift=(0, 0.6, 0)):
        for n, (a, b, c, d) in wires.items():
            s.box({"a": "met2", "b": "met2", "g": "aluminium"}[n], (a, FRONT, b), (c, BACK, d), until=until, bevel=0.006)
    return hits, f.c["b"] / f.c["a"]


with s.group("sub", "衬底"):
    s.box("psub", (VIEW[0], FRONT, -0.28), (VIEW[1], BACK, 0), bevel=0)
far = 0.78
CASES = [("占相邻的两条轨道", "线距 0.32 微米。", {"a": (0, Z0, W, Z1), "b": (W + 0.32, Z0, 2 * W + 0.32, Z1)}), ("隔开一条轨道", "线距 0.78 微米。", {"a": (0, Z0, W, Z1), "b": (W + far, Z0, 2 * W + far, Z1)}),
         ("空出来的轨道放一根地线", "地线接住了大部分电力线，绕过去的很少。", {"a": (0, Z0, W, Z1), "g": (W + 0.32, Z0, 2 * W + 0.32, Z1), "b": (W + far, Z0, 2 * W + far, Z1)})]
for n, (title, note, wires) in enumerate(CASES, 1):
    s.step(title, "")
    hits, share = show(wires, n if n < len(CASES) else None)
    s.steps[-1]["note"] = f"{note}24 根电力线里有 {hits} 根落到隔壁那根线上。"
    print(f"pdn_couple 第 {n} 步：{hits} / {LINES} = {hits / LINES:.3f}，电容之比 {share:.3f}")
    s.label("隔壁的线", ((wires["b"][0] + wires["b"][2]) / 2, FRONT, (Z0 + Z1) / 2), sub="0 V", side="R", steps=(n, n))
s.label("这根线", (W / 2, FRONT, (Z0 + Z1) / 2), sub="1.8 V", side="L", steps=(1, 3))
s.label("地线", (W + 0.32 + W / 2, FRONT, Z1), sub="0 V", side="T", steps=(3, 3))
s.label("硅衬底", (VIEW[1], FRONT, -0.14), sub="0 V", side="R", steps=(1, 3))
s.done()
