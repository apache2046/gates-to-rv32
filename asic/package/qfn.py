#!/usr/bin/env python3
"""一颗 QFN 焊在电路板上，结温比周围高多少？几何在这里，解方程在 heat.py。

    python3 -B qfn.py up5k            iCE40UP5K-SG48：和厂家公布的 37.1 K/W 对照
    python3 -B qfn.py table           十四组公布的 θJA，逐条对照。有几条对不上，也照样印出来
    python3 -B qfn.py pad             同一颗，底部焊盘不焊、过孔换几个、板子换一换
    python3 -B qfn.py ours            自己那颗裸片
    python3 -B qfn.py die             裸片从小到大
    python3 -B qfn.py grid            网格切细，结果还变不变
    python3 -B qfn.py one die=2.4 vias=9 solder=0 watt=0.5     自己配一组，打印 JSON

θJA = 结温升 / 功率，K/W。J 是结（junction，发热的那一薄层晶体管），A 是周围的空气（ambient）。
左右、前后都对称，所以只算四分之一：x = 0、y = 0 是镜面，热不穿过去；功率也只放四分之一。
板子照 JEDEC 的测试板：1.6 mm 厚，两层完整的铜平面，过孔 0.3 mm。平面离表面多深没有公布，取 0.35 mm。
过孔连到两层平面，这也是取的：有一份摘要说只连上面那层，那样算和公布值差得更多。
四周的脚和走线没有一条条画，把一排脚看成一种“顺着走热好、横着走热差”的材料，格子少三分之二。
"""
from __future__ import annotations

import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import bond
import shapes
from heat import Model, Result, grid, wind

# 导热系数 W/mK：铜、引线框架的铜合金、硅（热的时候）、焊锡、塑封料、FR-4 顺着板面和穿过板厚、空气
CU, FRAME_K, SI, TIN, MOLD, FR_XY, FR_Z, AIR = 390.0, 260.0, 120.0, 58.0, 0.9, 0.87, 0.31, 0.026
HALF = 38.1                                            # 板子的半边，mm
PLANE = 37.1                                           # 铜平面的半边
UP5K = dict(body=(7.0, 7.0), pad=(5.35, 5.35), die=(2.09, 2.51), die_t=0.254, side=12, vias=(4, 4), via=1.2, glue_k=0.25, glue=0.020)


