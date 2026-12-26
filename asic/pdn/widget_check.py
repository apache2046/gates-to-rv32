#!/usr/bin/env python3
"""网页上的三个部件（pdn_grid、pdn_xtalk、pdn_em）用 JavaScript 把这里的程序又写了一遍。拿随机的参数让两边各算一次，逐个数对（make widgets）。
要有 Node.js；没有就跳过。最后各改坏一处，确认这个对照抓得住。只用标准库。"""
from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import em
import tech
import wires
from grid import HOFF, HPITCH, PAIR, PITCH, VOFF, VPITCH, WIDTH, Grid, cells
from mesh import Mesh

HERE = Path(__file__).resolve().parent
WIDGETS = HERE.parents[1] / "src" / "widgets"
BINS, RADIUS = 24, 45.0


def block() -> dict:
    """页面里给 pdn_grid 用的数据：电源网的每条轨道，沿 x 分成 24 格，每格里的单元一共取走多少微安。"""
    g = Grid("VPWR")
    x0, y0, x1, y1 = g.core
    rails = sorted(g.rails)
    at = {y: k for k, y in enumerate(rails)}
    ua = [[0.0] * BINS for _ in rails]
    for c in cells():
        ua[at[c["vpwr_y"]]][min(BINS - 1, int((c["x_um"] - x0) / (x1 - x0) * BINS))] += c["uA"]
    return {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "rails": rails, "uA": [[round(u, 2) for u in row] for row in ua], "rail": g.rails[rails[0]][2],
            "rs": [tech.R_SHEET[k] for k in ("met1", "met4", "met5")], "stack": round(tech.R_STACK, 6), "via4": tech.R_VIA["via4"], "viaMax": tech.I_VIA["via4"],
            "cut": tech.VIA4_CUT, "gap": tech.VIA4_GAP, "rim": tech.VIA4_RIM, "voff": VOFF, "vpitch": VPITCH, "hoff": HOFF, "hpitch": HPITCH, "space": round(PAIR - WIDTH, 3), "radius": RADIUS,
            "t4": [0.46, PITCH["met4"], 0.3, 0.3, 488], "t5": [1.7, PITCH["met5"], 1.6, 1.6, 135]}


def by_mesh(d: dict, o: dict) -> list[float]:
    """和部件同样的并格子的网，用 mesh.py 解：每一格低多少，加上最挤的通孔用掉几成。"""
    w, h, width = d["x1"] - d["x0"], d["y1"] - d["y0"], o["width"]
    g = Grid("VPWR", o["pitch"], width=width)
    m4, m5 = sorted(g.m4), sorted(g.m5)
    if o["pitch"] == 1 and width == WIDTH:                 # 版图里的坐标落在格点上，部件用的是没有取整的式子
        m4, m5 = [d["x0"] + VOFF + k * VPITCH for k in range(len(m4))], [d["y0"] + HOFF + k * HPITCH for k in range(len(m5))]
    else:
        m4, m5 = [d["x0"] + VOFF + k * VPITCH * o["pitch"] for k in range(len(m4))], [d["y0"] + HOFF + k * HPITCH * o["pitch"] for k in range(len(m5))]
    mid = [d["x0"] + (k + 0.5) * w / BINS for k in range(BINS)]
    m = Mesh()

    def chain(tag: str, at: list[float], ohm: float) -> None:
        for a, b in zip(at, at[1:]):
            m.res((tag, a), (tag, b), ohm * (b - a))
    spots = []
    for r, y in enumerate(d["rails"]):
        chain(f"a{r}", sorted({*mid, *m4}), d["rs"][0] / d["rail"])
        for b, x in enumerate(mid):
            m.pull((f"a{r}", x), d["uA"][r][b] * 1e-6)
            if math.hypot(x - d["x0"] - o["hot"][0] * w, y - d["y0"] - o["hot"][1] * h) <= RADIUS:
                spots.append((f"a{r}", x))
        for x in m4:
            m.res((f"a{r}", x), (f"b{x}", y), d["stack"])
    for s in spots:
        m.pull(s, o["mA"] * 1e-3 / len(spots))
    cuts = tech.via4_cuts(width)
    vias = [((f"b{x}", y), (f"c{y}", x)) for x in m4 for y in m5]
    for x in m4:
        chain(f"b{x}", sorted({*d["rails"], *m5}), d["rs"][1] / width)
    for a, b in vias:
        m.res(a, b, d["via4"] / cuts)
    on: dict[float, list[float]] = {y: [] for y in m5}
    for px, py in o["pads"]:
        on[min(m5, key=lambda q: abs(q - d["y0"] - py * h))].append(d["x0"] + px * w)
    for y in m5:
        chain(f"c{y}", sorted({d["x0"], d["x1"], *m4, *on[y]}), d["rs"][2] / width)
        for x in on[y]:
            m.pin((f"c{y}", x), 0.0)
    v = m.solve()
    return [-v[(f"a{r}", x)] for r in range(len(d["rails"])) for x in mid] + [max(abs(v[a] - v[b]) * cuts / d["via4"] * 1e3 / (d["viaMax"] * cuts) for a, b in vias)]


