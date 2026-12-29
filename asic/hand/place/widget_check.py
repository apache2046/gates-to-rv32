#!/usr/bin/env python3
"""网页上那个“亲手摆十二个单元”的部件，线长算得对吗：同一批摆法，部件的 JavaScript 和这里的 Python 各算一遍。要 Node。"""
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
JS = HERE.parents[2] / "src/widgets/handplace_swap.js"
SITE, ROW = 0.46, 2.72


def length(d: dict, rows: list, flip: dict) -> float:
    pins = {c[0]: c for c in d["cells"]}
    nets: dict = {}
    for r, row in enumerate(rows):
        x = 0
        for c in row:
            _, w, ps, _ = pins[c]
            for n, px, py, _ in ps:
                nets.setdefault(n, []).append((x * SITE + (w * SITE - px if flip[c] else px), r * ROW + (ROW - py if r % 2 else py)))
            x += w
    return sum(max(a for a, _ in v) - min(a for a, _ in v) + max(b for _, b in v) - min(b for _, b in v) for v in nets.values())


def main() -> int:
    d = json.loads((HERE / "data/pair.json").read_text(encoding="utf-8"))
    print(f"{len(d['cells'])} 个单元，{len({p[0] for c in d['cells'] for p in c[2]})} 根线，两行各 {d['sites']} 格")
    if not shutil.which("node"):
        print("没有 Node，跳过和部件的比较")
        return 0
    rnd, cases = random.Random(1), []
    names = [c[0] for c in d["cells"]]
    for _ in range(200):
        rnd.shuffle(names)
        k = rnd.randint(4, 8)
        cases.append({"rows": [names[:k], names[k:]], "flip": {c: rnd.randint(0, 1) for c in names}})
    code = ("global.window={LAB_WIDGETS:{}};require(process.argv[1]);const f=require('fs');const [d,cs]=JSON.parse(f.readFileSync(0,'utf8'));const M=new window.LAB_WIDGETS.handplace_swap.model(d);"
            "console.log(JSON.stringify([M.length(M.book())[0],cs.map(c=>M.length(c)[0])]))")
    r = subprocess.run(["node", "-e", code, str(JS)], input=json.dumps([d, cases]), capture_output=True, text=True)
    if r.returncode:
        print("FAIL  部件跑不起来：" + r.stderr[-400:])
        return 1
    book, got = json.loads(r.stdout)
    b = [[c for c in sorted(d["book"], key=lambda c: d["book"][c][1]) if d["book"][c][0] == k] for k in (0, 1)]
    want = [length(d, c["rows"], c["flip"]) for c in cases]
    ok = all(abs(x - y) < 1e-6 for x, y in zip(got, want)) and abs(book - length(d, b, {c: v[2] for c, v in d["book"].items()})) < 1e-6
    print(f"{'PASS' if ok else 'FAIL'}  200 种随机的摆法，加上书里的一种（{book:.1f} µm），两边算的线长{'都一样' if ok else '不一样'}")
    return not ok


if __name__ == "__main__":
    sys.exit(main())