def build(body=(7.0, 7.0), pad=(5.35, 5.35), die=(2.09, 2.51), die_t=0.254, side=12, vias=(4, 4), via=1.2, glue_k=0.25, glue=0.020, planes=2, solder=True, watt=1.0,
          fine=0.4, grow=1.5, pitch=0.5, lead_w=0.225, lead_l=0.4, height=0.85, through=None) -> Model:
    """through：在这个距离上多加一条网格线（画图时要从那里切开）。"""
    (bx, by), (px, py), (dx, dy) = ((v[0] / 2, v[1] / 2) for v in (body, pad, die))
    # 从下往上的高度：板底、下平面、上平面、表层铜、焊锡、底部焊盘和脚、胶、裸片、塑封顶
    z_low, z_up, z_cu, z_top = 0.35, 1.6 - 0.07 - 0.35 - 0.035, 1.6 - 0.07, 1.6
    z_tin = z_top + 0.05
    z_pad = z_tin + shapes.FRAME
    z_glue = z_pad + glue
    z_die = z_glue + die_t
    z_mold = z_tin + height
    row = side * pitch / 2                             # 一排脚占的半宽
    f = lead_w / pitch                                 # 一排里金属占几成
    mix, ser = (lambda a, b: f * a + (1 - f) * b), (lambda a, b: 1 / (f / a + (1 - f) / b))
    a = 0.3 * math.sqrt(math.pi) / 2                   # 圆过孔换成截面一样大的方柱
    ring = math.pi * (0.15 ** 2 - 0.125 ** 2)          # 孔壁上 25 µm 铜的截面积
    k_via = (ring * CU + (a * a - ring) * FR_Z) / (a * a)
    holes = [((i - (vias[0] - 1) / 2) * via, (j - (vias[1] - 1) / 2) * via) for i in range(vias[0]) for j in range(vias[1])] if planes else []
    holes = [(max(0, x - a / 2), x + a / 2, max(0, y - a / 2), y + a / 2) for x, y in holes if x > -1e-9 and y > -1e-9]

    extra = [through] if through else []
    xs = grid([dx, px, bx - lead_l, bx, row, bx + 25, PLANE, *extra] + [v for h in holes for v in h[:2]], HALF, fine, grow)
    ys = grid([dy, py, by - lead_l, by, row, by + 25, PLANE, *extra] + [v for h in holes for v in h[2:]], HALF, fine, grow)
    zs = [0.0]
    for z in (z_low, z_low + 0.035, z_up, z_up + 0.035, z_cu, z_top, z_tin, z_pad, z_glue, z_die - 0.02, z_die, z_mold):
        n = max(1, round((z - zs[-1]) / 0.2))
        zs += [zs[-1] + (z - zs[-1]) * (i + 1) / n for i in range(n)] if n > 1 else [z]
    m, X, Y = Model(xs, ys, zs), (0, HALF), (0, HALF)
    m.box(X, Y, (0, z_top), (FR_XY, FR_XY, FR_Z), name="板")
    for z in (z_low, z_up)[2 - planes:]:
        m.box((0, PLANE), (0, PLANE), (z, z + 0.035), CU, name="平面")
    m.box((0, px), (0, py), (z_cu, z_top), CU, name="板上的焊盘")
    m.box((bx - lead_l, bx + 25), (0, row), (z_cu, z_top), (mix(CU, FR_XY), ser(CU, FR_XY), mix(CU, FR_Z)), name="走线")
    m.box((0, row), (by - lead_l, by + 25), (z_cu, z_top), (ser(CU, FR_XY), mix(CU, FR_XY), mix(CU, FR_Z)), name="走线")
    m.box((0, bx), (0, by), (z_tin, z_mold), MOLD, name="塑封")
    for x, y, along in (((bx - lead_l, bx), (0, row), 0), ((0, row), (by - lead_l, by), 1)):
        m.box(x, y, (z_top, z_tin), mix(TIN, AIR), name="脚下的焊锡")
        k = mix(FRAME_K, MOLD), ser(FRAME_K, MOLD)
        m.box(x, y, (z_tin, z_pad), (k[along], k[1 - along], k[0]), name="脚")
    m.box((0, px), (0, py), (z_top, z_tin), TIN if solder else AIR, name="底部的焊锡")
    m.box((0, px), (0, py), (z_tin, z_pad), FRAME_K, name="底部焊盘")
    m.box((0, dx), (0, dy), (z_pad, z_glue), glue_k, name="胶")
    m.box((0, dx), (0, dy), (z_glue, z_die - 0.02), SI, name="裸片")
    m.box((0, dx), (0, dy), (z_die - 0.02, z_die), SI, watt / 4, name="结")
    for x0, x1, y0, y1 in holes:
        m.box((x0, x1), (y0, y1), (z_low, z_cu), (k_via / 2, k_via / 2, k_via), name="过孔")
    return m


def theta(speed: float = 0.0, watt: float = 1.0, **kw) -> tuple[float, Result]:
    """返回 θJA 和整个温度场。speed 是风速，m/s；0 是静止空气。"""
    h = wind(speed) if speed else None
    r = build(watt=watt, **kw).solve(h=(h, h) if h else None)
    return r.hot("结") / watt, r


def published(row: dict) -> dict:
    """theta.csv 的一行 → build 的参数。"""
    f = {k: float(v) for k, v in row.items() if k not in ("id", "who", "what")}
    return dict(body=(f["body_x"], f["body_y"]), pad=(f["pad_x"], f["pad_y"]), die=(f["die_x"], f["die_y"]), die_t=f["die_t"], side=int(f["leads"]), vias=(int(f["vias_x"]), int(f["vias_y"])), via=f["via_mm"],
                glue_k=f["glue_k"], glue=f["glue_t"], speed=f["wind"])


def job(kw: dict) -> dict:
    kw = dict(kw)
    watt = kw.get("watt", 1.0)
    t, r = theta(**kw)
    return dict(theta=t, top=r.lost.get("塑封", 0) * 4 / watt, balance=(r.lost["上面"] + r.lost["下面"]) * 4 / watt, cells=r.cells, pad=r.hot("底部焊盘") / watt, land=r.hot("板上的焊盘") / watt)


