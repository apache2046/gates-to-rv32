"""网页上的两个部件用 JavaScript 把算法又写了一遍。写错了页面照样好看，所以拿随机的参数和 Python 对。

    make widgets          要有 Node.js；没有就跳过
"""
import json
import random
import shutil
import subprocess
import sys

import budget
import dac
import startup
from show import HERE

WIDGETS = HERE.parents[1] / "src" / "widgets"
NODE = """const fs = require('fs'); global.window = { LAB_WIDGETS: {} };
for (const f of ['schematic_power', 'schematic_dac'])
  eval(fs.readFileSync(process.argv[2] + '/' + f + '.js', 'utf8').replace(process.argv[3], process.argv[4]));
const P = window.LAB_WIDGETS.schematic_power.model, D = window.LAB_WIDGETS.schematic_dac.model, ask = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify({
  heat: ask.heat.map(([r, v, i, t]) => [...P.heat(r, v, i, t), P.carry(r, v, t), P.drop(r, i)]),
  startup: ask.startup.map(([ct, sw, ms]) => { const r = P.startup({ ct, sw, ms, farads: ask.farads });
    return [...r.filter((_, k) => k % 41 === 0).flat(), P.slope(r, 3, 3.3) || 0, P.before(r)]; }),
  dac: ask.dac.map(([hi, lo, pad]) => [...D.levels([hi, lo], pad), D.error([hi, lo], pad), ...D.level([hi, lo], [1, 0], pad, 75)]),
  best: ask.best.map(p => D.best(p)) }));
"""


def node(ask, old="", new=""):
    """old → new：先把部件的源代码改坏一处，确认这个对照抓得住。"""
    script = HERE / "build" / "widget_check.js"
    script.parent.mkdir(exist_ok=True)
    script.write_text(NODE, encoding="utf-8")
    r = subprocess.run(["node", str(script), str(WIDGETS), old, new], input=json.dumps(ask), stdout=subprocess.PIPE, universal_newlines=True)
    if r.returncode:
        sys.exit("node 出错")
    return json.loads(r.stdout)


def by_startup(ct, sw, ms):
    r = startup.simulate(ct, sw, ms)
    begin = startup.when(r, 3, 0.05)
    at = next(x[1] for x in r if x[0] >= begin) if begin is not None else 0.0
    return [v for k, x in enumerate(r) if k % 41 == 0 for v in x] + [startup.slope(r, 3, 3.3) or 0, at]


def far(a, b):
    """两串数最多差多少（相对的）。长短不一，或者算出来不是数，也算差得很远。"""
    if len(a) != len(b) or None in a:
        return 9.0
    return max(abs(x - y) / (abs(y) + 1e-3) for x, y in zip(a, b))


def main():
    if not shutil.which("node") or not (WIDGETS / "schematic_power.js").exists():
        print("跳过：没有 Node.js，部件里的算法没有和 Python 对")
        return 0
    rnd, regs, e24 = random.Random(1), list(budget.REGS.values()), [x * m for m in (10, 100) for x in dac.E24]
    ask = {"farads": startup.farads(), "heat": [[rnd.choice(regs), rnd.choice((rnd.uniform(3.2, 3.8), rnd.uniform(4.2, 5.5))), rnd.uniform(0, 700), rnd.uniform(0, 60)] for _ in range(60)],
           "startup": [[1000, True, 6], [0, True, 3], [1000, False, 3], [4700, True, 45]] + [[rnd.uniform(100, 3000), True, 12] for _ in range(3)],
           "dac": [[rnd.choice(e24), rnd.choice(e24), rnd.uniform(0, 400)] for _ in range(40)], "best": [20, 53, 100, 410]}
    want = {"heat": [[*budget.heat(r, v, i, t), budget.carry(r, v, t), budget.drop(r, i)] for r, v, i, t in ask["heat"]], "startup": [by_startup(*a) for a in ask["startup"]],
            "dac": [[*dac.levels((hi, lo), pad), dac.error((hi, lo), pad), *(lambda p: [p[0], *p[1]])(dac.level((hi, lo), (1, 0), pad))] for hi, lo, pad in ask["dac"]],
            "best": [list(dac.best(p)[0]) for p in ask["best"]]}
    bad = 0

    def compare(got):
        return {k: max(far(a, b) for a, b in zip(got[k], want[k])) for k in want}
    for k, miss in compare(node(ask)).items():
        ok = miss < 1e-6
        bad += not ok
        print(f"{'ok   ' if ok else 'FAIL '} 部件的 {k}：{len(want[k])} 组参数，和 Python 最多差 {miss:.0e}")
    for k, old, new in (("heat", "(vin - r.volt) * ma", "vin * ma"), ("heat", "head < r.drop[0][1]", "false"), ("startup", "Math.min(gate, vin)", "gate"), ("dac", "bottom = 1 / load", "bottom = 0")):
        caught = compare(node(ask, old, new))[k] > 1e-3
        bad += not caught
        print(f"{'ok   ' if caught else 'FAIL '} 故意改坏 {k}，{'被抓住了' if caught else '没有被发现'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
