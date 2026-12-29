#!/usr/bin/env python3
"""寄存器堆的坐标：整齐的部分用公式算，边上的译码器和最后一级交给局部搜索。

    python3 rf_place.py 版图名 [--turn word|bit] [--spare 0] …       摆好、布线、量，结果在 asic/hand/build/pnr/<版图名>/

--turn word（默认）  一个字占一行。选择线、写脉冲横着走，数据线、读出的中间结果竖着走
--turn bit           一位占一行，方向正好相反。留着作对照：布不通，原因见书

一个字一行时，相邻两行的两个字合用读口的门：偶数行放读口 1 的，奇数行放读口 2 的。

    行 w+1   │ q n 口2 │ q n 口2 │ 合 │ q n 口2 │ q n 口2 │ …        q n 是一位存储，13 格一位
    行 w     │ q n 口1 │ q n 口1 │ 合 │ q n 口1 │ q n 口1 │ …        四位一段，段中间一个 nor4，八行里正好放下 4 位 × 2 口 = 8 个

阱接触也自己摆，每一行都放在同样的几列里（工具的摆法是相邻两行错开半格，会把列打歪）。
"""
from __future__ import annotations

import argparse
import itertools
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402,F401
import place as P  # noqa: E402
import pnr  # noqa: E402
import rf  # noqa: E402
from rf_time import LOOPS  # noqa: E402
from floor import slots  # noqa: E402  顺便给公共脚本加上“自己摆阱接触”
from pnr import ROW, SITE, widths  # noqa: E402


class Array(P.Block):
    """钉住整齐的部分，只让边上的单元动。"""

    def __init__(self, m: dict, rows: int, sites: int, pins: dict, taps: list, fixed: dict):
        keep, P.taps = P.taps, lambda *_: taps
        try:
            super().__init__(m, rows, sites, pins=pins, clock="clk", fixed=fixed)
        finally:
            P.taps = keep

    def case(self, name: str, **more) -> dict:
        return super().case(name, taps=self.taps, **more)


# ───────────── 一个字一行 ─────────────
ORDER = (1, 2, 0, 3)                                                    # 八个字一组，从下往上放哪一组


def word_rows(m: dict, cell: str = "qnr", flip: str = "010", spare: int = 0, side: int = 31, low: int = 1, mid: int = 1, last: bool = True) -> tuple[Array, dict]:
    """cell：一位里三个单元的次序，q n 是存储门，r 是读口的门；flip：各自要不要左右翻。
    spare：每一位多留几格空的；side：左边给译码器留几格；low：最下面留几行给数据线的驱动；mid：正中间留几行，和 x0 那半空的一行挨着，给读口的最后一级，
    这样每根读出来的竖线最长只有半个阵列高。返回（摆好的一块，译码器和最后一级的愿望）。"""
    fixed, taps, wish = {}, [], {}
    per = 13 + spare
    seg = 4 * per + 5 + 1                                                  # 四位、一个 nor4、一个阱接触
    sites = side + 8 * seg + last                                           # 最右边再来一列阱接触：离它 15 µm 以外的扩散区违反设计规则 LU.2、LU.3
    row_of = lambda w: low + 8 * ORDER.index(w // 8) + w % 8 + (mid if ORDER.index(w // 8) >= 2 else 0)
    half = low + 16                                                        # 中间那几行从这里开始
    for r in range(32 + low + mid):
        taps += [(r, side + k * seg) for k in range(8 + last)]
    where = {}
    for w in range(32):
        row, h = row_of(w), w // 8
        for k in range(8):                                                 # 第几段，从左数；第 31 位在最左边
            x = side + k * seg
            for j in range(4):
                b = 31 - 4 * k - j
                at = x + 1 + j * per + (5 if j >= 2 else 0)
                port = f"r1_b{b}_p{w % 2}_k{w // 2 + 1}"
                names = {"q": f"q_w{w}_b{b}", "n": f"n_w{w}_b{b}", "r": port}
                for c, f in zip(cell, flip):
                    if w or c == "r":
                        fixed[names[c]] = (row, at, int(f))
                    at += {"q": 4, "n": 4, "r": 5}[c]
                where[b] = side + k * seg + 1 + j * per + (5 if j >= 2 else 0) + 4
            # 段中间的 nor4：八行里依次是 口 1、口 2 交替，靠外的两位放在这一组的中间几行
            order = [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1), (3, 0), (3, 1)]
            j, p = order[w % 8]
            fixed[f"r2_b{31 - 4 * k - j}_p{p}_k{h + 1}"] = (row, x + 1 + 2 * per, 0)
    for i in m["cells"]:                                                   # 不整齐的部分：先给个愿望
        t = i.split("_")
        n = {x[0]: int(x[1:]) for x in t[1:] if x[1:].isdigit()}
        if t[0] in ("r3", "out", "d", "dn", "din"):
            wish[i] = (half if t[0] in ("r3", "out") else 0, where[n["b"]] + {0: -5, 1: 5}.get(n.get("p"), 0), 0)
        elif i not in fixed:
            four = lambda: row_of(4 * n["k"] - 4) + 2                      # 管四个字的，放在这四行中间
            y = {"wl": lambda: row_of(n["w"] & ~1) + n["p"], "g": lambda: row_of(n["w"]), "gi": lambda: row_of(n["w"]), "grp": four, "whn": four, "rhi": four}.get(t[0], lambda: half)()
            wish[i] = (y, side / 2, 0)
    side_pins = [f"raddr1[{k}]" for k in range(5)] + ["we", "clk"] + [f"waddr[{k}]" for k in range(5)] + [f"raddr2[{k}]" for k in range(5)]
    pins = {"left": slots(3 * (32 + low + mid), {n: 8 + 5 * k for k, n in enumerate(side_pins)}),
            "bottom": slots(sites, {f"{n}[{b}]": x + d for b, x in where.items() for n, d in (("rdata1", -3), ("wdata", 0), ("rdata2", 3))})}
    return Array(m, 32 + low + mid, sites, pins, taps, fixed), wish


