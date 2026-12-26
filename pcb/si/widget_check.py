"""网页上的三个部件用 JavaScript 把仿真器又写了一遍。写错了页面照样好看，所以拿随机的参数和 Python 对。

    make widgets          要有 Node.js；没有就跳过
"""
import json
import math
import random
import shutil
import subprocess
import sys

import decap
import field
import line
from show import HERE

WIDGETS = HERE.parents[1] / "src" / "widgets"
NODE = """const fs = require('fs'); global.window = { LAB_WIDGETS: {} };
for (const f of ['si_line', 'si_cross', 'si_decap'])
  eval(fs.readFileSync(process.argv[2] + '/' + f + '.js', 'utf8')
    .replace(process.argv[3], process.argv[4]));
const W = window.LAB_WIDGETS, D = W.si_decap.model, ask = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify({
  line: ask.line.map(o => { const r = W.si_line.model.run(o);
    return [...r.near, ...r.far].filter((_, k) => k % 97 === 0); }),
  cross: ask.cross.map(a => { const r = W.si_cross.model.section(...a);
    return [...r.one, ...r.even, ...r.odd]; }),
  decap: ask.decap.map(([n, l, t]) => [...D.top(ask.caps, n, l), D.reach(ask.caps, n, l, t)]) }));
"""


def node(ask, old="", new=""):
    """old → new：先把部件的源代码改坏一处，确认这个对照抓得住。"""
    script = HERE / "build" / "widget_check.js"
    script.parent.mkdir(exist_ok=True)
    script.write_text(NODE, encoding="utf-8")
    r = subprocess.run(["node", str(script), str(WIDGETS), old, new], input=json.dumps(ask),
                       stdout=subprocess.PIPE, universal_newlines=True)
    if r.returncode:
        sys.exit("node 出错")
    return json.loads(r.stdout)


def by_line(o):
    a, b = line.line(o["z0"], o["td"])
    far = [b] + ([line.Cap(o["c"])] if o["c"] else []) + ([line.Source(0.0, o["rl"])] if o["rl"] else [])
    v = line.run({"near": [a, line.Source(line.ramp(3.3, o["tr"]), o["rs"])], "far": far}, o["end"])[1]
    return (v["near"] + v["far"])[::97]


def by_cross(w, gap, h, er, n=15):
    out = []
    for sign in (0, 1, -1):
        walls = [field.trace(x, w, 0.035, n) for x in ((0.0, w + gap) if sign else (0.0,))]
        c, air = (field.charges(walls, [1.0, sign][:len(walls)], h, e)[0] for e in (er, 1.0))
        out += [1 / (field.C0 * math.sqrt(c * air)), math.sqrt(c / air) / field.C0 * 1e9]
    return out


def by_decap(counts, link, target):
    parts = [(n, name, link) for n, name in zip(counts, decap.CAPS) if n]
    (z, f), old = decap.top(parts), decap.TARGET
    decap.TARGET = target
    far, decap.TARGET = decap.reach(parts), old
    return [f, z, far]


def far(a, b):
    """两串数最多差多少（相对的）。算出来不是数，也算差得很远。"""
    if None in a:
        return 9.0
    return max(abs(x - y) / (abs(y) + 1e-3) for x, y in zip(a, b)) if len(a) == len(b) else 9.0


def main():
    if not shutil.which("node") or not (WIDGETS / "si_line.js").exists():
        print("跳过：没有 Node.js，部件里的算法没有和 Python 对")
        return 0
    rnd = random.Random(1)
    ask = {"caps": list(decap.CAPS.values()), "line": [], "cross": [], "decap": []}
    for _ in range(12):
        ask["line"].append({"rs": rnd.uniform(10, 200), "z0": rnd.uniform(30, 120), "td": rnd.uniform(3e-11, 1.7e-9),
                            "tr": rnd.uniform(1e-10, 5e-9), "c": rnd.choice([0, rnd.uniform(1e-12, 2e-11)]),
                            "rl": rnd.choice([0, rnd.uniform(30, 120)]), "end": 8e-9})
        ask["cross"].append([rnd.uniform(0.08, 2), rnd.uniform(0.08, 3), rnd.uniform(0.06, 1.6), rnd.uniform(3, 5)])
        ask["decap"].append([[rnd.randrange(5) for _ in range(5)], rnd.uniform(3e-10, 5e-9), rnd.uniform(0.05, 2)])
    want = {"line": [by_line(o) for o in ask["line"]], "cross": [by_cross(*a) for a in ask["cross"]],
            "decap": [by_decap(*a) for a in ask["decap"]]}
    bad = 0

    def compare(got, what):
        return {k: max(far(a, b) for a, b in zip(got[k], want[k])) for k in what}
    for k, miss in compare(node(ask), want).items():
        ok = miss < 1e-6
        bad += not ok
        print(f"{'ok   ' if ok else 'FAIL '} 部件 si_{k}：{len(want[k])} 组随机参数，和 Python 最多差 {miss:.0e}")
    for k, old, new in (("line", "fwd[k] = v - back", "fwd[k] = v"), ("cross", "amp = -amp * k", "amp = amp * k"),
                        ("decap", "(c.esl + link)", "c.esl")):
        caught = compare(node(ask, old, new), [k])[k] > 1e-3
        bad += not caught
        print(f"{'ok   ' if caught else 'FAIL '} 故意改坏 si_{k}，{'被抓住了' if caught else '没有被发现'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
