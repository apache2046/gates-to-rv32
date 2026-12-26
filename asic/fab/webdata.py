#!/usr/bin/env python3
"""把这个目录算出来的东西打包成 JSON，给书里的图和部件用。平时用不到。

    python3 -B webdata.py widget                                 配方、掩膜、注入表、颜色：网页里的工艺部件用
    python3 -B webdata.py picture "改法" 最低 最高 从左 到右      改一处配方做一片，剖面的一块（nm），连同通电的结果
    python3 -B webdata.py ways                                   四种动作各两种做法的小剖面
    python3 -B webdata.py wafers 边长 | patterns                 撒了缺陷的晶圆
"""
from __future__ import annotations

import base64
import json
import random
import sys

import cell
import defects
import faults
import picture
import probe
import recipe
import wafer


def widget() -> dict:
    table = [[20 * i] + [round(v, 4) for e in ("B", "P", "As") for v in wafer.ranges(e, 20 * i)] for i in range(11)]
    return {"recipe": faults.BASE.read_text(encoding="utf-8"), "path": cell.PATH, "polys": cell.polygons(), "ranges": table, "palette": picture.PALETTE}


def shot(w, lo: float, hi: float, left: float = 0, right: float = 0) -> dict:
    png = picture.png(w, lo, hi, left, right)
    return {"png": base64.b64encode(png).decode(), "w": int.from_bytes(png[16:20], "big"), "h": int.from_bytes(png[20:24], "big")}


def one_picture(edit: str, lo: float, hi: float, left: float, right: float) -> dict:
    r = recipe.load(faults.BASE, edit)
    w = r.run()
    y, why = probe.truth(w, r)
    return {**shot(w, lo, hi, left, right), "y": y[0] + y[1], "why": why, "channel": probe.channel(w, probe.Places(r).gate_n, -1) * 5}


def ways() -> dict:
    """同一条线、同一道沟，两种刻法、两种铺法，和磨平前后。"""
    head = "wafer 700\nmask LINE 230-470\nmask HOLE 230-470\n== a\ndeposit SiO2 60\n"
    line = head + "deposit poly 160\nresist keep LINE 120\n"
    step = head + "deposit SiO2 160\nresist open HOLE 120\netch 160 SiO2\nstrip\n"
    recipes = {"dry": line + "etch 160 poly", "wet": line + "wet 160 poly", "all": step + "deposit Al 50", "top": step + "sputter Al 50", "rough": step + "deposit Cu 260", "flat": step + "deposit Cu 260\npolish stop SiO2"}
    return {k: shot(recipe.Recipe(t).run(), -60, 560) for k, t in recipes.items()}


def wafers(side: float) -> dict:
    n, out = round(defects.DENSITY * defects.AREA), {}
    for key, clumps in (("even", 0), ("clumps", defects.CLUMPS)):
        pts = defects.sprinkle(n, random.Random(1), clumps)
        out[key] = {"spots": [(round(x, 1), round(y, 1)) for x, y in pts], "dies": [[i, j, c] for (i, j), c in defects.hits(pts, side).items()]}
    return {"n": n, "side": side, **out}


def patterns() -> dict:
    return {k: [[i, j, c] for (i, j), c in defects.pattern(k).items()] for k in ("ring", "centre", "scratch", "repeat")}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["widget"]:
        got = widget()
    elif a[:1] == ["picture"] and len(a) == 6:
        got = one_picture(a[1], *map(float, a[2:]))
    elif a[:1] == ["ways"]:
        got = ways()
    elif a[:1] == ["wafers"]:
        got = wafers(float(a[1]))
    elif a[:1] == ["patterns"]:
        got = patterns()
    else:
        sys.exit(__doc__)
    print(json.dumps(got, ensure_ascii=False, separators=(",", ":")))
