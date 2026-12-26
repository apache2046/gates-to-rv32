#!/usr/bin/env python3
"""页面上三个部件的公式是用 JavaScript 另写了一遍的。这里用 node 把它们跑起来，和 Python 这边逐个数比。

比三样：抄过去的常数一不一样；几百组随机输入算出来一不一样；故意改坏一个常数，比不比得出来。
没有 node，或者这个文件夹被单独拿出来（旁边没有 src/widgets），就跳过。
"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import cost
import pitch
import stack
from common import BUILD, HERE, Checks, inputs, rows

SRC = HERE.parents[1] / "src" / "widgets"
HEAD = "const fs = require('fs'); global.window = {}; global.LAB = {}; eval(fs.readFileSync(process.argv[2], 'utf8')); const M = window.LAB_WIDGETS[process.argv[3]].model, IN = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));\n"


def node(widget: str, body: str, data, source: str | None = None):
    BUILD.mkdir(exist_ok=True)
    js, run, given = (BUILD / f"{widget}{x}" for x in (".js", "_test.js", "_in.json"))
    js.write_text(source or (SRC / f"{widget}.js").read_text(encoding="utf-8"), encoding="utf-8")
    run.write_text(HEAD + body, encoding="utf-8")
    given.write_text(json.dumps(data), encoding="utf-8")
    p = subprocess.run(["node", str(run), str(js), widget, str(given)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(p.stdout[-1500:])
    return json.loads(p.stdout)


def near(a, b) -> bool:
    if a is None or b is None:
        return a is b
    return abs(a - b) <= 1e-6 * max(1.0, abs(a), abs(b))


def cost_cases(rnd: random.Random) -> list[dict]:
    base = inputs("cost")
    return [{**base, "node": rnd.choice([28, 16, 7, 5]), "area": rnd.randint(60, 1600), "d0": rnd.choice([0, round(rnd.uniform(.01, .5), 3)]), "d2d": round(rnd.uniform(0, .3), 2), "cover": round(rnd.random(), 2),
             "y_die": round(rnd.uniform(.9, 1), 3), "pk0": rnd.choice([10, 20, 60]), "on": rnd.choice([0, 0, 1]), "n": rnd.randint(1, 8)} for _ in range(200)]


def compare(ck: Checks) -> None:
    if not shutil.which("node") or not (SRC / "advpkg_cost.js").exists():
        print("ok    部件的公式：没有 node 或者没有页面的源文件，跳过")
        return
    rnd = random.Random(3)
    # 花费
    cases = [{**p, "node": 5, "on": 0, "d2d": .1, "y_die": .99, "pk0": 20, "n": 2 + k % 4} if k < 15 else p for k, p in enumerate(cost_cases(rnd))]        # 前 15 组保证有的划算
    body = "console.log(JSON.stringify({base: M.base, node: M.node, si: M.si, tot: IN.map(p => { const s = M.system(p, p.n); return s && [s.total, s.y, s.waste]; }), cross: IN.slice(0, 25).map(p => M.crossover(p, p.n < 2 ? 2 : p.n))}));"
    got = node("advpkg_cost", body, cases)
    ck(got["base"] == inputs("cost") and all(got["node"][str(k)] == [cost.NODE[k]["wafer"], cost.NODE[k]["d0"]] for k in (28, 16, 7, 5)) and got["si"] == [cost.NODE[65][k] for k in ("wafer", "d0", "c")], "部件 advpkg_cost：常数和 data/ 里的一样")

    def wrong(tot) -> int:
        bad = 0
        for p, g in zip(cases, tot):
            s = cost.system(p, p["n"])
            bad += (s is None) != (g is None) or bool(s and not all(near(x, y) for x, y in zip(g, (s["total"], s["y"], s["waste"]))))
        return bad
    ck(wrong(got["tot"]) == 0, f"部件 advpkg_cost：{len(cases)} 组随机输入，花费和 cost.py 一致")
    cross = [cost.crossover(p, max(2, p["n"])) for p in cases[:25]]
    ck(all(near(a, b) for a, b in zip(cross, got["cross"])), f"部件 advpkg_cost：{len(cross)} 组分界面积一致（其中 {sum(c is None for c in cross)} 组永远不划算）")
    text = (SRC / "advpkg_cost.js").read_text(encoding="utf-8")
    broken = text.replace("d0 * area / 100 / c, -c", "d0 * area / 100 / c, -c + 1")
    ck(broken != text and wrong(node("advpkg_cost", body, cases, broken)["tot"]) > 100, "故意改坏部件的良率公式：比得出来")
    # 叠层
    base, cases = inputs("stack"), []
    for _ in range(100):
        cases.append({**base, "n": rnd.randint(1, 24), "die": rnd.randint(15, 60), "limit": rnd.choice([720, 775]), "pbase": rnd.uniform(1, 30), "pdram": rnd.uniform(5, 60), "joint": rnd.choice(["bump", "hybrid"])})
    got = node("advpkg_stack", "console.log(JSON.stringify({base: M.base, out: IN.map(p => [M.height(p, p.joint), M.temps(p, p.joint)[0], M.inside(p, p.joint)])}));", cases)
    ck(got["base"] == base, "部件 advpkg_stack：常数和 data/ 里的一样")
    ck(all(near(g[0], stack.height(p, p["joint"])) and near(g[1], stack.rise(p, p["joint"])) and near(g[2], stack.inside(p, p["joint"])) for p, g in zip(cases, got["out"])), f"部件 advpkg_stack：{len(cases)} 摞的高度和温升与 stack.py 一致")
    # 间距
    ball = next(r for r in rows("ways") if r["id"] == "ball")
    ring = next(r for r in rows("ways") if r["id"] == "wire")
    cases = [[round(rnd.uniform(1, 33), 2), rnd.choice([130, 80, 40, 20, 9, 6, 3, 1])] for _ in range(200)]
    got = node("advpkg_pitch", "console.log(JSON.stringify(IN.map(c => [M.area(c[0], c[1]), M.ring(c[0])])));", cases)
    ck(all(g == [pitch.count({**ball, "pitch": p}, s), pitch.count(ring, s)] for (s, p), g in zip(cases, got)), f"部件 advpkg_pitch：{len(cases)} 组边长和间距，个数和 pitch.py 一致")


def main() -> int:
    ck = Checks()
    compare(ck)
    return ck.done()


if __name__ == "__main__":
    sys.exit(main())
