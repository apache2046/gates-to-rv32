#!/usr/bin/env python3
"""二维空间像：把反相器 inv_1 的多晶硅掩膜印到晶圆上，看拐角变圆、线头缩短；再让程序自己修掩膜（OPC）。

    python3 -B litho2d.py opc [轮数]            印一次，修几轮（默认 8），再印一次
    python3 -B litho2d.py opc 8 build/opc.json   把掩膜、印出来的轮廓和亮度存下来，书里的图用
    python3 -B litho2d.py check                 一条长直线，和 litho1d.py 算的比；再检查修正有没有用

单位是微米。光用 KrF（248 nm），镜头 NA 0.70，圆形光源 0.6：工厂真正用的设定没有公开，这是同一代设备常见的数。
没有 FFT：单元在平面上重复铺满，光就只往格子状的几百个方向折，镜头又只收得到其中正着来的那些，直接求和就行。
"""
from __future__ import annotations

import json
import sys
import time
from cmath import exp as cexp
from math import pi
from pathlib import Path

import cell
import litho1d

LAM, NA, SIGMA = litho1d.LIGHT["KrF"] / 1000, 0.70, 0.6
W, H = 1.38, 2 * 2.72                                       # 重复的一块：左右紧挨着同样的单元，上面一行是翻过来的


def rects(poly):
    """横平竖直的多边形切成矩形：按高度分成几条，每条里的竖边两两配对。"""
    ys = sorted({y for _, y in poly})
    out = []
    for y0, y1 in zip(ys, ys[1:]):
        mid = (y0 + y1) / 2
        xs = sorted(xa for (xa, ya), (xb, yb) in zip(poly, poly[1:] + poly[:1]) if xa == xb and min(ya, yb) < mid < max(ya, yb))
        out += [(a, y0, b, y1) for a, b in zip(xs[::2], xs[1::2])]
    return out


class Lens:
    def __init__(self, w: float = W, h: float = H, n: int = 15):
        self.w, self.h = w, h
        kx, ky = LAM / NA / w, LAM / NA / h                 # 相邻两级在镜头上隔多远（以 NA 为 1）
        self.mm, self.nn = int((1 + SIGMA) / kx), int((1 + SIGMA) / ky)
        self.points = []                                    # 光源上的每一点：(权重, 收得到哪些级)
        for sx, sy, weight in litho1d.source("circle", n, sigma=SIGMA):
            if sx < -1e-9 or (abs(sx) < 1e-9 and sy < -1e-9):
                continue                                    # 和它对称的那一点成的像一样，只算一半
            twice = 1 if abs(sx) < 1e-9 and abs(sy) < 1e-9 else 2
            got = [(m, k) for m in range(-self.mm, self.mm + 1) for k in range(-self.nn, self.nn + 1) if (sx + m * kx) ** 2 + (sy + k * ky) ** 2 <= 1]
            self.points.append((weight * twice, got))

    def orders(self, polys) -> dict[tuple[int, int], complex]:
        """掩膜的傅里叶系数。玻璃透光（1），图形是铬，不透光（0）；每个矩形的系数能直接写出来。"""
        def side(a, b, k, period):
            return (b - a) / period if k == 0 else (cexp(-2j * pi * k * b / period) - cexp(-2j * pi * k * a / period)) / (-2j * pi * k)
        ms, ks = range(-self.mm, self.mm + 1), range(-self.nn, self.nn + 1)
        c = {(m, k): 0j for m in ms for k in ks}
        for x0, y0, x1, y1 in (r for p in polys for r in rects(p)):
            fx, fy = [side(x0, x1, m, self.w) for m in ms], [side(y0, y1, k, self.h) for k in ks]
            for (m, k) in c:
                c[m, k] -= fx[m + self.mm] * fy[k + self.nn]
        c[0, 0] += 1
        return c

    def scan(self, c, x: float, y: float, d: tuple[int, int], steps) -> list[float]:
        """从 (x, y) 出发，沿横或竖的方向 d 走 steps 里的每一段距离，那里有多亮。"""
        across = d[0] != 0                                  # 横着走：y 不变，先把同一个 m 的各级加起来
        fixed, period, start, sign = (y, self.h, x, d[0]) if across else (x, self.w, y, d[1])
        far = self.nn if across else self.mm
        still = [cexp(2j * pi * k * fixed / period) for k in range(-far, far + 1)]
        period = self.w if across else self.h
        out = [0.0] * len(steps)
        for weight, got in self.points:
            part: dict[int, complex] = {}
            for m, k in got:
                move, stay = (m, k) if across else (k, m)
                part[move] = part.get(move, 0j) + c[m, k] * still[stay + far]
            for i, s in enumerate(steps):
                turn = cexp(2j * pi * (start + sign * s) / period)
                a = sum(q * turn ** j for j, q in part.items())
                out[i] += weight * (a.real * a.real + a.imag * a.imag)
        return out

    def grid(self, c, nx: int, ny: int, top: float) -> list[list[float]]:
        """0 到 top 高的一整张图，ny 行，每行 nx 个数。"""
        return [self.scan(c, 0.0, top * j / (ny - 1), (1, 0), [self.w * i / (nx - 1) for i in range(nx)]) for j in range(ny)]


