#!/usr/bin/env python3
"""网页上的两个部件（pdk_layers、pdk_wire）用 JavaScript 又写了一遍这里的算法。拿随机的参数让两边各算一次，逐个对。
要有 Node.js；没有就跳过。最后各改坏一处，确认这个对照抓得住。只用标准库。"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys

import recog
import webdata
from kit import B, ROOT
from readtech import METALS
from wire import delay

WIDGETS = ROOT / "src" / "widgets"
NODE = """const fs = require('fs'); global.window = { LAB_WIDGETS: {} };
for (const f of ['pdk_layers', 'pdk_wire']) eval(fs.readFileSync(process.argv[2] + '/' + f + '.js', 'utf8').replace(process.argv[3], process.argv[4]));
const W = window.LAB_WIDGETS, ask = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify({
  wire: ask.wire.map(a => W.pdk_wire.model.wire(ask.q, ...a).ps),
  spots: ask.spots.map(([c, x, y]) => W.pdk_layers.model.at(ask.cells[c], x, y).filter(n => ask.use.includes(n)).sort().join(' ')) }));
"""


def node(ask: dict, old: str = "", new: str = "") -> dict:
    B.mkdir(exist_ok=True)
    (B / "widget_check.js").write_text(NODE, encoding="utf-8")
    r = subprocess.run(["node", str(B / "widget_check.js"), str(WIDGETS), old, new], input=json.dumps(ask), stdout=subprocess.PIPE, universal_newlines=True)
    if r.returncode:
        sys.exit("node 出错")
    return json.loads(r.stdout)


def main() -> int:
    if not shutil.which("node") or not (WIDGETS / "pdk_wire.js").exists():
        print("跳过：没有 Node.js，部件里的算法没有和 Python 对")
        return 0
    rnd, d = random.Random(5), webdata.cells()
    use = [n for n in webdata.SHOW if n in recog.USE]
    ask = {"q": webdata.wire()["layers"], "cells": d["cells"], "use": use, "spots": [], "wire": [[rnd.choice(METALS), rnd.uniform(10, 5000), rnd.uniform(100, 10000), 5, rnd.random() < 0.5] for _ in range(60)]}
    want = {"wire": [delay(*a) for a in ask["wire"]], "spots": []}
    planes = {c: recog.layers(c)[0] for c in webdata.CELLS}
    for _ in range(300):
        c = rnd.choice(webdata.CELLS)
        x, y = (rnd.randrange(1, int(d["cells"][c][k] / 0.005) - 1) * 0.005 + 0.0025 for k in ("w", "h"))      # 格子的正中间，不落在边上
        ask["spots"].append([c, x, y])
        on = []
        for n in use:
            p = planes[c][n]
            if p.rows[int(y / 0.005) - p.y0] >> (int(x / 0.005) - p.x0) & 1:
                on.append(n)
        want["spots"].append(" ".join(sorted(on)))

    def wrong(got: dict) -> tuple[int, int]:
        return sum(abs(a - b) > 1e-6 * b + 2e-3 * b for a, b in zip(got["wire"], want["wire"])), sum(a != b for a, b in zip(got["spots"], want["spots"]))
    a, b = wrong(node(ask))
    print(f"{'ok  ' if not a else 'FAIL'}  pdk_wire：60 组随机参数，和 Python 差得多的有 {a} 组")
    print(f"{'ok  ' if not b else 'FAIL'}  pdk_layers：300 个随机的位置，和 Python 不一样的有 {b} 个")
    c, e = wrong(node(ask, "0.38 * r * c + ", ""))[0], wrong(node(ask, "c = !c", "c = true"))[1]
    print(f"{'ok  ' if c else 'FAIL'}  故意改坏 pdk_wire，{'被发现' if c else '没有被发现'}")
    print(f"{'ok  ' if e else 'FAIL'}  故意改坏 pdk_layers，{'被发现' if e else '没有被发现'}")
    return int(bool(a or b or not c or not e))


if __name__ == "__main__":
    sys.exit(main())
