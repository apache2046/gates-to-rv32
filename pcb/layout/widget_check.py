#!/usr/bin/env python3
"""网页上的两个部件用 JavaScript 把飞线、水波、谈判又写了一遍。写错了页面照样好看，所以拿真的数据和 Python 对。

    widget_check.py       要有 Node.js；没有就跳过
"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
from itertools import permutations

import mini
from parts import HERE, Desk, ratsnest
from place import NEAR, Layout, scatter, web

WIDGETS = HERE.parents[1] / "src" / "widgets"
NODE = """const fs = require('fs'); global.window = { LAB_WIDGETS: {} };
for (const f of ['pcblayout_place', 'pcblayout_route'])
  eval(fs.readFileSync(process.argv[2] + '/' + f + '.js', 'utf8').replace(process.argv[3], process.argv[4]));
const W = window.LAB_WIDGETS, ask = JSON.parse(fs.readFileSync(0, 'utf8'));
const M = new W.pcblayout_place.model(ask.parts), R = W.pcblayout_route.model;
console.log(JSON.stringify({
  place: ask.places.map(at => [M.total(at), M.far(at), M.crossings(at),
    ask.parts.parts.filter(p => M.clash(at, p.ref)).length]),
  route: ask.boards.map(d => { const B = new R.Board(d), out = {};
    out.wave = B.names.map(n => { const r = B.find(n);
      return [r.path, r.order.sort((a, b) => a - b).map(c => [c, r.far[c]])]; });
    out.one = R.orders(B.names).map(o => B.oneByOne(o));
    out.talk = [0.5, 0].map(learn => { const s = B.talk(learn), log = [];
      do { B.next(s); log.push([s.fight.slice().sort((a, b) => a - b), s.todo.slice(), JSON.parse(JSON.stringify(s.paths))]); }
      while (s.fight.length && s.round < 60); return log; });
    return out; }) }));
"""


def node(ask: dict, old: str = "", new: str = "") -> dict:
    """old → new：先把部件的源代码改坏一处，确认这个对照抓得住。"""
    script = HERE / "build" / "widget_check.js"
    script.parent.mkdir(exist_ok=True)
    script.write_text(NODE, encoding="utf-8")
    r = subprocess.run(["node", str(script), str(WIDGETS), old, new], input=json.dumps(ask).encode("utf-8"),
                       stdout=subprocess.PIPE)
    if r.returncode:
        sys.exit("node 出错")
    return json.loads(r.stdout.decode("utf-8"))


def places(desk: Desk) -> list[dict]:
    rnd = random.Random(4)
    out = [desk.hand] + [scatter(desk, rnd) for _ in range(12)]
    for _ in range(12):                                # 这一批故意挤在一起
        out.append({r: (round(rnd.uniform(2, 40), 1), round(rnd.uniform(2, 26), 1), 90 * rnd.randrange(4))
                    for r in desk.parts})
    return out


def by_place(desk: Desk, at: dict) -> list[float]:
    lay = Layout(desk, at, NEAR)
    return [lay.total(), lay.far(), ratsnest.crossings(ratsnest.lines(desk.build(at))), sum(not lay.fits([r]) for r in at)]


def by_route(m: mini.Mini) -> dict:
    def one(c):
        return c[0] * m.w * m.h + c[1] * m.w + c[2]

    def plain(paths):
        return {n: [one(c) for c in p] for n, p in paths.items()}

    wave = []
    for n in m.pads:
        path, far = m.find(n)
        wave.append([[one(c) for c in path], sorted([one(c), d] for c, d in far.items())])
    talk = []
    for learn in (0.5, 0.0):
        talk.append([[sorted(map(one, q["fight"])), q["nets"], plain(q["paths"])] for q in m.negotiate(learn)[1]])
    return {"wave": wave, "one": [plain(m.one_by_one(o)) for o in permutations(m.pads)], "talk": talk}


def main() -> int:
    if not shutil.which("node") or not (WIDGETS / "pcblayout_route.js").exists():
        print("跳过：没有 Node.js，部件里的算法没有和 Python 对")
        return 0
    desk = Desk("count4")
    spots = places(desk)
    ask = {"parts": web(desk), "places": spots, "boards": [mini.web(m) for m in mini.boards()]}
    want_p, want_r = [by_place(desk, at) for at in spots], [by_route(m) for m in mini.boards()]

    def compare(got):
        far = max(abs(a - b) for x, y in zip(got["place"], want_p) for a, b in zip(x, y))
        return far, sum(a[k] != b[k] for a, b in zip(got["route"], want_r) for k in b)

    bad = 0
    far, wrong = compare(node(ask))
    for ok, text in ((far < 0.02, f"pcblayout_place：{len(spots)} 种摆法的飞线、电容、交叉、重叠，最多差 {far:.4f}"),
                     (wrong == 0, "pcblayout_route：三块小板的水波、全部次序、谈判的每一轮，逐格一样")):
        bad += not ok
        print(f"  {'ok  ' if ok else '不对'}  {text}")
    for name, old, new, k in (("飞线", "if (d < q[1])", "if (d > q[1])", 0), ("记账", "(1 + (s.past[c] || 0))", "1", 1),
                              ("先看哪一格", "a[1] < b[1]", "a[1] > b[1]", 1)):
        caught = compare(node(ask, old, new))[k] > 0.05
        bad += not caught
        print(f"  {'ok  ' if caught else '不对'}  故意把“{name}”那一句改坏，{'对不上了' if caught else '没有发现'}")
    print("FAIL  widgets" if bad else "PASS  widgets：两个部件和 Python 对得上")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
