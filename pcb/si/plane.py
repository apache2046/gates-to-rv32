"""铜平面里的回流电流，在格子上算。走线里流着 1 A，从走线的末端下到平面，再从平面回来：走哪条路？

平面切成 1 mm 的方格。每个格子里放一圈电流 ψ，绕着格子的四条边走；一条边上的电流，是它两侧两圈的差。
这样，流进每个交叉点的电流总等于流出的。每个格子一个方程：绕它走一圈，
    铜的电阻吃掉的电压 + 磁通变化感应出来的电压 = 0
频率低，电阻说了算；频率高，磁通说了算。
"""
import math
from operator import mul

D = 1e-3                                          # 一格 1 mm
RHO = 1.68e-8                                     # 铜的电阻率，Ω·m
INF = math.inf


def block(x, y, z, a, b):
    """电流均匀铺在 a × b 的一块上（中心在原点），在 (x, y, z) 处积出来的 1/r。"""
    s = 0.0
    for i, u in ((1, x + a / 2), (-1, x - a / 2)):
        for j, v in ((1, y + b / 2), (-1, y - b / 2)):
            p, q = math.hypot(u, z), math.hypot(v, z)
            t = (u * math.asinh(v / p) if p else 0.0) + (v * math.asinh(u / q) if q else 0.0)
            if z:
                t -= z * math.atan(u * v / (z * math.sqrt(u * u + v * v + z * z)))
            s += i * j * t
    return s


def mutual(m, n, z, w1, w2):
    """两段同方向、都是一格长的铜，互感多少亨。错开 m 格（沿电流）、n 格（横着），高度差 z，宽 w1、w2。"""
    spots = ((-0.7746, 5 / 18), (0.0, 8 / 18), (0.7746, 5 / 18))      # 高斯积分：九个点代表一整块
    return 1e-7 * D / w1 * sum(p * q * block(m * D + u * D / 2, n * D + v * w2 / 2, z, D, w1)
                               for u, p in spots for v, q in spots)


def steps(path):
    """折线经过的边：{(行, 列): ±1}，横的一份，竖的一份。path 是格点 (列, 行) 的列表。"""
    across, down = {}, {}
    for (i, j), (i1, j1) in zip(path, path[1:]):
        while i != i1:
            s = 1 if i1 > i else -1
            across[j, min(i, i + s)] = s
            i += s
        while j != j1:
            s = 1 if j1 > j else -1
            down[min(j, j + s), i] = s
            j += s
    return across, down


def patches(slot):
    """缝占的格子，按“连在一起”分成几块。"""
    left, out = set(slot), []
    while left:
        group, todo = [], [left.pop()]
        while todo:
            j, i = todo.pop()
            group.append((j, i))
            near = {(j + 1, i), (j - 1, i), (j, i + 1), (j, i - 1)} & left
            left -= near
            todo += near
        out.append(group)
    return out


class Plane:
    """nx × ny 格的平面，上方 h 处有一根宽 w 的走线。copper：平面的铜厚。单位都是米。
    slot：没有铜的格子 [(行, 列)]，可以是好几道缝。"""
    def __init__(self, nx, ny, h, w=0.35e-3, copper=35e-6, slot=()):
        self.nx, self.ny, self.rs, self.slot = nx, ny, RHO / copper, patches(slot)
        n = max(nx, ny) + 2
        self.k0, self.kh, self.kt = ([[mutual(i, j, z, a, b) for j in range(n)] for i in range(n)]
                                     for z, a, b in ((0.0, D, D), (h, D, w), (0.0, w, w)))
        k = self.k0                               # 两圈之间的互感：四条边对四条边
        side = [[2 * k[i][j] - k[i][abs(j - 1)] - k[i][j + 1] for j in range(n - 1)]
                for i in range(n - 1)]
        m = [[side[i][j] + side[j][i] for i in range(nx)] for j in range(ny)]
        self.rows = [r[:0:-1] + r for r in m]     # 左右对称，铺成一长条，用的时候截一段

    def flux(self, psi):
        """每个格子里穿过多少磁通：所有的圈都有份。"""
        nx, ny, out = self.nx, self.ny, []
        for j in range(ny):
            acc = [0.0] * nx
            for jj, p in enumerate(psi):
                r = self.rows[abs(j - jj)]
                acc = [a + sum(map(mul, r[nx - 1 - i:], p)) for i, a in enumerate(acc)]
            out.append(acc)
        return out

    def drop(self, psi):
        """绕每个格子走一圈，电阻吃掉多少电压。板外没有电流，ψ 当作 0。"""
        nx, ny, no = self.nx, self.ny, [0.0] * self.nx
        rows = [no, *psi, no]
        return [[self.rs * (4 * c[i] - a[i] - b[i] - (c[i - 1] if i else 0.0)
                            - (c[i + 1] if i + 1 < nx else 0.0)) for i in range(nx)]
                for a, c, b in zip(rows, rows[1:], rows[2:])]

    def outside(self, j, i):
        return not (0 <= j < self.ny and 0 <= i < self.nx)

    def tie(self, psi):
        """缝里没有铜，没有电流能横穿它：一道缝占的格子，ψ 都一样。开到板边的缝，ψ 和板外一样是 0。"""
        for group in self.slot:
            border = any(j in (0, self.ny - 1) or i in (0, self.nx - 1) for j, i in group)
            v = 0.0 if border else sum(psi[j][i] for j, i in group) / len(group)
            for j, i in group:
                psi[j][i] = v
        return psi

    def way(self, a, b):
        """从格点 a 到格点 b，不横穿缝的一条路（最短的一条，用广度优先搜索）。"""
        bare = {c for group in self.slot for c in group}
        seen, queue = {a: None}, [a]
        for i, j in queue:
            for x, y, one, two in ((i + 1, j, (j, i), (j - 1, i)), (i - 1, j, (j, i - 1), (j - 1, i - 1)),
                                   (i, j + 1, (j, i), (j, i - 1)), (i, j - 1, (j - 1, i), (j - 1, i - 1))):
                gone = all(c in bare or self.outside(*c) for c in (one, two))          # 两边都没有铜
                if 0 <= x <= self.nx and 0 <= y <= self.ny and (x, y) not in seen and not gone:
                    seen[x, y] = (i, j)
                    queue.append((x, y))
        path = [b]
        while path[-1] != a:
            path.append(seen[path[-1]])
        return path[::-1]

    def push(self, trace, back):
        """走线上的 1 A，和先假设的一条回路 back，在每个格子里造成的磁通和电压。"""
        nx, ny = self.nx, self.ny
        flux, volt = ([[0.0] * nx for _ in range(ny)] for _ in range(2))
        for path, k in ((trace, self.kh), (back, self.k0)):
            across, down = steps(path)
            for j in range(ny):
                for i in range(nx):
                    s = sum(c * (k[abs(a - i)][abs(b - j)] - k[abs(a - i)][abs(b - j - 1)])
                            for (b, a), c in across.items())
                    s += sum(c * (k[abs(b - j)][abs(a - i - 1)] - k[abs(b - j)][abs(a - i)])
                             for (b, a), c in down.items())
                    flux[j][i] += s
        for j in range(ny):
            for i in range(nx):
                volt[j][i] = self.rs * (across.get((j, i), 0) - across.get((j + 1, i), 0)
                                        + down.get((j, i + 1), 0) - down.get((j, i), 0))
        return flux, volt

    def solve(self, trace, f):
        """在频率 f（0 和 INF 也行）下解出每一圈的 ψ。电流先假设从任意一条路回来，ψ 会把它改对。"""
        back = self.way(trace[-1], trace[0]) if self.slot else trace[::-1]
        flux, volt = self.push(trace, back)
        if f == 0:
            b, full = volt, self.drop
        elif f == INF:
            b, full = flux, self.flux
        else:
            jw = 2j * math.pi * f
            b = [[v + jw * m for v, m in zip(p, q)] for p, q in zip(volt, flux)]

            def full(x):
                return [[v + jw * m for v, m in zip(p, q)] for p, q in zip(self.drop(x), self.flux(x))]
        psi = descend(lambda x: self.tie(full(x)), self.tie([[-v for v in r] for r in b]))
        return Flow(self, trace, back, psi, flux)