# ───────────── 一位一行（对照） ─────────────
def bit_rows(m: dict, top: int = 2) -> tuple[Array, dict]:
    w = widths()
    wid = lambda i: 1 if i == "T" else w[m["cells"][i]["type"]]
    fixed, taps, sites = {}, [], 0

    def pair(b: int, k: int) -> list[str]:
        a = [f"q_w{k}_b{b}", f"n_w{k}_b{b}"] if k else []
        return [*a, f"r1_b{b}_p0_k{k // 2 + 1}", f"r1_b{b}_p1_k{k // 2 + 1}", f"n_w{k + 1}_b{b}", f"q_w{k + 1}_b{b}"]

    for b in range(32):
        g = [[*pair(b, 8 * h), *pair(b, 8 * h + 2), f"r2_b{b}_p0_k{h + 1}", "T", f"r2_b{b}_p1_k{h + 1}", *pair(b, 8 * h + 4), *pair(b, 8 * h + 6)] for h in range(4)]
        x = 0
        for i in [f"dn_b{b}", f"d_b{b}", *g[0], "T", *g[1], "T", f"r3_b{b}_p0", f"out_b{b}_p0", f"out_b{b}_p1", f"r3_b{b}_p1", "T", *g[2], "T", *g[3]]:
            if i == "T":
                taps.append((b, x))
            else:
                fixed[i] = (b, x, 0)
            x += wid(i)
        sites = max(sites, x)
    taps += [(r, x) for r in range(32, 32 + top) for q, x in taps if q == 0]
    wish = {}
    for i in m["cells"]:
        if i not in fixed:
            k = next((int(x[1:]) for x in i.split("_") if x[0] == "w" and x[1:].isdigit()), 16)
            wish[i] = (31 + top, k / 32 * sites, 0)
    rows = 32 + top
    pins = {"left": slots(rows, {f"wdata[{b}]": b + 0.5 for b in range(32)}), "right": slots(2 * rows, {f"rdata{p}[{b}]": 2 * b + p - 0.5 for b in range(32) for p in (1, 2)}),
            "top": [f"raddr1[{k}]" for k in range(5)] + ["we"] + [f"waddr[{k}]" for k in range(5)] + ["clk"] + [f"raddr2[{k}]" for k in range(5)]}
    return Array(m, rows, sites, pins, taps, fixed), wish


