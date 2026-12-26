"""一小块硅里有多少原子，掺一个杂质是什么意思。单位：纳米。
硅原子的位置按金刚石结构的公式算，晶格常数 0.5431 纳米（Ioffe 研究所数据库）。每立方厘米 5e22 个原子，掺 1e17 就是每 50 万个原子换掉一个；
装得下 50 万个硅原子的方块，每边 21.6 纳米：第一步画的就是它，里面只有一个杂质原子。原子只画了中间一小团，正前方挖掉几个，好看见中间那一个。
球画小了；杂质那个多出来的电子其实是一团直径好几纳米的云，画成一个小球只为数个数。"""
import math

from kit import Scene

A, REACH, AZIM, ELEV = 0.5431, 0.80, -24, 20                             # 晶格常数；只画离中间 0.8 纳米以内的原子；相机的方位
EDGE = (500000 / 8) ** (1 / 3) * A                                      # 50 万个原子占多大：每个晶胞 8 个
BASIS = ((0, 0, 0), (0, .5, .5), (.5, 0, .5), (.5, .5, 0), (.25, .25, .25), (.25, .75, .75), (.75, .25, .75), (.75, .75, .25))

az, el = math.radians(AZIM), math.radians(ELEV)
EYE = (math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))
atoms = []
for i in range(-3, 4):
    for j in range(-3, 4):
        for k in range(-3, 4):
            for b in BASIS:
                p = tuple(A * (c + d) for c, d in zip((i, j, k), b))
                front = sum(a * b for a, b in zip(p, EYE))                # 朝着相机的那个方向有多远
                aside = math.sqrt(max(0.0, sum(a * a for a in p) - front ** 2))
                if math.dist(p, (0, 0, 0)) < REACH and not (front > 0.25 and aside < 0.30):
                    atoms.append(p)
BOND = A * math.sqrt(3) / 4                                             # 相邻两个原子隔多远：0.235 纳米
pairs = [(p, q) for n, p in enumerate(atoms) for q in atoms[n + 1:] if abs(math.dist(p, q) - BOND) < 1e-6]
near = [p for p in atoms if abs(math.dist(p, (0, 0, 0)) - BOND) < 1e-6]                # 中间那个原子的四个邻居
seen = max(near, key=lambda p: math.dist(p, tuple(e * sum(a * b for a, b in zip(p, EYE)) for e in EYE)) + p[0])      # 画面上离中间最远、看得最清楚的一个
rest = [p for p in atoms if p != (0, 0, 0) and p not in near]


def sticks(some, r):
    """很多根细棍，每根是一个六棱柱的侧面。"""
    verts, faces = [], []
    for p, q in some:
        d = [b - a for a, b in zip(p, q)]
        n = math.dist(p, q)
        d = [v / n for v in d]
        t = (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0)
        u = [d[1] * t[2] - d[2] * t[1], d[2] * t[0] - d[0] * t[2], d[0] * t[1] - d[1] * t[0]]
        m = math.sqrt(sum(v * v for v in u))
        u = [v / m for v in u]
        w = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
        at = len(verts)
        for e in (p, q):
            for k in range(6):
                c, s_ = math.cos(k * math.pi / 3) * r, math.sin(k * math.pi / 3) * r
                verts.append(tuple(e[i] + u[i] * c + w[i] * s_ for i in range(3)))
        faces += [(at + k, at + (k + 1) % 6, at + 6 + (k + 1) % 6, at + 6 + k) for k in range(6)]
    return verts, faces


s = Scene(azim=AZIM, elev=ELEV, size=(1300, 1000))
h, box = EDGE / 2, ((-0.66, -0.66, -0.66), (0.66, 0.66, 0.66))
a = s.step("五十万个硅原子", f"每边 {EDGE:.1f} 纳米的一块硅。每立方厘米掺 10¹⁷ 个，平均这么大一块里只有一个杂质原子")
with s.group("block", "50 万个原子占的地方"):
    s.box("silicon", (-h, -h, -h), (h, h, h), bevel=0, alpha=0.09, until=a)
s.dim(f"{EDGE:.1f} nm", (-h, -h, -h), (h, -h, -h), off=20, steps=(1, 1))
s.label("唯一的杂质原子", (0, 0, 0.2), side="R", sub="下一步凑近看", steps=(1, 1))
with s.group("bonds", "键"):
    centre = [(p, q) for p, q in pairs if (0, 0, 0) in (p, q)]
    lost = next(b for b in centre if seen in b)                         # 掺硼时缺一个电子的那根键
    s.mesh("grey", *sticks([b for b in pairs if b not in centre], 0.016), smooth=True)
    s.mesh("grey", *sticks([b for b in centre if b != lost], 0.026), smooth=True)
    s.mesh("grey", *sticks([lost], 0.026), smooth=True, until=3)
with s.group("si", "硅原子"):
    s.balls("silicon", rest, 0.062, detail=2)
    s.balls("silicon", near, 0.074, detail=3, tint="#5f7088")
    s.balls("silicon", [(0, 0, 0)], 0.074, detail=3, tint="#5f7088", until=2)
b = s.step("凑近看：每个原子四只手", "放大十几倍。每个硅原子和四个邻居各共用一对电子，全部电子都有座位，没有谁能走动", near=box)
s.label("硅原子", (0.03, -0.05, 0.03), side="L", sub="四根键，都坐满了", steps=(2, 2))
s.dim("0.235 nm", (0, 0, 0), seen, off=24, steps=(2, 2))
s.step("换成一个磷原子", "磷有五个价电子，四个坐进键里，第五个没有座位，一点点热就让它离开，去别处导电", near=box)
with s.group("dope", "杂质"):
    s.balls("phos", [(0, 0, 0)], 0.105, detail=4, until=3)
with s.group("carrier", "能动的载流子"):
    s.balls("electron", [(0.34, -0.30, 0.36)], 0.05, detail=3, until=3)
s.label("磷原子", (-0.08, -0.05, 0.03), side="L", sub="留在原地，带正电", steps=(3, 3))
s.label("多出来的电子", (0.34, -0.30, 0.41), side="R", sub="能在整块硅里走", steps=(3, 3))
s.step("换成一个硼原子", "硼只有三个价电子，有一根键缺一个。邻居的电子挪过来填上，缺口就搬到了别处：这就是空穴", near=box)
with s.group("dope", "杂质"):
    s.balls("boron", [(0, 0, 0)], 0.105, detail=4)
with s.group("carrier", "能动的载流子"):
    mid = tuple(v * 0.58 for v in seen)
    s.balls("hole", [mid], 0.045, detail=3)
s.label("硼原子", (-0.08, -0.05, 0.03), side="L", sub="缺口填上以后带负电", steps=(4, 4))
s.label("缺一个电子的键", mid, side="R", sub="空穴，也能到处走", steps=(4, 4))
print("atoms", len(atoms), "bonds", len(pairs), "edge", EDGE, flush=True)
s.done()