NODE = """const fs = require('fs'); global.window = { LAB_WIDGETS: {} };
for (const f of ['pdn_grid', 'pdn_xtalk', 'pdn_em']) eval(fs.readFileSync(process.argv[2] + '/' + f + '.js', 'utf8').replace(process.argv[3], process.argv[4]));
const W = window.LAB_WIDGETS, ask = JSON.parse(fs.readFileSync(0, 'utf8')), E = W.pdn_em.model;
console.log(JSON.stringify({
  grid: ask.grid.map(o => { const r = W.pdn_grid.model.run(ask.data, o); return [].concat(...r.drop, [r.via]); }),
  xtalk: ask.xtalk.map(o => { const r = W.pdn_xtalk.model.simulate(o); return [...r.v, ...r.a].filter((_, k) => k % 97 === 0); }),
  em: ask.em.map(([j, l, t, x, u, r]) => [E.push(j, t) / 1e13, E.spread(t) * 1e15, E.shape(x, u), E.crack(j, l, t, r) === null ? 0 : Math.log10(E.crack(j, l, t, r))]) }));
"""


def node(ask: dict, old: str = "", new: str = "") -> dict:
    """old → new：先把部件的源代码改坏一处。"""
    script = HERE / "build" / "widget_check.js"
    script.parent.mkdir(exist_ok=True)
    script.write_text(NODE, encoding="utf-8")
    r = subprocess.run(["node", str(script), str(WIDGETS), old, new], input=json.dumps(ask), stdout=subprocess.PIPE, universal_newlines=True)
    if r.returncode:
        sys.exit("node 出错")
    return json.loads(r.stdout)


def apart(a: list, b: list) -> float:
    """两串数最多差多少：和这一串里最大的数比。"""
    top = max(abs(x) for x in b) or 1.0
    return max(9.0 if x is None else abs(x - y) for x, y in zip(a, b)) / top if len(a) == len(b) else 9.0


def main() -> int:
    if not shutil.which("node") or not (WIDGETS / "pdn_grid.js").exists():
        print("跳过：没有 Node.js，部件里的算法没有和 Python 对")
        return 0
    rnd, d = random.Random(4), block()
    ask: dict = {"data": d, "grid": [], "xtalk": [], "em": []}
    for _ in range(10):
        ask["grid"].append({"pads": [[round(rnd.random(), 3), round(rnd.random(), 3)] for _ in range(rnd.randint(1, 6))], "pitch": rnd.choice([2, 1, 0.5, 0.25]), "width": rnd.choice([1.6, 3.2]),
                            "hot": [round(rnd.uniform(0.1, 0.9), 3), round(rnd.uniform(0.1, 0.9), 3)], "mA": rnd.choice([0, round(rnd.uniform(0.5, 10), 1)])})
        ask["xtalk"].append({"length": rnd.uniform(50, 1500), "gap": rnd.uniform(0.14, 1.7), "kv": rnd.randint(1, 16), "ka": rnd.randint(1, 16), "skew": rnd.uniform(-300, 600),
                             "v": rnd.choice([[0, 1], [1, 1], [0, 0], [1, 0]]), "a": rnd.choice([[0, 0], [0, 1], [1, 0]])})
        ask["em"].append([rnd.uniform(0.2, 5), rnd.uniform(2, 60), rnd.uniform(90, 250), rnd.random(), 10 ** rnd.uniform(-3, 0), rnd.uniform(0, 100)])
    want: dict = {"grid": [by_mesh(d, o) for o in ask["grid"]], "xtalk": [], "em": []}
    for o in ask["xtalk"]:
        _, v, a = wires.simulate(o["length"], o["gap"], o["kv"], o["ka"], tuple(o["v"]), tuple(o["a"]), o["skew"])
        want["xtalk"].append((v + a)[::97])
    for j, um, t, x, u, left in ask["em"]:
        s = em.crack_time(j * em.MA, um * 1e-6, t, left=left * 1e6)
        want["em"].append([em.push(j * em.MA, t) / 1e13, em.spread(t) * 1e15, em.series(x, u), 0 if s is None else math.log10(s)])
    limit, bad = {"grid": 1e-9, "xtalk": 1e-4, "em": 2e-3}, 0      # xtalk：表里的数四舍五入到四位；em：Python 这边是一步步仿真出来的
    got = node(ask)
    for k, w in want.items():
        miss = max(apart(a, b) for a, b in zip(got[k], w))
        bad += miss >= limit[k]
        print(f"  {'ok  ' if miss < limit[k] else '不对'}  pdn_{k}：{len(w)} 组随机参数，和 Python 最多差 {miss:.0e}")
    for k, old, new in (("grid", "a += p[k]", "a += 0"), ("xtalk", "tie(c, 2 * k + 2, 2 * k + 3, cc)", "tie(c, 2 * k + 2, 2 * k + 3, cc / 2)"), ("em", "var s = 0.5 - x", "var s = 0.5 - x / 2")):
        if k == "grid":
            old, new = "p[a] += p[k] * row[i][1] / sum", "p[a] += 0"
        miss = max(apart(a, b) for a, b in zip(node(ask, old, new)[k], want[k]))
        bad += miss < 1e-3
        print(f"  {'ok  ' if miss >= 1e-3 else '不对'}  故意改坏 pdn_{k}，{'被发现' if miss >= 1e-3 else '没有被发现'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
