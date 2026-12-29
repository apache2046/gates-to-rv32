#!/usr/bin/env python3
"""用单元的人该知道的几件事，全部从 Liberty 里算出来。

    python3 behave.py fast          同一个单元，信号走哪个输入最快、最慢（make fast）
    python3 behave.py slew          输入的边沿越来越缓，延迟、输出边沿、能量各变多少（make slew；C= 换单元）
    python3 behave.py free          面积一样、驱动更强的单元：换上去不花地方（make free）
    加 --json 给画图的脚本用
"""
from __future__ import annotations

import collections
import json
import sys

from lib import arcs, delay, energy, inputs, load, look, ordinary, outputs, sites

SLEW, LOAD = 0.05, 0.005


def worst(c: dict, a: str, y: str, slew: float = SLEW, out: float = LOAD) -> float:
    d = delay(c, a, y, slew, out)
    return 1000 * max(d["rise"], d["fall"])


def fast(L: dict) -> list[dict]:
    out = []
    for n in ("nand2_1", "nand3_1", "nand4_1", "nor2_1", "nor3_1", "nor4_1", "a21oi_1", "a31oi_1", "o21ai_1", "a22oi_1", "a211oi_1", "xor2_1", "mux2_1", "maj3_1", "fa_1"):
        for y in outputs(L[n]):
            t = sorted((worst(L[n], a, y), a) for a in inputs(L[n]) if arcs(L[n], a, y))
            out.append({"cell": n, "out": y, "pins": [(a, d) for d, a in t]})
    return out


def slew(L: dict, name: str, out: float = 0.01) -> list[dict]:
    c = L[name]
    a, y = inputs(c)[0], outputs(c)[0]
    xs = arcs(c, a, y)[0]["cell_rise"]["x"]
    rows = []
    for s in xs:
        d = delay(c, a, y, s, out)
        own = next((p for p in c["power"] if p["pin"] == a and not p["from"] and p.get("rise_power")), None)
        pin = look(own["rise_power"], s) + look(own["fall_power"], s) if own else 0.0
        rows.append({"slew": 1000 * s, "delay": 500 * (d["rise"] + d["fall"]), "out": 500 * (d["trise"] + d["tfall"]), "energy": 1000 * (energy(c, a, y, s, out) + pin)})
    return rows


def free(L: dict) -> list[tuple]:
    by = collections.defaultdict(list)
    for c in L.values():
        if c["drive"] is not None and (ordinary(c) or c["kind"] in ("ff", "latch", "cg")):
            by[c["base"], sites(c)].append(c)
    out = []
    for (base, n), cs in sorted(by.items()):
        if len(cs) > 1:
            cs.sort(key=lambda c: c["drive"])
            lo, hi = cs[0], cs[-1]
            y = outputs(lo)[0]
            a = next(k["from"] for k in lo["arcs"] if k["to"] == y and k.get("cell_rise"))
            heavy = 0.03
            out.append((base, n, [c["drive"] for c in cs], worst(lo, a, y, out=heavy), worst(hi, a, y, out=heavy), 1000 * lo["pins"][a]["cap"], 1000 * hi["pins"][a]["cap"]))
    return out


def main(argv: list[str]) -> int:
    L, js = load(), "--json" in argv
    args = [a for a in argv if not a.startswith("-")]
    mode = args[0] if args else ""
    if mode == "fast":
        rows = fast(L)
        if js:
            print(json.dumps(rows))
            return 0
        print("输入边沿 50 ps，输出带 5 fF，取上升、下降里慢的（ps）。从快到慢：")
        for r in rows:
            p = r["pins"]
            print(f"  {r['cell'] + ' ' + r['out']:<16}" + "　".join(f"{a} {d:.0f}" for a, d in p) + f"　　慢的是快的 {p[-1][1] / p[0][1]:.2f} 倍")
    elif mode == "slew":
        name = args[1] if len(args) > 1 else "nand2_1"
        rows = slew(L, name)
        if js:
            print(json.dumps(rows))
            return 0
        print(f"{name}，输出带 10 fF，走第一个输入")
        print("  输入的边沿 ps   延迟 ps   输出的边沿 ps   翻一个来回内部花掉 fJ")
        for r in rows:
            print(f"  {r['slew']:>10.0f}{r['delay']:>12.0f}{r['out']:>13.0f}{r['energy']:>19.1f}")
    elif mode == "free":
        rows = free(L)
        if js:
            print(json.dumps(rows))
            return 0
        print("面积相同的几个大小号。延迟是带 30 fF 时较慢的那种边沿")
        print("  单元        格   大小号      延迟 ps：最小号 → 最大号   输入电容 fF")
        for base, n, ds, a, b, ca, cb in rows:
            print(f"  {base:<11}{n:>3}   {' '.join(map(str, ds)):<10}{a:>10.0f} → {b:<6.0f}{ca:>16.1f} → {cb:.1f}")
        print(f"共 {len(rows)} 种")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
