"""一张黑白图：有铜的地方是 1，没有的地方是 0。电路板的每一层都这样存。

一行像素是一个很长的整数，最左边的像素是最高位，所以按二进制打印出来就是图。
这样存有一个好处：&、|、~ 一次就算完一整行，几百万个像素的图，几毫秒就算好。

    a & b    两张图都有的地方          a | b    至少一张有的地方          a - b    a 有而 b 没有的地方
    a.grow(0.05)    每块铜往外胖 0.05 mm          a.shrink(0.05)    往里瘦 0.05 mm

坐标用毫米，原点在左下角，y 朝上，和送去工厂的文件一样。第 0 行是最上面一行。
"""
from __future__ import annotations

import math
import re
import struct
import zlib


class Bitmap:
    def __init__(self, w: float, h: float, res: int = 50, rows: list[int] | None = None):
        """w、h 是毫米；res 是每毫米几个像素。"""
        self.w, self.h, self.res = w, h, res
        self.W, self.H = round(w * res), round(h * res)
        self.rows = rows if rows is not None else [0] * self.H

    def new(self, rows: list[int] | None = None) -> "Bitmap":
        return Bitmap(self.w, self.h, self.res, rows)

    def full(self) -> "Bitmap":
        return self.new([(1 << self.W) - 1] * self.H)

    # ── 两张图放在一起算 ──
    def __and__(self, o):
        return self.new([a & b for a, b in zip(self.rows, o.rows)])

    def __or__(self, o):
        return self.new([a | b for a, b in zip(self.rows, o.rows)])

    def __sub__(self, o):
        return self.new([a & ~b for a, b in zip(self.rows, o.rows)])

    def __invert__(self):
        return self.full() - self

    def __bool__(self):
        return any(self.rows)

    # ── 涂黑一个多边形 ──
    def fill(self, pts: list[tuple[float, float]], dark: bool = True) -> None:
        """一行一行扫过去：算出这一行和哪些边相交，从左往右，第 1、2 个交点之间是里面，第 3、4 个之间也是里面……"""
        cross: dict[int, list[float]] = {}
        res, h, n = self.res, self.h, len(pts)
        for i in range(n):
            (xa, ya), (xb, yb) = pts[i - 1], pts[i]
            u0, v0, u1, v1 = xa * res, (h - ya) * res, xb * res, (h - yb) * res
            if v0 > v1:
                u0, v0, u1, v1 = u1, v1, u0, v0
            slope = (u1 - u0) / (v1 - v0) if v1 > v0 else 0
            for r in range(max(0, math.ceil(v0 - 0.5)), min(self.H, math.ceil(v1 - 0.5))):      # 像素的中心在里面才算
                cross.setdefault(r, []).append(u0 + (r + 0.5 - v0) * slope)
        W = self.W
        for r, us in cross.items():
            us.sort()
            bits = 0
            for a, b in zip(us[::2], us[1::2]):
                a, b = max(0, math.ceil(a - 0.5)), min(W, math.ceil(b - 0.5))
                if b > a:
                    bits |= ((1 << (b - a)) - 1) << (W - b)
            self.rows[r] = self.rows[r] | bits if dark else self.rows[r] & ~bits

    # ── 胖一圈、瘦一圈 ──
    def grow(self, r: float) -> "Bitmap":
        """每个 1 变成一个半径 r（毫米）的圆。"""
        R, out, one = r * self.res + 1e-6, [0] * self.H, (1 << self.W) - 1
        for dy in range(-int(R), int(R) + 1):
            dx = int(math.sqrt(R * R - dy * dy))
            for i, v in enumerate(self.rows):
                if v and 0 <= i + dy < self.H:
                    out[i + dy] |= smear(v, dx) & one
        return self.new(out)

    def shrink(self, r: float) -> "Bitmap":
        """没有铜的地方胖一圈，就是铜瘦一圈。"""
        return ~(~self).grow(r)

    # ── 看一看、数一数 ──
    def count(self) -> int:
        return sum(bin(v).count("1") for v in self.rows)

    def area(self) -> float:
        """黑的地方有多少平方毫米。"""
        return self.count() / self.res ** 2

    def runs(self, r: int) -> list[tuple[int, int]]:
        """第 r 行里连成一段一段的 1：[(从第几列, 到第几列之前), …]。"""
        return [m.span() for m in re.finditer("1+", format(self.rows[r], f"0{self.W}b"))] if self.rows[r] else []

    def pixel(self, x: float, y: float) -> tuple[int, int]:
        """这一点落在第几列、第几行。"""
        return min(self.W - 1, max(0, int(x * self.res))), min(self.H - 1, max(0, int((self.h - y) * self.res)))

    def __contains__(self, p: tuple[float, float]) -> bool:
        c, r = self.pixel(*p)
        return bool(self.rows[r] >> (self.W - 1 - c) & 1)

    def text(self, on: str = "#", off: str = "·") -> str:
        """用字符画出来。终端里一个字符的高大约是宽的两倍，所以隔一行取一行。"""
        return "\n".join(format(v, f"0{self.W}b").replace("1", on).replace("0", off) for v in self.rows[::2])


def smear(v: int, n: int) -> int:
    """v 里的每个 1 往左右各抹 n 位。每次把自己错开再叠一遍，长度翻倍，不用一位一位地移。"""
    have, want = 1, 2 * n + 1
    while have < want:
        k = min(have, want - have)
        v |= v << k
        have += k
    return v >> n


# ── 常用的几种形状，都变成多边形 ──
def circle(x: float, y: float, d: float, n: int = 48) -> list[tuple[float, float]]:
    return [(x + d / 2 * math.cos(2 * math.pi * k / n), y + d / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)]


def capsule(x0: float, y0: float, x1: float, y1: float, w: float, n: int = 24) -> list[tuple[float, float]]:
    """一支圆头的笔，粗 w，从一点画到另一点留下的痕迹。"""
    a = math.atan2(y1 - y0, x1 - x0)
    half = [a - math.pi / 2 + math.pi * k / n for k in range(n + 1)]
    return ([(x1 + w / 2 * math.cos(t), y1 + w / 2 * math.sin(t)) for t in half]
            + [(x0 - w / 2 * math.cos(t), y0 - w / 2 * math.sin(t)) for t in half])


# ── 存成 PNG ──
def save_png(path, layers: list[Bitmap], colors: list[str]) -> None:
    with open(path, "wb") as f:
        f.write(png(layers, colors))


def png(layers: list[Bitmap], colors: list[str]) -> bytes:
    """layers 从下往上叠，每层一种颜色；colors 比 layers 多一个，第一个是底色。"""
    one = layers[0]
    table = b"".join(bytes.fromhex(c.lstrip("#")) for c in colors)
    raw = bytearray()
    for r in range(one.H):
        line = bytearray(one.W)
        for k, b in enumerate(layers, 1):
            for x0, x1 in b.runs(r):
                line[x0:x1] = bytes([k]) * (x1 - x0)
        raw += b"\0" + line

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    head = struct.pack(">IIBBBBB", one.W, one.H, 8, 3, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"PLTE", table) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
