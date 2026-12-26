#!/usr/bin/env python3
"""稳态的热传导：把物体切成小方格，相邻两格之间是一个热阻，然后解这张电阻网络。

热和电是同一道题。温升是电压，热流（W）是电流，热阻（K/W）是电阻，周围的空气是地：
    两格之间      R = 半格 / (k × 面积) + 半格 / (k' × 面积)        k 是导热系数，W/mK
    表面到空气    R = 1 / (h × 面积)                               h 是换热系数，W/m²K
静止空气的 h 随温度变（越热，空气升得越快），所以解一遍、改一遍 h，几轮之后不再变。只用标准库；八千格大约两三秒。

    m = Model(xs, ys, zs)                               三个方向的网格线，mm，从小到大
    m.box((x0, x1), (y0, y1), (z0, z1), k, watt, name)   后放的盖住先放的；k 可以是 (kx, ky, kz)；谁也没盖到的格子是空气，不参加计算
    r = m.solve()                                       静止空气；  m.solve(h=(上面, 下面)) 用给定的换热系数
    r.hot("die")                                        名叫 die 的格子里最高的温升，K

    python3 -B heat.py          和两道有精确答案的题对照
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass


def air(rise: float, up: bool, size: float = 0.0229, room: float = 298.15, eps: float = 0.9) -> float:
    """静止空气里一块平放的板，每平方米每度带走多少瓦：自然对流加辐射。size = 面积 / 周长，JEDEC 测试板是 22.9 mm。
    对流用教科书的经验公式 Nu = C Ra^(1/4)：朝上的一面 C = 0.54，朝下的一面热空气出不去，只有一半。"""
    dT = max(rise, 0.05)
    mid = room + dT / 2
    k, nu = 0.0263 * (mid / 300) ** 0.85, 15.89e-6 * (mid / 300) ** 1.76           # 空气的导热系数、运动粘度
    ra = 9.81 / mid * dT * size ** 3 / nu ** 2 * 0.707
    hot = room + dT
    return (0.54 if up else 0.27) * k / size * ra ** 0.25 + eps * 5.67e-8 * (hot * hot + room * room) * (hot + room)


def wind(speed: float, rise: float = 9.0, length: float = 0.0762, room: float = 298.15, eps: float = 0.9) -> float:
    """风顺着板吹（m/s）：平板层流的教科书公式 Nu = 0.664 Re^(1/2) Pr^(1/3)，加上辐射。"""
    hot = room + rise
    return 0.664 * math.sqrt(speed * length / 15.9e-6) * 0.707 ** (1 / 3) * 0.0263 / length + eps * 5.67e-8 * (hot * hot + room * room) * (hot + room)


def grid(lines, end: float, fine: float = 0.4, grow: float = 1.5, core: float = 4.0) -> list[float]:
    """0 到 end 的网格线：每一条材料的边界都在格线上；离中心 core 毫米以内每格不超过 fine，再往外越来越粗。"""
    pts = sorted({0.0, end} | {round(v, 6) for v in lines if 0 < v < end})
    keep = [pts[0]] + [b for a, b in zip(pts, pts[1:]) if b - a > 1e-4]
    out = [keep[0]]
    for a, b in zip(keep, keep[1:]):
        at = a
        while b - at > 1e-6:
            n = max(1, math.ceil((b - at) / (fine + (grow - 1) * max(0.0, at - core)) - 1e-9))
            at = b if n == 1 else at + (b - at) / n
            out.append(at)
    return out


@dataclass
class Result:
    rise: list[float]                  # 每个实心格子的温升，K
    name: list[str]
    lost: dict[str, float]             # 从哪种材料的表面散走多少瓦；"上面"、"下面"是两个合计
    cells: int
    rounds: int
    at: dict[tuple[int, int, int], int]           # (i, j, k) → 第几个格子，画图用
    axes: tuple[list[float], list[float], list[float]]

    def hot(self, name: str) -> float:
        return max(t for t, n in zip(self.rise, self.name) if n == name)


class Model:
    def __init__(self, xs, ys, zs):
        self.axes = (list(xs), list(ys), list(zs))
        self.boxes = []

    def box(self, x, y, z, k, watt: float = 0.0, name: str = "") -> None:
        self.boxes.append((x, y, z, k if isinstance(k, tuple) else (k, k, k), watt, name))

    def solve(self, h=None, tol: float = 5e-4) -> Result:
        size = [[(b - a) * 1e-3 for a, b in zip(v, v[1:])] for v in self.axes]                          # 每一格的边长，m
        mid = [[(a + b) / 2 for a, b in zip(v, v[1:])] for v in self.axes]
        (dx, dy, dz), (nx, ny, nz) = size, [len(s) for s in size]

        # 1. 每一格属于哪个盒子（后放的赢）
        owner = {}
        for m, (x, y, z, *_) in enumerate(self.boxes):
            I, J, K = ([i for i, c in enumerate(cs) if a < c < b] for cs, (a, b) in zip(mid, (x, y, z)))
            for k in K:
                for j in J:
                    for i in I:
                        owner[i, j, k] = m
        cells = sorted(owner, key=lambda c: (c[2], c[1], c[0]))
        at = {c: n for n, c in enumerate(cells)}

        # 2. 热源：盒子的功率按体积分给它的格子
        volume = [0.0] * len(self.boxes)
        for (i, j, k), m in owner.items():
            volume[m] += dx[i] * dy[j] * dz[k]
        heat = [self.boxes[owner[c]][4] * dx[c[0]] * dy[c[1]] * dz[c[2]] / volume[owner[c]] for c in cells]

        # 3. 相邻两格之间的热导（热阻的倒数），和顶面、底面到空气的那些面
        low, high, diag, faces = [[] for _ in cells], [[] for _ in cells], [0.0] * len(cells), []
        for n, (i, j, k) in enumerate(cells):
            kx, ky, kz = self.boxes[owner[i, j, k]][3]
            for c, area, half, axis in (((i + 1, j, k), dy[j] * dz[k], dx[i] / 2 / kx, 0), ((i, j + 1, k), dx[i] * dz[k], dy[j] / 2 / ky, 1), ((i, j, k + 1), dx[i] * dy[j], dz[k] / 2 / kz, 2)):
                if c in at:
                    g = area / (half + size[axis][c[axis]] / 2 / self.boxes[owner[c]][3][axis])
                    p = at[c]
                    high[n].append((p, g))
                    low[p].append((n, g))
                    diag[n] += g
                    diag[p] += g
            if k == 0:
                faces.append((n, dx[i] * dy[j], dz[k] / 2 / kz, False))
            if not any((i, j, m) in at for m in range(k + 1, nz)):                                       # 头顶上再没有别的东西
                faces.append((n, dx[i] * dy[j], dz[k] / 2 / kz, True))

        # 4. 解线性方程组；静止空气时按解出来的温度改 h，再解
        rise, last = [0.0] * len(cells), None
        for rounds in range(1, 40):
            total, out = diag[:], []
            for n, area, half, up in faces:
                g = area / (1 / (h[0 if up else 1] if h else air(rise[n], up)) + half)
                total[n] += g
                out.append(g)
            rise = conjugate(total, low, high, heat, rise)
            top = max(rise)
            if h or (last is not None and abs(top - last) < tol * top):
                break
            last = top
        lost = {"上面": 0.0, "下面": 0.0}
        for (n, _, _, up), g in zip(faces, out):
            nm = self.boxes[owner[cells[n]]][5]
            lost["上面" if up else "下面"] += g * rise[n]
            lost[nm] = lost.get(nm, 0.0) + g * rise[n]
        return Result(rise, [self.boxes[owner[c]][5] for c in cells], lost, len(cells), rounds, at, self.axes)


def conjugate(diag, low, high, b, x, eps: float = 1e-7) -> list[float]:
    """共轭梯度法解 A x = b。A 的对角线是 diag，别的元素是 -g，存在 low（编号比自己小的邻居）和 high（比自己大的）里。
    每一步先用一次“从头到尾、再从尾到头”的代入把残差改善一下（对称高斯-赛德尔预处理），几十步就够。"""
    N = range(len(b))
    inv = [1 / d for d in diag]

    def improve(r):
        z = [0.0] * len(r)
        for n in N:
            s = r[n]
            for m, g in low[n]:
                s += g * z[m]
            z[n] = s * inv[n]
        for n in reversed(N):
            s = 0.0
            for m, g in high[n]:
                s += g * z[m]
            z[n] += s * inv[n]
        return z

    def times(u):
        v = [d * a for d, a in zip(diag, u)]
        for n in N:
            un, s = u[n], 0.0
            for m, g in high[n]:
                s += g * u[m]
                v[m] -= g * un
            v[n] -= s
        return v

    def dot(u, v):
        return sum(p * q for p, q in zip(u, v))
    r = [p - q for p, q in zip(b, times(x))]
    z = improve(r)
    p, rz, goal = z, dot(r, z), eps * eps * dot(b, b)
    for _ in range(3000):
        if dot(r, r) <= goal:
            break
        q = times(p)
        a = rz / dot(p, q)
        x = [s + a * t for s, t in zip(x, p)]
        r = [s - a * t for s, t in zip(r, q)]
        z = improve(r)
        rz, old = dot(r, z), rz
        p = [s + rz / old * t for s, t in zip(z, p)]
    return x


# ───────────────────────── 两道有精确答案的题 ─────────────────────────
def slab(h: float = 500.0, k: float = 1.5, watt: float = 2.0) -> tuple[float, float]:
    """10 × 10 × 2 mm 的一块板，热从底面进去（最底下 0.01 mm 发热），只从顶面散走。返回（算出来的，精确的）最高温升。"""
    m = Model([0, 5, 10], [0, 5, 10], [0, 0.01] + [i / 10 for i in range(1, 21)])
    m.box((0, 10), (0, 10), (0, 2), k)
    m.box((0, 10), (0, 10), (0, 0.01), k, watt, "hot")
    area = 1e-4
    return m.solve(h=(h, 1e-9)).hot("hot"), watt * (1 / (h * area) + 2e-3 / (k * area))


def bessel(kind: str, n: int, x: float) -> float:
    """变形贝塞尔函数 I_n、K_n：用积分定义数值算（标准库里没有）。"""
    top = math.pi if kind == "I" else math.acosh(1 + 40 / x)
    f = (lambda t: math.exp(x * math.cos(t)) * math.cos(n * t) / math.pi) if kind == "I" else (lambda t: math.exp(-x * math.cosh(t)) * math.cosh(n * t))
    w = top / 2000
    return w / 3 * (f(0) + f(top) + sum((4 if i % 2 else 2) * f(i * w) for i in range(1, 2000)))


def disc(k: float = 18.0, t: float = 1.6, h: float = 10.0, big: float = 40.0, small: float = 4.0) -> tuple[float, float]:
    """直径 80 mm 的圆板（导热和有两层铜的电路板差不多），正中直径 8 mm 的地方发热 1 W，两面都散热。精确解是贝塞尔函数。"""
    m = math.sqrt(2 * h / (k * t * 1e-3))
    a, R = m * small * 1e-3, m * big * 1e-3
    q = 1 / (math.pi * (small * 1e-3) ** 2) / (2 * h)
    i0, i1, k0, k1 = bessel("I", 0, a), bessel("I", 1, a), bessel("K", 0, a), bessel("K", 1, a)
    I1, K1 = bessel("I", 1, R), bessel("K", 1, R)
    out, slope = i0 * K1 + k0 * I1, i1 * K1 - k1 * I1
    exact = q - q * slope / (i0 * slope - i1 * out)
    n = [i / 2 for i in range(int(2 * big) + 1)]
    model = Model(n, n, [0, t])                                                                          # 四分之一；圆边用台阶代替
    rows = [(y0, y1, math.sqrt(big ** 2 - ((y0 + y1) / 2) ** 2), math.sqrt(max(0, small ** 2 - ((y0 + y1) / 2) ** 2))) for y0, y1 in zip(n, n[1:])]
    width = [sum(b - a for a, b in zip(n, n[1:]) if (a + b) / 2 < s) for _, _, _, s in rows]
    for y0, y1, r, _ in rows:
        model.box((0, r), (y0, y1), (0, t), k)
    for (y0, y1, _, s), w in zip(rows, width):
        if w:
            model.box((0, s), (y0, y1), (0, t), k, 0.25 * w / sum(width), "src")
    return model.solve(h=(h, h)).hot("src"), exact


def main() -> int:
    ok = True
    for what, (got, want), limit in (("平板：一维导热加对流", slab(), 0.001), ("圆板：中间一小块发热（贝塞尔函数）", disc(), 0.01)):
        good = abs(got / want - 1) < limit
        ok &= good
        print(f"{'ok  ' if good else 'FAIL'}  {what}　算出来 {got:.3f} K，精确解 {want:.3f} K，差 {100 * (got / want - 1):+.2f}%")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
