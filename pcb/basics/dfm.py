#!/usr/bin/env python3
"""这家工厂做得了我的板吗：从生产文件里量出最细、最窄、最小的地方，和各家公布的下限比。

    python3 dfm.py                    小板 count4
    python3 dfm.py core               四层板 core
    python3 dfm.py --where            每一项最小的地方在板上哪里
    python3 dfm.py --folder build/x   换一套文件（文件夹里要有 .gbrjob、Gerber、.drl、.d356）

各家的下限在 makers.csv，每一行写着出处和查阅的日期。只比几何尺寸；价钱、交期、阻抗不在这里。
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

from files import Files

HERE = Path(__file__).resolve().parent
RULES = {"width": "线宽", "gap": "两个网络的间距", "drill": "孔径", "via_ring": "过孔的铜环", "pad_ring": "插件孔的铜环",
         "edge": "铜到板边", "silk": "丝印的线宽", "bridge": "两个开窗之间的阻焊"}


# ───────────────────────── 量 ─────────────────────────
def strokes(shape) -> list[tuple]:
    """把一个图形拆成“一段线，胖 r”：走线是中心线和半个线宽，圆是一个点和半径，其余的是一圈没有粗细的边。"""
    if shape.kind == "draw":
        return [(*a, *b, shape.size / 2) for a, b in zip(shape.at, shape.at[1:])]
    if shape.size:
        return [(*shape.at, *shape.at, shape.size / 2)]
    return [(*p[i - 1], *p[i], 0.0) for p in shape.parts for i in range(len(p))]


def apart(p: tuple, q: tuple) -> float:
    """两段胖线之间的空隙。"""
    (ax, ay, bx, by, r), (cx, cy, dx, dy, s) = p, q

    def side(x0, y0, x1, y1, x, y):
        return (x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)

    def dot(x, y, x0, y0, x1, y1):                                     # 一个点到一段线
        n = (x1 - x0) ** 2 + (y1 - y0) ** 2
        t = max(0.0, min(1.0, ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / n)) if n else 0.0
        return math.hypot(x - x0 - t * (x1 - x0), y - y0 - t * (y1 - y0))
    if side(ax, ay, bx, by, cx, cy) * side(ax, ay, bx, by, dx, dy) < 0 and side(cx, cy, dx, dy, ax, ay) * side(cx, cy, dx, dy, bx, by) < 0:
        return 0.0                                                     # 两段线交叉
    return min(dot(ax, ay, cx, cy, dx, dy), dot(bx, by, cx, cy, dx, dy), dot(cx, cy, ax, ay, bx, by), dot(dx, dy, ax, ay, bx, by)) - r - s


def far(s: tuple, t: tuple) -> float:
    """两段胖线的外框隔多远：算起来快，而且不会比真的空隙大。"""
    return max(min(s[0], s[2]) - max(t[0], t[2]), min(t[0], t[2]) - max(s[0], s[2]),
               min(s[1], s[3]) - max(t[1], t[3]), min(t[1], t[3]) - max(s[1], s[3])) - s[4] - t[4]


def closest(items: list[tuple], reach: float = 0.4) -> tuple:
    """items 是 [(主人, 一段胖线), …]。找出主人不同、挨得最近的两段：(空隙, 主人, 主人, x, y)。
    把板面分成小格，只比同一格里的；超过 reach 毫米的就当作“够远了”。"""
    cells: dict = {}
    for owner, s in items:
        r = s[4] + reach / 2
        for i in range(math.floor((min(s[0], s[2]) - r) / reach), math.floor((max(s[0], s[2]) + r) / reach) + 1):
            for j in range(math.floor((min(s[1], s[3]) - r) / reach), math.floor((max(s[1], s[3]) + r) / reach) + 1):
                cells.setdefault((i, j), []).append((owner, s))
    best = (reach, "", "", 0.0, 0.0)
    for group in cells.values():
        if len({o for o, _ in group}) > 1:
            for k, (o, s) in enumerate(group):
                for q, t in group[k + 1:]:
                    if o != q and far(s, t) < best[0]:
                        d = apart(s, t)
                        if 1e-6 < d < best[0]:                         # 叠在一起的不算（开窗常常这样）
                            best = (d, o, q, (s[0] + t[0]) / 2, (s[1] + t[1]) / 2)
    return best


def measure(art: Files) -> dict[str, tuple[float, str]]:
    """每一项的最小值，和它在哪里。"""
    out: dict[str, tuple[float, str]] = {}

    def least(key: str, value: float, where: str) -> None:
        if key not in out or value < out[key][0] - 1e-9:
            out[key] = (value, where)
    border = [("板边", (*t[:4], 0.0)) for s in art.shapes("Profile") for t in strokes(s)]
    for f in art.copper():
        shapes, layer = art.shapes(f), f.split(",")[1]
        for s in shapes:
            if s.kind == "draw":
                least("width", s.size, f"{layer} 层，{s.net}")
        d, a, b, x, y = closest([(s.net, t) for s in shapes for t in strokes(s)])
        least("gap", d, f"{layer} 层 ({x:.1f}, {y:.1f}) 附近，{a} 和 {b}")
        d, *_, x, y = closest([("铜", t) for s in shapes for t in strokes(s)] + border, 0.8)
        least("edge", d, f"{layer} 层 ({x:.1f}, {y:.1f}) 附近")
        for x, y, d in art.holes:                                      # 铜环：从孔边到焊盘的边
            pads = [s for s in shapes if s.kind == "flash" and math.hypot(s.at[0] - x, s.at[1] - y) < 0.01]
            if pads:
                ring = max(s.size / 2 or min(apart((x, y, x, y, 0.0), t) for t in strokes(s)) for s in pads) - d / 2
                least("via_ring" if any(s.func == "ViaPad" for s in pads) else "pad_ring", ring, f"{layer} 层 ({x:.1f}, {y:.1f}) 的孔")
    x, y, d = min(art.holes, key=lambda h: h[2])
    least("drill", d, f"({x:.1f}, {y:.1f})")
    for side in ("Top", "Bot"):
        for s in art.shapes(f"Legend,{side}"):
            if s.kind == "draw":
                least("silk", s.size, f"({s.at[0][0]:.1f}, {s.at[0][1]:.1f}) 起的一笔")
        d, *_, x, y = closest([(k, t) for k, s in enumerate(art.shapes(f"SolderMask,{side}")) for t in strokes(s)])
        least("bridge", d, f"({x:.1f}, {y:.1f}) 附近")
    return out


# ───────────────────────── 比 ─────────────────────────
def makers(layers: int) -> list[dict]:
    with open(HERE / "makers.csv", encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(t for t in f if not t.startswith("#")) if int(r["layers"]) == layers]


def judge(size: dict, maker: dict) -> list[str]:
    """哪几项比这一家的下限还小。差不到 1 µm 的不算。"""
    return [k for k in RULES if k in size and size[k][0] < float(maker[k]) - 0.001]


def verdict(bad: list[str]) -> str:
    hard = [RULES[k] for k in bad if k != "silk"]                      # 丝印细了不退单，只是印出来看不清
    return "要改了才收：" + "、".join(hard) if hard else "能做" + ("，丝印的细线印出来会糊" if bad else "")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", nargs="?", default="count4")
    ap.add_argument("--folder", default="")
    ap.add_argument("--where", action="store_true")
    a = ap.parse_args()
    art = Files(a.board, 20, Path(a.folder) if a.folder else None)
    size, them = measure(art), makers(len(art.copper()))

    def pad(t: str, n: int) -> str:
        return t + "　" * (n - len(t))
    if a.where:
        for k in size:
            print(f"{pad(RULES[k], 9)} {size[k][0]:.3f} mm　{size[k][1]}")
        return 0
    print(f"{art.name}，{len(art.copper())} 层板。最小的地方，单位 mm；打叉的比这一家的下限还小")
    print(f"{pad('', 9)}  我们的  " + "".join(f"{m['maker']:<11}" for m in them))
    for k, what in RULES.items():
        cells = [f"{float(m[k]):.4g}" + (" ✗" if k in judge(size, m) else "") for m in them]
        print(f"{pad(what, 9)} {size[k][0]:7.3f}  " + "".join(f"{c:<11}" for c in cells))
    for m in them:
        print(f"{m['maker']:<10}{verdict(judge(size, m))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
