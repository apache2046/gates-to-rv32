#!/usr/bin/env python3
"""网页上的两个部件把 bond.py 和 qfn.py 用 JavaScript 又写了一遍。写错了页面照样好看，所以拿同样的题目两边各算一次，逐个数比。

    python3 -B widget.py            打线图 30 组、散热 8 组；要有 node，没有就跳过
"""
from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys

import bond
import qfn
from shapes import PACKAGES, ROOT, B

HEAD = """const fs = require('fs'); global.window = { LAB_WIDGETS: {} }; global.LAB = {};
for (const f of ['package_bond', 'package_heat']) eval(fs.readFileSync(process.argv[2] + '/' + f + '.js', 'utf8'));
const IN = JSON.parse(fs.readFileSync(process.argv[3], 'utf8')), W = window.LAB_WIDGETS;
console.log(JSON.stringify({ bond: IN.bond.map(o => W.package_bond.model(o)), heat: IN.heat.map(o => W.package_heat.model(o)) }));
"""


def node() -> str | None:
    local = ROOT / ".tools" / "node" / "bin" / "node"
    return shutil.which("node") or next((p for p in (str(local), "/opt/homebrew/bin/node", "/usr/local/bin/node") if os.path.exists(p)), None)


def compare() -> tuple[bool, str]:
    exe = node()
    if not exe:
        return True, "没有 node，跳过部件的核对"
    rnd = random.Random(1)
    bonds = [dict(pkg="QFN-48", die=2.4, pitch=0.122, d=0.0203, dx=0.0, dy=0.0), dict(pkg="QFN-48", die=1.76, pitch=0.08, d=0.0203, dx=0.0, dy=0.0), dict(pkg="QFN-72", die=1.0, pitch=0.05, d=0.0203, dx=0.0, dy=0.0)]
    while len(bonds) < 30:                          # 一半随便拨，多半不合规则；一半往好里拨
        if len(bonds) % 2:
            bonds.append(dict(pkg=rnd.choice(list(PACKAGES)), die=round(rnd.uniform(1.0, 4.4), 2), pitch=round(rnd.uniform(0.05, 0.14), 3), d=rnd.choice([0.018, 0.0203, 0.025, 0.033]), dx=round(rnd.uniform(-0.5, 0.5), 2), dy=round(rnd.uniform(-0.5, 0.5), 2)))
        else:
            name, big = rnd.choice([("QFN-32", 2.0), ("QFN-48", 3.0), ("QFN-72", 3.6)])
            bonds.append(dict(pkg=name, die=round(rnd.uniform(0.85, 1.0) * big, 2), pitch=round(rnd.uniform(0.09, 0.12), 3), d=rnd.choice([0.018, 0.0203]), dx=round(rnd.uniform(-0.05, 0.05), 2), dy=round(rnd.uniform(-0.05, 0.05), 2)))
    heats = [dict(die=d, vias=v, via=min(1.2, 4.6 / max(1, v - 1)), solder=s, planes=p, glue=g, glueT=t, watt=w, speed=a) for d, v, s, p, g, t, w, a in (
        ([2.09, 2.51], 4, True, 2, 0.25, 0.020, 1.0, 0), ([2.09, 2.51], 4, False, 2, 0.25, 0.020, 1.0, 0), ([1.76, 1.76], 3, True, 2, 0.25, 0.020, 0.5, 0), ([4.0, 4.0], 6, True, 2, 2.0, 0.025, 2.0, 0),
        ([2.09, 2.51], 0, True, 2, 0.25, 0.020, 1.0, 0), ([2.09, 2.51], 0, True, 0, 0.25, 0.020, 1.0, 0), ([2.09, 2.51], 4, True, 2, 0.25, 0.020, 1.0, 2.5), ([3.0, 3.0], 1, True, 2, 2.0, 0.025, 0.05, 1.0))]
    B.mkdir(exist_ok=True)
    (B / "widget.js").write_text(HEAD, encoding="utf-8")
    (B / "widget.json").write_text(json.dumps(dict(bond=bonds, heat=heats)), encoding="utf-8")
    p = subprocess.run([exe, str(B / "widget.js"), str(ROOT / "src" / "widgets"), str(B / "widget.json")], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode:
        return False, p.stdout.decode("utf-8", "replace")[-1500:]
    js = json.loads(p.stdout)
    faulty = 0
    for o, got in zip(bonds, js["bond"]):
        pkg = PACKAGES[o["pkg"]]
        dia = bond.plan(bond.ring(pkg, o["die"], o["pitch"]), pkg, o["d"])
        bond.move(dia, o["dx"], o["dy"])
        want = bond.numbers(dia, bond.check(dia))
        faulty += any(want["faults"].values())
        if got["faults"] != list(want["faults"].values()) or any(abs(got[k] - want[k]) > 1e-6 * max(1, abs(want[k])) for k in ("gap", "ball_gap", "lo", "hi", "steep", "total")):
            return False, f"打线图对不上：{o}\n  部件 {got}\n  Python {want}"
    far = 0.0
    back = {"glueT": "glue", "glue": "glue_k"}
    cases = [{**{back.get(k, k): v for k, v in o.items()}, "vias": (o["vias"], o["vias"]), "die": tuple(o["die"])} for o in heats]
    for o, got, want in zip(heats, js["heat"], qfn.many(cases)):
        off = max(abs(got["theta"] - want["theta"]), abs(got["pad"] - want["pad"]), 100 * abs(got["top"] - want["top"]))
        far = max(far, off)
        if off > 0.02 or got["cells"] != want["cells"]:
            return False, f"散热对不上：{o}\n  部件 {got}\n  Python {want}"
    return True, f"打线图 {len(bonds)} 组（{faulty} 组不合规则）完全一致；散热 {len(heats)} 组最多差 {far:.4f} K/W"


if __name__ == "__main__":
    good, text = compare()
    print(("PASS  " if good else "FAIL  ") + text)
    sys.exit(0 if good else 1)
