#!/usr/bin/env python3
"""把剖面画出来：终端里的字符画，或者 PNG。只用标准库。

颜色和书里别处一样：N 型源漏是青色，P 型是橙色，多晶硅红色，局部互连紫色，第 1 层金属蓝色。硅越浓颜色越实。
"""
from __future__ import annotations

import base64
import struct
import zlib
from math import log10
from pathlib import Path

from wafer import AIR, AL, CU, NIT, OX, POLY, PSG, RESIST, SI, TA, TIN, W, Wafer

RGB = {OX: (212, 223, 234), NIT: (143, 184, 168), POLY: (216, 65, 60), PSG: (232, 236, 214), W: (120, 128, 140), TIN: (143, 124, 240), AL: (47, 134, 234), CU: (201, 113, 63), TA: (74, 82, 96), RESIST: (240, 200, 160)}
CHAR = {AIR: " ", OX: "-", NIT: "=", POLY: "#", PSG: ":", W: "W", TIN: "T", AL: "A", CU: "C", TA: "t", RESIST: "o"}
WEIGHT = {AIR: 1.0, SI: 1.0, NIT: 2.0, POLY: 1.6, TA: 3.0, TIN: 1.6}  # 薄的层多算一点，不然一缩小就没了
# 硅的颜色：按浓度的对数在几个点之间过渡
N_TYPE = [(14.0, (178, 188, 201)), (17.8, (127, 159, 214)), (20.0, (31, 167, 155))]
P_TYPE = [(14.0, (178, 188, 201)), (17.6, (169, 196, 164)), (20.0, (227, 146, 35))]
LEVELS = 24                                                           # 每一型分多少级颜色


def silicon(level: float, kind) -> tuple[int, int, int]:
    level = min(max(level, kind[0][0]), kind[-1][0])
    for (a, p), (b, q) in zip(kind, kind[1:]):
        if level <= b:
            u = (level - a) / (b - a)
            return tuple(round(s + u * (t - s)) for s, t in zip(p, q))
    return kind[-1][1]


def shade(v: float) -> int:
    """净掺杂 → 调色板里的第几号（0 到 2 LEVELS - 1，前一半 N 型，后一半 P 型）。"""
    k = int(min(max((log10(abs(v) + 1) - 14) / 6, 0), 0.9999) * LEVELS)
    return k if v > 0 else LEVELS + k


PALETTE = [(0, 0, 0)] * 16 + [silicon(14 + 6 * (k + 0.5) / LEVELS, N_TYPE) for k in range(LEVELS)] + [silicon(14 + 6 * (k + 0.5) / LEVELS, P_TYPE) for k in range(LEVELS)]
for _m, _c in RGB.items():
    PALETTE[_m] = _c


def pixels(w: Wafer) -> list[bytes]:
    """每一列一串调色板号；硅按已经起作用的和刚打进去的杂质之和上色。"""
    out = []
    for c, a, b in zip(w.cols, w.doped, w.fresh):
        low = bytes(16 + shade(p + q) if m == SI else m for m, p, q in zip(c, a, b))
        out.append(low + bytes(c[w.z0:]))
    return out


def png(w: Wafer, lo: float = -1450, hi: float = 1750, left: float = 0, right: float = 0) -> bytes:
    """一格一个像素，从 lo 高到 hi 高，从 left 到 right（0 是到头）。没有东西的地方是透明的，深色、浅色的网页上都能看。"""
    a, b = max(0, w.z0 + w.k(lo)), min(w.nz, w.z0 + w.k(hi))
    cols = pixels(w)[w.k(left):w.k(right) or None]
    rows = b"".join(b"\0" + bytes(c[z] for c in cols) for z in range(b - 1, a - 1, -1))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", len(cols), b - a, 8, 3, 0, 0, 0)) + chunk(b"PLTE", bytes(v for c in PALETTE for v in c))
            + chunk(b"tRNS", b"\0") + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def text(w: Wafer, columns: int = 72, dz: float = 50, deep: float = 150) -> str:
    """字符画：一个字代表一小块，写上占得最多的那种材料。硅按类型写成 . n p，浓的写成 N P。硅只画到 deep 深。"""
    step, high = w.nx / columns, w.k(dz)
    rows = -(-(max(map(w.top, range(w.nx))) - w.z0) // high)          # 硅面以上有几行
    lines = []
    for z in range(w.z0 + (rows - 1) * high, w.z0 - w.k(deep) - 1, -high):
        line = ""
        for i in range(columns):
            xs = range(int(i * step), max(int((i + 1) * step), int(i * step) + 1))
            count: dict[int, float] = {}
            for x in xs:
                for m in w.cols[x][z:z + high]:
                    count[m] = count.get(m, 0) + WEIGHT.get(m, 1.2)
            m = max(count, key=count.get)
            line += _silicon_char(w, xs[len(xs) // 2], z + high // 2) if m == SI else CHAR[m]
        if lines or line.strip():
            lines.append(line.rstrip())
    return "\n".join(lines)


def _silicon_char(w: Wafer, x: int, z: int) -> str:
    z = min(z, w.z0 - 1)
    v = w.doped[x][z] + w.fresh[x][z]
    return "." if abs(v) < 5e15 else ("n" if v > 0 else "p") if abs(v) < 5e18 else ("N" if v > 0 else "P")


class Film:
    """每道工序存一张图，最后拼成一个网页。"""

    def __init__(self, folder: Path):
        self.folder, self.shots = Path(folder), []

    def shot(self, w: Wafer, step) -> None:
        self.shots.append((step.ident, step.title, png(w)))

    def page(self) -> Path:
        self.folder.parent.mkdir(parents=True, exist_ok=True)
        out = self.folder.with_suffix(".html")
        body = "".join(f'<figure><img src="data:image/png;base64,{base64.b64encode(p).decode()}"><figcaption>{i}　{t}（{k}）</figcaption></figure>' for i, (k, t, p) in enumerate(self.shots, 1))
        out.write_text('<!doctype html><meta charset="utf-8"><title>工艺流程</title><style>body{font:15px sans-serif;display:grid;grid-template-columns:repeat(auto-fill,minmax(480px,1fr));gap:18px;margin:20px}'
                       "figure{margin:0}img{width:100%;border:1px solid #ccc}</style>" + body, encoding="utf-8")
        return out