def many(cases: list[dict]) -> list[dict]:
    """几组同时算；默认四个进程，环境变量 JOBS 可以改。"""
    with ProcessPoolExecutor(int(os.environ.get("JOBS") or 4)) as pool:
        return list(pool.map(job, cases))


def our_die() -> tuple[float, float]:
    return bond.ours().die


PAD_CASES = [("照厂家说的焊", {}), ("底部焊盘没有焊上", dict(solder=False)), ("一个过孔也没有", dict(vias=(0, 0))), ("1 个过孔", dict(vias=(1, 1))), ("4 个", dict(vias=(2, 2), via=2.4)), ("9 个", dict(vias=(3, 3), via=1.6)),
             ("16 个", {}), ("36 个", dict(vias=(6, 6), via=0.85)), ("板子里没有铜平面", dict(planes=0)), ("没有平面，也没有焊", dict(planes=0, solder=False)), ("胶膜换成银胶", dict(glue_k=2.0, glue=0.025))]


def main(argv: list[str]) -> int:
    what, rest, js = (argv or [""])[0], [a for a in argv[1:] if a != "--json"], "--json" in argv
    if what == "up5k":
        t, r = theta(**UP5K)
        print(f"{r.cells} 个格子，{r.rounds} 轮　θJA = {t:.1f} K/W，厂家公布 37.1")
        print(f"散走的热 / 放进去的热 = {(r.lost['上面'] + r.lost['下面']) * 4:.4f}；从塑封体顶上走的只有 {100 * r.lost['塑封'] * 4:.1f}%")
        lid = r.rise[r.at[0, 0, max(k for i, j, k in r.at if i == j == 0)]]
        print(f"塑封体顶面正中升了 {lid:.1f} K，只比结温低 {t - lid:.1f} K：顶上不散热，所以顶上和里面差不多热")
        print("胶膜的导热系数没有公布：0.25 W/mK 是凑着这一个数取的，所以这一行不算预测；有风的两行才算")
    elif what == "table":
        rows = shapes.data("theta.csv")
        out = many([published(r) for r in rows])
        if js:
            print(json.dumps([dict(id=r["id"], who=r["who"], what=r["what"], theta=float(r["theta"]), ours=o["theta"]) for r, o in zip(rows, out)], ensure_ascii=False))
            return 0
        for r, o in zip(rows, out):
            print(f"{r['who']:<8} 公布 {float(r['theta']):5.1f}　算出来 {o['theta']:5.1f}　{100 * (o['theta'] / float(r['theta']) - 1):+4.0f}%　{r['what']}")
    elif what in ("pad", "ours", "die", "grid"):
        cases = {"pad": PAD_CASES, "ours": [(f"{our_die()[0]:.2f} × {our_die()[1]:.2f} mm 的裸片", dict(die=our_die())), ("同一颗，底部焊盘没有焊上", dict(die=our_die(), solder=False)), ("同一颗，只用 0.05 W", dict(die=our_die(), watt=0.05))],
                 "die": [(f"{a:g} mm", dict(die=(a, a))) for a in (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0)],
                 "grid": [(f"最细 {f} mm", dict(fine=f, grow=g)) for f, g in ((0.6, 1.8), (0.4, 1.5), (0.25, 1.35), (0.15, 1.25))]}[what]
        out = many([{**UP5K, **kw} for _, kw in cases])
        if js:
            print(json.dumps([dict(name=n, **o) for (n, _), o in zip(cases, out)], ensure_ascii=False))
            return 0
        for (n, _), o in zip(cases, out):
            print(f"θJA {o['theta']:5.1f} K/W　" + (f"{o['cells']} 格　" if what == "grid" else "") + n)
    elif what == "one":
        kw = dict(UP5K)
        for a in rest:
            k, v = a.split("=")
            kw.update({"die": dict(die=(float(v), float(v))), "vias": dict(vias=(round(math.sqrt(float(v))),) * 2, via=min(1.2, 4.6 / max(1, round(math.sqrt(float(v))) - 1))), "solder": dict(solder=v != "0"), "planes": dict(planes=int(v)),
                       "watt": dict(watt=float(v)), "speed": dict(speed=float(v)), "glue": dict(glue_k=float(v))}[k] if k in ("die", "vias", "solder", "planes", "watt", "speed", "glue") else sys.exit(f"不认识 {k}"))
        print(json.dumps(job(kw)))
    else:
        sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
