"""给网页准备数据，打印一行 JSON。图和可以动手的部件只负责画。

    python3 webdata.py cells      三个单元每一层的图形，和从图形里认出来的晶体管
    python3 webdata.py broken     画错的小版图，和自己的检查器标出来的地方
    python3 webdata.py stack      每一层多高、多厚、最细多宽、隔多远
    python3 webdata.py wire       每一层的电阻、电容、过孔；延迟随长度的变化
"""
from __future__ import annotations

import csv
import json
import sys

import draw
import mini
import readgds
import recog
from kit import CELL_GDS, DATA, HERE, path
from readtech import METALS, VIAS, lef_layers, magic, rcx
from wire import delay, layer

SHOW = ["nwell", "diff", "tap", "nsdm", "psdm", "hvtp", "poly", "npc", "licon", "li1", "mcon", "met1"]
CELLS = ["inv_1", "nand2_1", "mux2_1"]


def cells() -> dict:
    lib = readgds.cells(path(CELL_GDS))
    num = {v: k for k, v in recog.NUM.items()}
    zh = {r["name"]: r["zh"] for r in csv.DictReader(open(DATA / "layers.csv", encoding="utf-8"))}
    out = {"layers": [[n, f"{recog.NUM[n][0]}/{recog.NUM[n][1]}", zh[n]] for n in SHOW], "cells": {}}
    for c in CELLS:
        shapes: dict = {n: [] for n in SHOW}
        for a, b, pts in readgds.flat(lib, "sky130_fd_sc_hd__" + c):
            if num.get((a, b)) in shapes:
                shapes[num[a, b]].append([round(v, 3) for p in pts for v in p])
        L, names = recog.layers(c)
        gates = [g.box() for g in (L["diff"] & L["poly"]).islands()]
        dev = [[k, w, n, s, g, d, *box] for (k, w, n, s, g, d), box in zip(recog.netlist(L, names), gates)]
        size = next(q for a, b, q in lib["sky130_fd_sc_hd__" + c]["polys"] if (a, b) == (236, 0))
        out["cells"][c] = {"w": max(x for x, _ in size), "h": max(y for _, y in size), "shapes": shapes, "fets": dev}
    return out


def broken() -> dict:
    out = {}
    for f in sorted((HERE / "broken").glob("*.txt")):
        rects, _ = draw.load(f)
        out[f.stem] = {"rects": [list(r[:5]) for r in rects], "bad": [[n, zh, *box] for n, zh, box in mini.check(rects)]}
    return out


def stack() -> dict:
    h, q = magic()["height"], lef_layers()
    rule = {r["rule"]: float(r["value"]) for r in csv.DictReader(open(DATA / "manual_rules.csv", encoding="utf-8")) if r["rule"] in ("poly.1a", "poly.2")}
    size = {"poly": (rule["poly.1a"], rule["poly.2"]), **{n: (q[n]["WIDTH"][0], q[n]["SPACING"][0]) for n in ["li1", *METALS]}}      # 少一个就报错，不许拿别的数顶替
    return {n: {"z": h[n][0], "t": h[n][1], "w": w, "s": s} for n, (w, s) in size.items()}


def wire() -> dict:
    q, out = lef_layers(), {"layers": {}, "lengths": [10, 20, 50, 100, 200, 500, 1000, 2000, 5000]}
    for m, v in zip(METALS, [None, *VIAS[1:]]):
        w, sq, less = layer(m)
        rows = rcx(m)[1]
        out["layers"][m] = {"w": w, "sq": sq, "less": round(less, 4), "pitch": q[m]["PITCH"][0], "near": 2 * (rows[0][1] + rows[0][2]), "alone": 2 * rows[-1][2], "via": q[v]["RESISTANCE"][0] if v else 0,
                            "ps": [round(delay(m, n, 1000, 5), 2) for n in out["lengths"]]}
    return out


if __name__ == "__main__":
    print(json.dumps({"cells": cells, "broken": broken, "stack": stack, "wire": wire}[sys.argv[1]](), ensure_ascii=False, separators=(",", ":")))
