#!/usr/bin/env python3
"""把两份小网表写成 data/*.json，给 small.py、练习和网页上的部件用：没有装版图工具的人也能跑。

    python3 export.py          （要装过版图工具：单元的宽和引脚的位置从它带的 LEF 里读）

add32.json   32 位加法器（circuits.py 的 add_tree），282 个单元
pair.json    寄存器堆里的两位、两个字：八个存储门，四个读口门，两行正好放满
array.json   寄存器堆里的八个字 × 八位，练习“用公式摆”用
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import circuits  # noqa: E402
import place as P  # noqa: E402
import rf  # noqa: E402
import rf_place as R  # noqa: E402
from pnr import ROW, SITE, widths  # noqa: E402

FROM = "单元的宽和引脚的位置取自 sky130_fd_sc_hd 的 LEF（SkyWater PDK，Apache-2.0）"
pins = lambda c: [[n, *(round(x, 3) for x in P.lef_pins()[c["type"]][q]), q] for q, (n,) in c["connections"].items()]


def save(name: str, d: dict) -> None:
    f = HERE / "data" / f"{name}.json"
    f.parent.mkdir(exist_ok=True)
    f.write_text(json.dumps({"note": FROM, **d}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{f.name}：{len(d['cells'])} 个单元，{f.stat().st_size:,} 字节")


m = circuits.get("add_tree")
b = P.Block(m, 10, 140)
hi, lev, _ = b.bits_levels()
ranks = {v: k for k, v in enumerate(sorted(set(lev.values())))}
save("add32", {"rows": b.rows, "sites": b.sites, "taps": b.taps, "cells": [[i, b.width(i), [p[:3] for p in pins(c)]] for i, c in m["cells"].items()],
               "ports": {n: [[round(x, 3), round(y, 3)] for x, y in xy] for n, xy in b.ports.items()}, "hint": {i: [hi[i], ranks[lev[i]]] for i in m["cells"]}})


def cut(words: range, bits: range, name: str, more: dict) -> None:
    """从寄存器堆里剪一片。剪断的线在边上留一个端点：选择线、写脉冲在左边，数据线在下边，读出的结果在下边。"""
    m, where = rf.build("aoi", "oai", "low")
    a, _ = R.word_rows(m, "qnr", "101", 0, 32, 2)
    keep = [i for i in a.fixed if where[i]["b"] in bits and where[i]["role"] in ("q", "n") and where[i]["w"] in words]
    keep += [i for i in a.fixed if where[i]["b"] in bits and where[i]["role"] == "r1" and 2 * where[i]["k"] - 2 in words]
    if "r2" in more:
        keep += [i for i in a.fixed if where[i]["b"] in bits and where[i]["role"] == "r2" and where[i]["k"] == words.start // 8 + 1]
    say = {}
    for i in keep:                                                        # 每根线起个读得懂的名字
        w, k, c = where[i], where[i]["k"], m["cells"][i]["connections"]
        if w["role"] in ("q", "n"):
            say |= {c["Y"][0]: f"x{w['w']}[{w['b']}] 的 {w['role']}", c["A2"][0]: f"x{w['w']} 的写脉冲", c["A1"][0]: f"第 {w['b']} 位的{'数据' if w['role'] == 'n' else '反相数据'}"}
        elif w["role"] == "r1":
            say |= {c["Y"][0]: f"读口 {w['p'] + 1} 第 {w['b']} 位，第 {k} 对", c["A1"][0]: f"x{2 * k - 2} 的选择线，读口 {w['p'] + 1}", c["B1"][0]: f"x{2 * k - 1} 的选择线，读口 {w['p'] + 1}"}
    ids = {n: k for k, n in enumerate(sorted({n for i in keep for (n,) in m["cells"][i]["connections"].values()}))}
    x0, r0 = min(a.fixed[i][1] for i in keep), min(a.fixed[i][0] for i in keep)
    cells = [[i, widths()[m["cells"][i]["type"]], [[ids[p[0]], *p[1:]] for p in pins(m["cells"][i])], m["cells"][i]["type"].split("__")[1]] for i in sorted(keep, key=lambda i: a.fixed[i][:2])]
    save(name, {"cells": cells, "names": {ids[n]: t for n, t in say.items() if n in ids}, "book": {i: [a.fixed[i][0] - r0, a.fixed[i][1] - x0, a.fixed[i][2]] for i in keep}, **{k: v for k, v in more.items() if k != "r2"}})


cut(range(10, 12), range(0, 2), "pair", {"rows": 2, "sites": 28})
cut(range(8, 16), range(24, 32), "array", {"rows": 8, "sites": 118, "taps": [[r, s] for r in range(8) for s in (0, 58, 116)], "r2": 1})
