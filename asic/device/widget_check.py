#!/usr/bin/env python3
"""网页上的三个部件用 JavaScript 把仿真器又写了一遍。写错了页面照样好看，所以拿随机的参数和 Python 对。

    make widgets          要有 Node.js；没有就跳过
    python3 widget_check.py --seed 7
"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import barrier
from diode import junction
from mos import Mos, current
from show import option
from textbook import breakdown

HERE = Path(__file__).resolve().parent
WIDGETS = HERE.parents[1] / "src" / "widgets"
NODE = """const fs = require('fs'); global.window = { LAB_WIDGETS: {} };
for (const f of ['silicon_junction', 'silicon_mos', 'silicon_barrier'])
  eval(fs.readFileSync(process.argv[2] + '/' + f + '.js', 'utf8')
    .replace(process.argv[3], process.argv[4]));
const W = window.LAB_WIDGETS, { Diode, limit } = W.silicon_junction.model;
const { Mos } = W.silicon_mos.model, D = W.silicon_barrier.model;
const ask = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify({
  pn: ask.pn.map(([na, nd, v]) => { const d = new Diode(na, nd).solve(v);
    return [d.current(), Math.max(...d.field().map(Math.abs)),
      d.psi[d.psi.length - 1] - d.psi[0], limit(na, nd), ...d.n]; }),
  mos: ask.mos.map(([tox, na, vg, vd]) => { const m = new Mos(tox, na), i = m.current(vg, vd);
    m.solve(vg, 0); return [i, m.sheet(), m.psi[0], ...m.p]; }),
  dam: ask.dam.map(a => [D.flow(...a), ...D.dam(...a).psi]) }));
"""


def node(ask: dict, old: str = "", new: str = "") -> dict:
    """old → new：先把部件的源代码改坏一处，确认这个对照抓得住。"""
    script = HERE / "build" / "widget_check.js"
    script.parent.mkdir(exist_ok=True)
    script.write_text(NODE, encoding="utf-8")
    r = subprocess.run(["node", str(script), str(WIDGETS), old, new], input=json.dumps(ask),
                       stdout=subprocess.PIPE, universal_newlines=True)
    if r.returncode:
        sys.exit("node 出错")
    return json.loads(r.stdout)


def far(a: list[float], b: list[float]) -> float:
    return max(abs(x - y) / (abs(y) + 1e-30) for x, y in zip(a, b)) if len(a) == len(b) else 9.0


def main() -> int:
    if not shutil.which("node") or not (WIDGETS / "silicon_mos.js").exists():
        print("跳过：没有 Node.js，部件里的算法没有和 Python 对")
        return 0
    rnd = random.Random(option("--seed", 1))
    pn = [(10 ** rnd.uniform(16, 19), 10 ** rnd.uniform(16, 19), rnd.uniform(-5, 0.9))
          for _ in range(40)]
    mos = [(rnd.uniform(1.5e-7, 1e-6), 10 ** rnd.uniform(16.7, 18.5), rnd.uniform(-1.8, 1.8),
            rnd.uniform(0.05, 1.8)) for _ in range(40)]
    dam = [(rnd.uniform(6e-6, 1e-4), rnd.uniform(-0.3, 1.2), rnd.uniform(0.05, 1.8),
            rnd.uniform(0, 1.5e18), 6e-6) for _ in range(40)]
    ask, want = dict(pn=pn, mos=mos, dam=dam), dict(pn=[], mos=[], dam=[])
    for na, nd, v in pn:
        d = junction(na, nd)
        d.solve(v)
        want["pn"].append([d.current(), max(map(abs, d.field())), d.psi[-1] - d.psi[0],
                           breakdown(na, nd), *d.n])
    for tox, na, vg, vd in mos:
        m = Mos(tox, na)
        i = current(m, vg, vd)
        m.solve(vg)
        want["mos"].append([i, m.sheet(), m.psi[0], *m.p])
    for length, vg, vd, *halo in dam:
        want["dam"].append([barrier.flow(length, vg, vd, halo),
                            *barrier.dam(length, vg, vd, halo)[1]])
    got, bad = node(ask), 0
    for key, name in (("pn", "PN 结"), ("mos", "MOS"), ("dam", "坝")):       # 电流的舍入误差大一些
        amps = max(far(a[:1], b[:1]) for a, b in zip(got[key], want[key]))
        rest = max(far(a[1:], b[1:]) for a, b in zip(got[key], want[key]))
        good = amps < 1e-3 and rest < 1e-6
        bad += not good
        print(f"{'PASS' if good else 'FAIL'}  部件 {name}：{len(want[key])} 组随机参数和 Python 对，"
              f"每个点最多差 {rest:.0e}，电流最多差 {amps:.0e}")
    broken = node(ask, "0.711", "0.700")      # 把迁移率公式里的一个指数改掉一点
    worst = max(far(a, b) for a, b in zip(broken["pn"], want["pn"]))
    bad += worst < 1e-3
    print(f"{'PASS' if worst > 1e-3 else 'FAIL'}  故意改坏一个常数：差到 {worst:.1e}，看得出来")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