def flipped(poly):
    """上面一行的单元，沿两行的交界线翻过去。"""
    return [(x, H - y) for x, y in reversed(poly)]


# ───────── 修掩膜：把每条边切成小段，哪一段印得不对就挪哪一段 ─────────
def fragments(poly, step: float = 0.12):
    """[(起点, 终点, 朝外的方向)]。拐角旁边切得短一些。"""
    out = []
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        length = abs(x1 - x0) + abs(y1 - y0)
        ux, uy = round((x1 - x0) / length), round((y1 - y0) / length)
        outward = (uy, -ux) if area > 0 else (-uy, ux)
        cuts = [0.0, length]
        if length >= 0.2:
            n = max(1, round((length - 0.16) / step))
            cuts = [0.0] + [0.08 + (length - 0.16) * i / n for i in range(n + 1)] + [length]
        out += [((x0 + ux * a, y0 + uy * a), (x0 + ux * b, y0 + uy * b), outward) for a, b in zip(cuts, cuts[1:])]
    return out


def inner_corners(poly):
    """往里凹的拐角。"""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
    return [b for a, b, c in zip(poly[-1:] + poly[:-1], poly, poly[1:] + poly[:1]) if ((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) * area < 0]


def rebuild(frags, moves):
    """每一段朝外挪 moves 那么多，再接成一个多边形。"""
    pts = []
    for k, ((a, b, d), s) in enumerate(zip(frags, moves)):
        a2, _, d2 = frags[(k + 1) % len(frags)]
        s2 = moves[(k + 1) % len(frags)]
        end, start = (b[0] + d[0] * s, b[1] + d[1] * s), (a2[0] + d2[0] * s2, a2[1] + d2[1] * s2)
        if d2 == d:                                         # 同一条边上的下一段：中间补一小截台阶
            pts += [end, start]
        else:                                               # 拐角：两条边延长到相交
            pts.append((start[0], end[1]) if d[0] == 0 else (end[0], start[1]))
    pts = [(round(x, 5), round(y, 5)) for x, y in pts]
    return [p for p, q in zip(pts, pts[1:] + pts[:1]) if p != q]


STEPS = [0.02 * k for k in range(-8, 9)]


def edge_error(lens, c, level: float, frag) -> float:
    """这一段的正中，印出来的边比设计往外多出多少微米；负数是缩进去了。"""
    a, b, d = frag
    v = lens.scan(c, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, d, STEPS)
    for s, p, q in zip(STEPS[1:], v, v[1:]):
        if p < level <= q:
            return s - 0.02 * (q - level) / (q - p)
    return -0.16 if v[-1] >= level else 0.16


def correct(lens, design, rounds: int, say=lambda *_: None):
    """返回 (修好的掩膜, 门槛)。每一轮：照现在的掩膜印一次，哪一段多出来就往回收七成，缩进去就往外推七成。"""
    c = lens.orders([design, flipped(design)])
    level = sum(lens.scan(c, x, 0.55, (1, 0), [0.0])[0] for x in (0.60, 0.75)) / 2      # 曝光量定到栅极中段印得正好
    frags, mask = fragments(design), design
    moves = [0.0] * len(frags)
    for r in range(rounds):
        c = lens.orders([mask, flipped(mask)])
        err = [edge_error(lens, c, level, f) for f in frags]
        say(r, err)
        # 错多少就改回七成；往里最多 50 nm，往外最多 75 nm，再多就碰到旁边的图形了
        moves = [min(max(m - 0.7 * e, -0.05), 0.075) for m, e in zip(moves, err)]
        mask = rebuild(frags, moves)
    return mask, level


def measure(lens, design, mask, level: float) -> dict[str, float]:
    """栅极中段多宽、两个线头离设计多远（正数是缩短）、各段边的误差。单位 nm。"""
    c = lens.orders([mask, flipped(mask)])
    fine = [0.001 * k for k in range(226)]
    wide = 0.0
    for sign in (-1, 1):                                    # 从栅极中线往左、往右走，到哪里变亮
        v = lens.scan(c, 0.675, 0.55, (sign, 0), fine)
        wide += next((s for s, q in zip(fine, v) if q >= level), fine[-1])
    ends = []
    for y, sign, want in ((0.40, -1, 0.105), (2.32, 1, 2.615)):
        v = lens.scan(c, 0.675, y, (0, sign), [0.002 * k for k in range(251)])
        ends.append(abs(want - y) - next((0.002 * k for k, q in enumerate(v) if q >= level), 0.5))
    err = [abs(edge_error(lens, c, level, f)) for f in fragments(design)]
    return {"width": 1000 * wide, "end_n": 1000 * ends[0], "end_p": 1000 * ends[1], "mean": 1000 * sum(err) / len(err), "worst": 1000 * max(err)}


def contour(img, level: float, top: float):
    """亮度等于 level 的线，一小段一小段地给出来：每个小方格里，看哪两条边被它穿过。"""
    ny, nx = len(img), len(img[0])
    dx, dy, out = W / (nx - 1), top / (ny - 1), []
    for j in range(ny - 1):
        for i in range(nx - 1):
            p = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            v = [img[b][a] for a, b in p]
            hit = []
            for k in range(4):
                a, b = v[k], v[(k + 1) % 4]
                if (a < level) != (b < level):
                    t, (xa, ya), (xb, yb) = (level - a) / (b - a), p[k], p[(k + 1) % 4]
                    hit.append((round((xa + t * (xb - xa)) * dx, 4), round((ya + t * (yb - ya)) * dy, 4)))
            out += [(a, b) for a, b in zip(hit[::2], hit[1::2])]
    return out


def opc(rounds: int, save: str = "") -> int:
    t0, lens, design = time.time(), Lens(), cell.polygons()["P1M"][0]
    print(f"多晶硅掩膜，{1000 * LAM:.0f} nm 的光，NA {NA:.2f}；栅极 150 nm 宽，k1 = {0.15 * NA / LAM:.2f}")
    print("修了几轮   没印出来的段   边的误差 nm：平均   最大")

    def say(r, err):
        seen = [abs(e) for e in err if abs(e) < 0.16]
        print(f"{r:5d} {len(err) - len(seen):12d} / {len(err)} {1000 * sum(seen) / len(seen):17.1f} {1000 * max(seen):8.1f}")
    mask, level = correct(lens, design, rounds, say)
    before, after = measure(lens, design, design, level), measure(lens, design, mask, level)
    print("\n                      照设计画     修过的掩膜")
    for name, key in (("栅极中段宽 nm", "width"), ("N 管一头缩短 nm", "end_n"), ("P 管一头缩短 nm", "end_p"), ("各段平均误差 nm", "mean"), ("各段最大误差 nm", "worst")):
        print(litho1d.pad(name, 18) + f"{before[key]:12.1f}{after[key]:15.1f}")
    print(f"  掩膜多边形的顶点{len(design):12d}{len(mask):15d}")
    c, bend = lens.orders([mask, flipped(mask)]), inner_corners(design)
    far = [f for f in fragments(design) if abs(edge_error(lens, c, level, f)) > 0.010]
    print(f"还差 10 nm 以上的有 {len(far)} 段，其中 {sum(f[0] in bend or f[1] in bend for f in far)} 段挨着内拐角。{time.time() - t0:.1f} s")
    if save:
        top, nx, ny = 2.72, 70, 137
        img = {k: lens.grid(lens.orders([m, flipped(m)]), nx, ny, top) for k, m in (("before", design), ("after", mask))}
        data = {"w": W, "h": top, "level": level, "design": design, "mask": mask, "image": [[round(v, 4) for v in r] for r in img["after"]],
                "before": contour(img["before"], level, top), "after": contour(img["after"], level, top)}
        Path(save).parent.mkdir(parents=True, exist_ok=True)
        Path(save).write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    return 0


def check() -> int:
    bad = 0

    def one(name, ok, text):
        nonlocal bad
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'}  {name}：{text}")
    lens = Lens(w=0.60, h=0.40, n=21)                       # 一条很长的竖线，每 600 nm 重复一次
    c = lens.orders([[(0.225, 0.0), (0.375, 0.0), (0.375, 0.40), (0.225, 0.40)]])
    got = lens.scan(c, 0.30, 0.13, (1, 0), [0.0, 0.05, 0.10, 0.20, 0.30])
    want = litho1d.image([0, 50, 100, 200, 300], litho1d.grating(150, 600), 600, 1000 * LAM, NA, litho1d.source("circle", 21, sigma=SIGMA))
    worst = max(abs(a - b) for a, b in zip(got, want))
    one("长直线，二维和一维算的亮度", worst < 1e-9, f"最多差 {worst:.1e}")
    lens, design = Lens(), cell.polygons()["P1M"][0]
    frags = fragments(design)
    one("一段也不挪，掩膜就是原来的图形", sum(abs(x1 - x0) * abs(y1 - y0) for x0, y0, x1, y1 in rects(rebuild(frags, [0.0] * len(frags)))) - sum((c - a) * (d - b) for a, b, c, d in rects(design)) < 1e-9, "面积一样")
    mask, level = correct(lens, design, 8)
    a, b = measure(lens, design, design, level), measure(lens, design, mask, level)
    one("修了 8 轮，平均误差", b["mean"] < a["mean"] / 5, f"{a['mean']:.1f} → {b['mean']:.1f} nm")
    one("线头缩短", abs(b["end_n"]) < 5 < a["end_n"], f"{a['end_n']:.0f} → {b['end_n']:.0f} nm")
    print("FAIL  litho2d" if bad else "PASS  litho2d")
    return 1 if bad else 0


if __name__ == "__main__":
    arg = sys.argv[1:]
    if arg[:1] == ["check"]:
        sys.exit(check())
    if arg[:1] == ["opc"]:
        sys.exit(opc(int(arg[1]) if len(arg) > 1 else 8, arg[2] if len(arg) > 2 else ""))
    sys.exit(__doc__)
