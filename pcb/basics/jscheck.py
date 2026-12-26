#!/usr/bin/env python3
"""网页上的部件把这里的几段程序用 JavaScript 又写了一遍。用 node 把它们跑起来，和 Python 这边逐项比。

没有 node，或者这个文件夹被单独拿出来（旁边没有 src/widgets），就跳过。
"""
from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import copper
import etest
import factory
import stackup
import webdata
from files import Files

HERE = Path(__file__).resolve().parent
SRC, BUILD = HERE.parents[1] / "src" / "widgets", HERE / "build"
HEAD = """const fs = require('fs'); global.window = {}; global.LAB = {};
for (const f of ['pcb_lib', process.argv[3]]) (0, eval)(fs.readFileSync(process.argv[2] + '/' + f + '.js', 'utf8').replace(process.argv[5] || '\\u0000', process.argv[6] || ''));
const PCB = window.PCB, W = window.LAB_WIDGETS || {}, IN = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
"""


def node(widget: str, body: str, given, spoil: tuple[str, str] = ("", "")):
    BUILD.mkdir(exist_ok=True)
    run, data = BUILD / f"{widget}_test.js", BUILD / f"{widget}_in.json"
    run.write_text(HEAD.replace("global.window = {};", "global.window = {}; global.PCB = undefined;") + body, encoding="utf-8")
    data.write_text(json.dumps(given), encoding="utf-8")
    p = subprocess.run(["node", str(run), str(SRC), widget, str(data), *spoil], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(p.stdout[-1500:])
    return json.loads(p.stdout)


def plant(say) -> None:
    """工厂：正常的，少一道的，对调相邻两道的，钻偏的，蚀刻多一点少一点的，再加十种随便打乱的。"""
    res, base = 20, list(factory.STEPS)
    ways = [(base, 0.0, 30.0)] + [([t for t in base if t != n], 0.0, 30.0) for n in base]
    ways += [(base[:k] + [base[k + 1], base[k]] + base[k + 2:], 0.0, 30.0) for k in range(11)]
    ways += [(base, d / 100, 30.0) for d in (10, 20, 25, 30, 35, 40, 50, 60)] + [(base, 0.0, float(u)) for u in (10, 25, 60, 120, 250, 300, 400)]
    rnd = random.Random(5)
    ways += [(rnd.sample(base, 12), 0.0, 30.0) for _ in range(10)]
    art, want = Files(res=res), []
    for order, dx, um in ways:
        b = factory.make(art, order, (dx, 0.0), um)
        r = factory.test(b)
        want.append([factory.look(b), sorted(r.opens), sorted(r.shorts), len(r.blind), r.points, [q.count() for q in factory.everything(b)]])
    body = """const M = W.pcb_plant.model, art = PCB.open(IN.board), n = a => a.reduce((x, y) => x + y, 0);
console.log(JSON.stringify(IN.ways.map(w => { const b = M.make(art, w[0], {dx: w[1], um: w[2]}), r = M.test(b);
  return [M.look(b), Object.keys(r.opens).sort(), r.shorts.map(s => s.nets).sort(), r.blind.length, r.points, [b.body].concat(...['cu', 'film', 'tin', 'mask', 'silk', 'gold'].map(k => [b[k].T, b[k].B])).map(n)]; })));"""
    given = {"board": webdata.data("count4", res), "ways": ways}
    got = node("pcb_plant", body, given)
    off = [k for k, (a, b) in enumerate(zip(want, got)) if json.dumps(a, ensure_ascii=False) != json.dumps(b, ensure_ascii=False)]
    if off:
        print(ways[off[0]], want[off[0]], got[off[0]], sep="\n")
    good = sum(not (w[0] or w[1] or w[2] or w[3]) for w in want)
    say(not off, f"部件 pcb_plant：{len(ways)} 种做法（其中 {good} 种做出好板），每一层的像素数、外观、断路、短路，和 factory.py 全部一样")
    deep = [k for k, w in enumerate(ways) if w[2] > 100]
    bad = node("pcb_plant", body, {**given, "ways": [ways[k] for k in deep]}, ("SIDEWAYS = 1 / 3", "SIDEWAYS = 1 / 2"))
    say(bad != [got[k] for k in deep], "故意改坏部件的侧蚀：比得出来")


def view(say) -> None:
    """看图的部件：点一下铜，和它连着的焊盘都亮起来。从每一个探针点出发，得到的应当正好是网表里的那个网络。"""
    for board, res in (("count4", 25), ("core", 20)):
        body = """const d = PCB.open(IN), cu = PCB.join(d.S, d.copper.map(f => PCB.drilled(d.S, d.layers[f], d.holes)), d.holes), M = W.pcb_view.model;
console.log(JSON.stringify(d.points.map(p => M.reach(d, cu, p))));"""
        got = node("pcb_view", body, webdata.data(board, res))
        nets: dict = {}
        points = Files(board, res).points
        for p in points:
            nets.setdefault(p.net, set()).add(p.part)
        off = [p.part for p, g in zip(points, got) if set(g) != nets[p.net]]
        say(not off, f"部件 pcb_view：{board} 的 {len(points)} 个点，每一个点下去亮起来的引脚都和网表一样" + (f"；不一样的有 {off[:5]}" if off else ""))


def tube(say) -> None:
    rnd = random.Random(2)
    cases = [[round(rnd.uniform(.1, 1.2), 2), rnd.randint(10, 40), round(rnd.uniform(.4, 3.2), 1), rnd.randint(1, 12)] for _ in range(200)]
    got = node("pcb_tube", "const M = W.pcb_tube.model; console.log(JSON.stringify(IN.map(c => { const r = M(c[0], c[1], c[2], c[3]); return [r.area, r.ohm, r.amp, r.width]; })));", cases)
    want = []
    for d, um, length, n in cases:
        a = copper.tube(d, um / 1000)
        want.append([a, copper.via(d, um / 1000, length) / n, copper.carry(a) * n, n * a / copper.THICK])
    say(all(math.isclose(x, y, rel_tol=1e-9) for g, w in zip(got, want) for x, y in zip(g, w)), f"部件 pcb_tube：{len(cases)} 种过孔的截面、电阻、电流，和 copper.py 一样")


def stack(say) -> None:
    got = node("pcb_stack", "console.log(JSON.stringify(W.pcb_stack.model));", [])
    for name, board in (("JLC04161H-7628", "core"), ("两层板", "count4")):
        ours = [round(mm, 4) for *_, mm in stackup.sheets(Files(board, 10))]
        say(next(s["mm"] for s in got if s["name"] == name) == ours, f"部件 pcb_stack：{name} 的各张片和 {board} 的 .gbrjob 一样，合计 {sum(ours):.4f} mm")


def compare(say) -> None:
    if not shutil.which("node") or not (SRC / "pcb_lib.js").exists():
        print("跳过  网页部件：没有 node，或者没有页面的源文件")
        return
    for part in (plant, view, tube, stack):
        part(say)


if __name__ == "__main__":
    worst = []
    compare(lambda good, text: (worst.append(not good), print(("PASS  " if good else "FAIL  ") + text)))
    sys.exit(1 if any(worst) else 0)