def descend(full, b, tol=1e-5):
    """共轭梯度法解 full(x) = b：一步一步走，每一步的方向和前面的都不重复。"""
    def dot(u, v):
        return sum(sum(map(mul, p, q)) for p, q in zip(u, v))
    x, r, p = [[0.0 * v for v in q] for q in b], b, b
    rr = first = dot(r, r)
    while rr and abs(rr) > tol * tol * abs(first):
        q = full(p)
        a = rr / dot(p, q)
        x = [[c + a * d for c, d in zip(u, v)] for u, v in zip(x, p)]
        r = [[c - a * d for c, d in zip(u, v)] for u, v in zip(r, q)]
        new = dot(r, r)
        p = [[c + new / rr * d for c, d in zip(u, v)] for u, v in zip(r, p)]
        rr = new
    return x


class Flow:
    """解出来的电流。across[行][列]、down[行][列]：每条边上的电流，总电流是 1。"""
    def __init__(self, plane, trace, back, psi, flux):
        nx, ny, (bx, by) = plane.nx, plane.ny, steps(back)
        self.plane, self.trace, self.back, self.psi, self.push = plane, trace, back, psi, flux
        pad = [0.0] * nx
        rows = [pad, *psi, pad]
        self.across = [[c - a + bx.get((j, i), 0) for i, (a, c) in enumerate(zip(rows[j], rows[j + 1]))]
                       for j in range(ny + 1)]
        self.down = [[a - c + by.get((j, i), 0) for i, (a, c) in enumerate(zip([0.0, *r], [*r, 0.0]))]
                     for j, r in enumerate(psi)]

    def ohms(self):
        """平面的电阻：1 A 流过，发多少瓦的热。"""
        return self.plane.rs * sum(abs(v) ** 2 for t in (self.across, self.down) for r in t for v in r)

    def henry(self):
        """整个回路的电感：先算“走线加假设的回路”，再加上 ψ 改掉的部分。"""
        k, total = self.plane, 0.0
        for here in range(2):                     # 横的边只和横的边有关系，竖的只和竖的
            t, b = steps(self.trace)[here], steps(self.back)[here]
            for p, q, kern in ((t, t, k.kt), (t, b, k.kh), (b, t, k.kh), (b, b, k.k0)):
                for (j, i), c in p.items():
                    for (jj, ii), cc in q.items():
                        m, n = (i - ii, j - jj) if here == 0 else (j - jj, i - ii)
                        total += c * cc * kern[abs(m)][abs(n)]
        seen = k.flux(self.psi)
        return total + sum(2 * (p.conjugate() * v).real + (p.conjugate() * m).real
                           for a, b, c in zip(self.psi, self.push, seen) for p, v, m in zip(a, b, c))

    def area(self):
        """整个回路在水平面上围出多大（平方米）：绕一圈，把“电流 × 横坐标 × 竖着走的一格”加起来。"""
        up = sum(c * i for (j, i), c in steps(self.trace)[1].items())
        return abs(up + sum(v * i for r in self.down for i, v in enumerate(r))) * D * D