def crossings(a: Array) -> str:
    """横着、竖着各要多少线：每一行、每一列平均有几根线经过，和那里有几条轨道比。"""
    xy: dict[int, list] = {}
    for i, c in a.m["cells"].items():
        for q, (b,) in c["connections"].items():
            if isinstance(b, int):
                xy.setdefault(b, []).append(a.pin(i, q))
    for b, p in a.ports.items():
        xy.setdefault(b, []).extend(p[:1] if b in a.ports and len(p) == 1 else [])
    h = sum(max(x for x, _ in v) - min(x for x, _ in v) for v in xy.values())
    v = sum(max(y for _, y in v) - min(y for _, y in v) for v in xy.values())
    w, t = a.sites * SITE, a.rows * ROW
    return f"半周长合计 {(h + v) / 1000:.1f} mm：横线 {h / 1000:.1f} mm，每行平均 {h / w / a.rows:.1f} 根（可用轨道约 6 + 4）；竖线 {v / 1000:.1f} mm，每 13 格平均 {v / t / (a.sites / 13):.1f} 根（约 13 + 6）"


def finish(a: Array, wish: dict, moves: int = 8_000_000, seed: int = 1) -> Array:
    a.wish = wish
    a.start()
    a.search(moves, 12.0, 0.05, seed)
    return a


def best_cell(m: dict) -> tuple[str, str]:
    """一位里三个单元的次序和左右翻，48 种全试一遍，挑整齐部分线最短的。"""
    tries = []
    for cell in map("".join, itertools.permutations("qnr")):
        for flip in map("".join, itertools.product("01", repeat=3)):
            a, _ = word_rows(m, cell, flip)
            a.at = dict(a.fixed)
            nets: dict[int, list] = {}
            for i in a.fixed:
                if a.at[i][0] in range(9, 17):                              # 每八行一模一样，看一组就够
                    for q, (b,) in m["cells"][i]["connections"].items():
                        nets.setdefault(b, []).append(a.pin(i, q))
            tries.append((sum(max(x for x, _ in v) - min(x for x, _ in v) + max(y for _, y in v) - min(y for _, y in v) for v in nets.values()), cell, flip))
    tries.sort()
    return tries[0][1:]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--turn", default="word", choices=["word", "bit"])
    ap.add_argument("--spare", type=int, default=0)
    ap.add_argument("--side", type=int, default=31)
    ap.add_argument("--low", type=int, default=1)
    ap.add_argument("--mid", type=int, default=1)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--write", default="low")
    ap.add_argument("--size", nargs="*", default=[], metavar="名字=单元", help="换掉 rf.py 里 SIZE 的几项，如 g=nand2_1+inv_6 grp=nor2_2")
    ap.add_argument("--iters", type=int, default=40)
    ap.add_argument("--dry", action="store_true", help="只摆，不布线")
    ap.add_argument("--raw", action="store_true", help="头一版：写数据不加延迟单元，右边少一列阱接触。布得通，可是签核不过，保持时间也几乎没有富余")
    o = ap.parse_args()
    m, _ = rf.build("aoi", "oai", o.write, **dict(x.split("=") for x in o.size), **({"din": ""} if o.raw else {} if o.turn == "word" else {"d": "inv_4", "din": ""}))
    if o.turn == "word":
        cell, flip = best_cell(m)
        print(f"一位里的次序 {cell}，左右翻 {flip}")
        a = finish(*word_rows(m, cell, flip, o.spare, o.side, o.low, o.mid, not o.raw))
    else:
        a = finish(*bit_rows(m))
    print(f"{len(a.m['cells'])} 个单元，{a.rows} 行 × {a.sites} 格 = {a.sites * SITE:.1f} × {a.rows * ROW:.1f} µm = {a.sites * SITE * a.rows * ROW:.0f} µm²，填充 {100 * sum(map(a.width, a.m['cells'])) / (a.rows * a.sites):.1f}%")
    print(crossings(a))
    if not o.dry:
        r = pnr.run(a.case(o.name, period=4000, cts="own", sdc=LOOPS, activity=0.1, iters=o.iters, threads=o.threads, snap=True, drt="-drc_report_iter_step 5", limit=20000))
        print(pnr.HEAD)
        print(pnr.line(r))
