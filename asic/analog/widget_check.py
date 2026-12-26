#!/usr/bin/env python3
"""网页上的两个部件用 JavaScript 把算法又写了一遍。写错了页面照样好看，所以拿来对一遍（make widgets）。

    锁相环      走法和 pll.py 一模一样：25 组滤波器，五个结果都要相等，只许有舍入误差
    带隙基准    用的是公式，不是电路：书里的五种尺寸和 ngspice 相差不能超过 1 mV，另外随便选六种，放宽一点

最后故意把部件改坏一处，确认这个对照抓得住。要有 Node.js，没有就跳过。
"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys

import pll
from anlib import B, HERE, deck, parallel, run

WIDGETS = HERE.parents[1] / "src" / "widgets"
NODE = """const fs = require('fs'); global.window = { LAB_WIDGETS: {} };
const [, , file, bad, good] = process.argv;
eval(fs.readFileSync(file, 'utf8').split(good).join(bad));
const W = window.LAB_WIDGETS, ask = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify(ask.map(a => {
  if (a.n) return W.analog_bandgap.model.curve(a).ref;
  const q = W.analog_pll.model.simulate(a.curve, a.r, a.c1, a.c2, a.stop, a.dt, 640);
  return [q.lock, q.peak, q.first, q.swing, q.v];
})));
"""


def node(widget: str, ask: list[dict], good: str = "\0", bad: str = "") -> list[list]:
    """在 Node.js 里运行部件的计算部分。good → bad：先把源代码改坏一处。"""
    B.mkdir(exist_ok=True)
    script = B / "widget_check.js"
    script.write_text(NODE, encoding="utf-8")
    p = subprocess.run(["node", str(script), str(WIDGETS / f"{widget}.js"), bad, good.replace("\0", "没有这几个字")], input=json.dumps(ask), stdout=subprocess.PIPE, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else sys.exit("node 出错")


def loops() -> tuple[list[dict], list[list]]:
    """25 组滤波器，和 pll.py 的结果。"""
    rnd = random.Random(5)
    sets = [(*x[1:], 60e-6, 0.5e-9) for x in pll.FILTERS] + [(*pll.SLOW, 800e-6, 2e-9)]
    sets += [(10 ** rnd.uniform(2, 5), 10 ** rnd.uniform(-11, -9), 10 ** rnd.uniform(-12, -10), rnd.choice((20e-6, 40e-6, 60e-6)), 0.5e-9) for _ in range(21)]
    v, f = pll.saved()
    want = []
    for r, c1, c2, stop, dt in sets:
        trace = pll.simulate(r, c1, c2, stop, dt=dt)[0]
        q = pll.report(trace)
        want.append([q["lock"], q["peak"], q["first"], q["swing"], trace[-1][1]])
    return [dict(curve=dict(v=v, f=f), r=r, c1=c1, c2=c2, stop=stop, dt=dt) for r, c1, c2, stop, dt in sets], want


def far(got: list[list], want: list[list]) -> float:
    """最大的相对误差。一边锁定、另一边没有锁定，算 1。"""
    pairs = [(x, y) for a, b in zip(got, want) for x, y in zip(a, b)]
    return max((x is None) != (y is None) if None in (x, y) else abs(x - y) / max(abs(x), 1e-3 if abs(x) < 1e3 else 1e6) for x, y in pairs)


def circuit(a: dict) -> list[float]:
    name = "widget_{r1}_{r2}_{n}".format(**a)
    r = run(deck('.include "bandgap.spice"', "Vdd vdd 0 3.3", "x1 ref vdd bandgap r1={r1} r2={r2} n={n}".format(**a), control=["dc temp -40 125 5", f"wrdata build/{name}.txt v(ref)"]), name)
    return r.data(f"{name}.txt")[1]


def main() -> int:
    if not shutil.which("node") or not (WIDGETS / "analog_pll.js").exists():
        print("跳过：没有 Node.js，部件里的算法没有和 Python 对")
        return 0
    ask, want = loops()
    same, broken = far(node("analog_pll", ask), want), far(node("analog_pll", ask, "Math.exp(-hh / tau)", "(1 - hh / tau)"), want)
    ok = [same < 1e-9 < 1e-6 < broken]
    print(f"{'ok  ' if ok[0] else 'FAIL'}  部件“锁相环”：{len(ask)} 组滤波器和 pll.py 相差最多 {same:.0e}；故意改坏一处，差到 {broken:.0e}")

    rnd = random.Random(5)
    sizes = [dict(r1=32, r2=r2, n=8) for r2 in (272, 292, 312, 332, 352)] + [dict(r1=rnd.randint(24, 56), r2=rnd.randint(220, 400), n=rnd.randint(4, 28)) for _ in range(6)]
    want = parallel(circuit, sizes)

    def worst(got: list[list[float]]) -> tuple[float, float]:
        """书里的五种最多差多少毫伏；全部尺寸里，误差是允许的几倍（1 mV，加上这条曲线冷热之差的 2.5%）。"""
        miss = [max(abs(x - y) for x, y in zip(a, b)) for a, b in zip(got, want)]
        return 1000 * max(miss[:5]), max(m / (1e-3 + 0.025 * (max(b) - min(b))) for m, b in zip(miss, want))

    (book, every), (_, broken) = worst(node("analog_bandgap", sizes)), worst(node("analog_bandgap", sizes, "ETA = 5.5895", "ETA = 4.0"))
    ok.append(book < 1 and every < 1 < broken)
    print(f"{'ok  ' if ok[1] else 'FAIL'}  部件“带隙基准”：书里的五种尺寸和 ngspice 相差最多 {book:.2f} mV，另外 {len(sizes) - 5} 种也在允许之内；故意改坏一处，误差是允许的 {broken:.0f} 倍")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
