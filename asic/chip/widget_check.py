"""网页上的两个部件（padring_latch、padring_size）用 JavaScript 把 latch.py、size.py 又写了一遍。拿随机的参数让两边各算一次，逐个数对。
要有 Node.js，没有就跳过。最后各改坏一处，确认这个对照抓得住。只用标准库。"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import latch
import size

HERE = Path(__file__).resolve().parent
WIDGETS = HERE.parents[1] / "src" / "widgets"
NODE = """const fs = require('fs'); global.window = { LAB_WIDGETS: {} };
for (const f of ['padring_latch', 'padring_size']) eval(fs.readFileSync(process.argv[2] + '/' + f + '.js', 'utf8').replace(process.argv[3], process.argv[4]));
const W = window.LAB_WIDGETS, ask = JSON.parse(fs.readFileSync(0, 'utf8')), L = W.padring_latch.model, S = W.padring_size.model;
console.log(JSON.stringify({
  latch: ask.latch.map(o => { const r = L.run(o); return [...r.i.map(x => x * 1e3), ...r.sub, ...r.well].filter((_, k) => k % 41 === 0); }),
  hold: ask.hold.map(o => [L.holding(o.dist, o.vio, o.bn) || 0]),
  size: ask.size.map(o => { const r = S.die(o.n, o.mm2); return [r.side, r.pads, r.core, r.area, r.room, r.share, r.by === '焊盘' ? 1 : 0]; }),
  cross: ask.cross.map(o => S.crossings(o.order, o.side).map(p => p[0] * 1000 + p[1])) }));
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
    top = max((abs(x) for x in b), default=1.0) or 1.0
    return max((9.0 if x is None else abs(x - y) for x, y in zip(a, b)), default=0.0) / top if len(a) == len(b) else 9.0


def crossings(order: list[int], side: float) -> list[int]:
    """部件用叉积判断两根线相不相交；这里换一种算法：解出交点在两根线上各走了几成。"""
    n, s = len(order), 330 / max(2600, side)

    def spot(k: int, half: float, out: float, mid: float) -> tuple[float, float]:
        edge, i = divmod(k, n // 4)
        a = half * (1 - 2 * (i + 0.5) / (n // 4)) * out
        return ((-mid, a), (-a, -mid), (mid, -a), (a, mid))[edge]

    wires = [(*spot(k, (side - 640) / side, side / 2 * s, (side / 2 - 105) * s), *spot(foot, 0.93, 212, 212)) for k, foot in enumerate(order)]
    hits = []
    for i, (x0, y0, x1, y1) in enumerate(wires):
        for j in range(i + 1, n):
            u0, v0, u1, v1 = wires[j]
            ax, ay, bx, by = x1 - x0, y1 - y0, u1 - u0, v1 - v0
            det = bx * ay - ax * by
            if abs(det) < 1e-12:
                continue
            p, q = (bx * (v0 - y0) - by * (u0 - x0)) / det, (ax * (v0 - y0) - ay * (u0 - x0)) / det
            if 0 < p < 1 and 0 < q < 1:
                hits.append(i * 1000 + j)
    return hits


def main() -> int:
    if not shutil.which("node") or not (WIDGETS / "padring_latch.js").exists():
        print("跳过：没有 Node.js，部件里的算法没有和 Python 对")
        return 0
    rnd = random.Random(7)
    ask: dict = {"latch": [], "hold": [], "size": [], "cross": []}
    for _ in range(12):
        ask["latch"].append({"dist": round(rnd.uniform(1, 40), 2), "inj": 10 ** rnd.uniform(-3.7, -2), "vio": rnd.choice([1.2, 1.8, 3.3, 5.0]), "long": rnd.choice([3e-9, 20e-9, 100e-9]), "bn": rnd.choice([2.0, 5.0, 10.0])})
        ask["size"].append({"n": rnd.randint(8, 200), "mm2": round(10 ** rnd.uniform(-2, 1), 3)})
        order = list(range(20))
        for _ in range(rnd.randint(0, 3)):
            order.insert(rnd.randrange(20), order.pop(rnd.randrange(20)))
        if rnd.random() < 0.5:                                       # 整圈转过去一格：线全歪了，可是一根也没有交叉
            order = order[1:] + order[:1]
        ask["cross"].append({"order": order, "side": rnd.choice([1040, 1760, 2400])})
    ask["hold"] = [{"dist": d, "vio": v, "bn": b} for d, v, b in ((0.5, 3.3, 5.0), (2, 3.3, 5.0), (2, 1.2, 5.0), (20, 3.3, 2.0), (20, 3.3, 0.5))]
    want: dict = {k: [] for k in ask}
    for o in ask["latch"]:
        r = latch.run(o["dist"], o["inj"], o["vio"], o["long"], bn=o["bn"])
        want["latch"].append(([x[1] * 1e3 for x in r] + [x[2] for x in r] + [x[3] for x in r])[::41])
    for o in ask["hold"]:
        r = latch.holding(o["dist"], o["vio"], bn=o["bn"])
        want["hold"].append([r[0] if r else 0])
    for o in ask["size"]:
        d = size.die(o["n"], o["mm2"])
        want["size"].append([d["side"], d["pads"], d["core"], d["area"], d["room"], d["share"], int(d["by"] == "焊盘")])
    want["cross"] = [crossings(o["order"], o["side"]) for o in ask["cross"]]
    say = {"latch": "padring_latch：波形", "hold": "padring_latch：电源降到多少才灭", "size": "padring_size：边长和面积", "cross": "padring_size：哪些线交叉"}
    bad, got = 0, node(ask)
    for k, w in want.items():
        miss = max(apart(a, b) for a, b in zip(got[k], w))
        bad += miss >= 1e-6
        print(f"  {'ok  ' if miss < 1e-6 else '不对'}  {say[k]}，{len(w)} 组参数，和 Python 最多差 {miss:.0e}")
    for k, old, new in (("latch", "SUB = 3000", "SUB = 2700"), ("hold", "c.vio -= 0.005", "c.vio -= 0.02"), ("size", "INNER = 45", "INNER = 30"), ("cross", "span = (side - 2 * EDGE - 2 * CORNER) / side", "span = 0.2")):
        miss = max(apart(a, b) for a, b in zip(node(ask, old, new)[k], want[k]))
        bad += miss < 1e-3
        print(f"  {'ok  ' if miss >= 1e-3 else '不对'}  故意改坏一处（{old}），{'被发现' if miss >= 1e-3 else '没有被发现'}")
    print("FAIL  widgets" if bad else "PASS  widgets：两个部件和 Python 一致")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
