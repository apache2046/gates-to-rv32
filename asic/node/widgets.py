#!/usr/bin/env python3
"""make widgets：网页上的两个部件用 JavaScript 把几条公式又写了一遍。拿随机的参数和 Python 对，写错了看得出来。

要有 Node.js；没有就跳过。
"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys

import cell
import field
import width
from ng import HERE

SRC = HERE.parents[1] / "src" / "widgets"
JS = """const fs = require('fs'), [dir, old, now] = process.argv.slice(2); global.window = { LAB_WIDGETS: {} };
for (const f of ['node_morph', 'node_cell']) eval(fs.readFileSync(dir + '/' + f + '.js', 'utf8').replace(old, now));
const m = window.LAB_WIDGETS.node_morph.model, c = window.LAB_WIDGETS.node_cell.model;
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0, 'utf8')).map(r => [
  m.fin(r.a, r.b, r.n), m.sheet(r.a, r.b, r.n), m.fins(r.high, r.pitch), c.fins(r.high, r.pitch),
  m.decay(true, r.a, r.tox), m.decay(false, r.b, r.tox), c.density(r.gate, r.high, r.gap, 32)])));
"""


def wanted(r: dict) -> list[float]:
    n = cell.fins(r["high"], r["pitch"])
    return [width.fin(r["a"], r["b"], r["n"]), width.sheet(r["a"], r["b"], r["n"]), n, n,
            field.by_hand("plane", r["a"], r["tox"]), field.by_hand("fin", r["b"], r["tox"]), cell.density(r["gate"], r["high"], r["gap"], 32)]


def worst(ask: list[dict], old: str = "", now: str = "") -> float:
    """old → now：先把部件的源代码改坏一处，确认对得出来。"""
    script = HERE / "build" / "widgets.js"
    script.parent.mkdir(exist_ok=True)
    script.write_text(JS, encoding="utf-8")
    r = subprocess.run(["node", str(script), str(SRC), old, now], input=json.dumps(ask), stdout=subprocess.PIPE, universal_newlines=True)
    if r.returncode:
        sys.exit("FAIL  Node.js 出错")
    return max(abs(x - y) / (abs(y) + 1e-9) for got, row in zip(json.loads(r.stdout), ask) for x, y in zip(got, wanted(row)))


def main() -> int:
    if not shutil.which("node") or not (SRC / "node_cell.js").exists():
        print("跳过  没有 Node.js：部件里的公式没有和 Python 对")
        return 0
    rnd = random.Random(1)
    ask = [{"a": rnd.uniform(8, 60), "b": rnd.uniform(3, 14), "n": rnd.randint(1, 5), "high": rnd.uniform(56, 330), "pitch": rnd.uniform(22, 60),
            "tox": rnd.uniform(0.6, 1.8), "gate": rnd.uniform(40, 60), "gap": rnd.randint(1, 2)} for _ in range(300)]
    good, broken = worst(ask), worst(ask, "OX = 3.9", "OX = 4.2")
    print(f"{'ok  ' if good < 1e-6 else 'FAIL'}  300 组随机参数，两个部件和 Python 最多差 {good:.0e}")
    print(f"{'ok  ' if broken > 1e-3 else 'FAIL'}  故意把部件里二氧化硅的介电常数改成 4.2：差到 {broken:.0e}，看得出来")
    return 0 if good < 1e-6 and broken > 1e-3 else 1


if __name__ == "__main__":
    sys.exit(main())
