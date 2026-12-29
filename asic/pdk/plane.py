"""一层图形当成一张黑白图：一格 0.005 µm，一行是一个大整数，第 i 位是 1 就是第 i 格有图形。查规则、认器件都用它。只用标准库。

    a & b   两层都有的地方        a | b   随便哪一层有的地方        a - b   只有 a 有的地方
    a.grow(d)       四面各长出 d 微米
    a.thin(w)       装不下一个 w × w 方块的地方：太细的地方
    a.gaps(s)       图形之间装不下 s × s 方块的地方：太近的地方
    a.islands()     连在一起的算一块，一块一块地给出来
"""
from __future__ import annotations

GRID = 0.005


def cells(v: float) -> int:
    return round(v / GRID)


class Plane:
    """x0、y0 是左下角（格）；nx 是一行多少格。"""

    def __init__(self, x0: int, y0: int, nx: int, rows: list[int]):
        self.x0, self.y0, self.nx, self.rows = x0, y0, nx, rows

    @classmethod
    def blank(cls, box: tuple[float, float, float, float], margin: float = 1.0) -> "Plane":
        """先留出一圈空白，免得图形长大以后出界。"""
        x0, y0, x1, y1 = cells(box[0] - margin), cells(box[1] - margin), cells(box[2] + margin), cells(box[3] + margin)
        return cls(x0, y0, x1 - x0, [0] * (y1 - y0))

    def new(self, rows) -> "Plane":
        return Plane(self.x0, self.y0, self.nx, list(rows))

    def paint(self, x0: float, y0: float, x1: float, y1: float) -> None:
        a, b = cells(x0) - self.x0, cells(x1) - self.x0
        bits = (1 << b) - (1 << a)
        for y in range(cells(y0) - self.y0, cells(y1) - self.y0):
            self.rows[y] |= bits

    def polygon(self, pts: list) -> None:
        """横平竖直的多边形：每一行看它和哪些竖边相交，两条两条地配对。"""
        edges = [(cells(a[0]) - self.x0, *sorted((cells(a[1]) - self.y0, cells(b[1]) - self.y0))) for a, b in zip(pts, pts[1:] + pts[:1]) if abs(a[0] - b[0]) < 1e-6]
        for y in range(min(e[1] for e in edges), max(e[2] for e in edges)):
            xs = sorted(x for x, lo, hi in edges if lo <= y < hi)
            for a, b in zip(xs[0::2], xs[1::2]):
                self.rows[y] |= (1 << b) - (1 << a)

    def __and__(self, o): return self.new(a & b for a, b in zip(self.rows, o.rows))
    def __or__(self, o): return self.new(a | b for a, b in zip(self.rows, o.rows))
    def __sub__(self, o): return self.new(a & ~b for a, b in zip(self.rows, o.rows))
    def __bool__(self): return any(self.rows)
    def inverse(self): return self.new(((1 << self.nx) - 1) & ~a for a in self.rows)

    def _spread(self, n: int, up: int) -> "Plane":
        """每一格往右、往上（up = 1）或者往左、往下（up = -1）抹开成 n × n 格。每一步把抹开的长度翻倍。"""
        full, rows, k = (1 << self.nx) - 1, list(self.rows), 1
        while k < n:
            d = min(k, n - k)
            rows = [r | (r << d if up > 0 else r >> d) & full for r in rows]
            far = [0] * d + rows[:-d] if up > 0 else rows[d:] + [0] * d
            rows = [a | b for a, b in zip(rows, far)]
            k += d
        return self.new(rows)

    def grow(self, d: float) -> "Plane":
        n = cells(d) + 1
        return self._spread(n, 1)._spread(n, -1)

    def thin(self, w: float) -> "Plane":
        """放得下 w × w 方块的地方，把方块全放上去；没有被盖住的，就是太细的地方。"""
        n = cells(w)
        fits = self.inverse()._spread(n, -1).inverse()                   # 方块的左下角可以放在哪些格
        return self - fits._spread(n, 1)

    def gaps(self, s: float) -> "Plane":
        return self.inverse().thin(s)

    def islands(self) -> list["Plane"]:
        """一块一块地给出来。每一行先切成一段一段，再和下一行重叠的段连起来。"""
        parts, last, father = [], [], []

        def root(k):
            while father[k] != k:
                k = father[k]
            return k
        for y, r in enumerate(self.rows):
            now = []
            while r:
                a = (r & -r).bit_length() - 1                            # 最低的 1 在哪一位
                b = (~(r >> a) & (r >> a) + 1).bit_length() - 1 + a      # 这一段连续的 1 到哪里为止
                bits = (1 << b) - (1 << a)
                r &= ~bits
                father.append(len(father))
                parts.append((y, bits))
                k = len(father) - 1
                for bits2, j in last:
                    if bits & bits2:
                        father[root(j)] = root(k)
                now.append((bits, k))
            last = now
        out = {}
        for k, (y, bits) in enumerate(parts):
            out.setdefault(root(k), self.new([0] * len(self.rows))).rows[y] |= bits
        return list(out.values())

    def area(self) -> float:
        return sum(bin(r).count("1") for r in self.rows) * GRID ** 2

    def box(self) -> tuple[float, float, float, float]:
        ys, every = [y for y, r in enumerate(self.rows) if r], 0
        for r in self.rows:
            every |= r
        return tuple(round(v * GRID, 4) for v in ((every & -every).bit_length() - 1 + self.x0, ys[0] + self.y0, every.bit_length() + self.x0, ys[-1] + 1 + self.y0))


def planes(rects: list, want: list[str]) -> dict[str, Plane]:
    """[(层, x0, y0, x1, y1, …)] → {层: Plane}，每一层的格子都对齐。"""
    box = [f(r[k] for r in rects) for k, f in ((1, min), (2, min), (3, max), (4, max))]
    out = {n: Plane.blank(tuple(box)) for n in want}
    for r in rects:
        if r[0] in out:
            out[r[0]].paint(*r[1:5])
    return out
