"""六十行的布局工具：把一份真的网表摆进方格里，让线尽量短。办法叫模拟退火。

    python3 anneal.py build/serial.json              随便摆 / 只许变好 / 退火，三种结果比线长
    python3 anneal.py build/serial.json --json       给网页画图用

规则很简单：随便挑两格，把里面的东西对调，看总线长变了多少。变短就留下；变长也有机会留下，机会随“温度”下降越来越小。
线长按外框算：一根线连着的所有单元，用一个最小的长方形框住，取它的半个周长。
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path


def load(path: str) -> tuple[list[str], list[list[int]]]:
    """网表 → 单元和连线。触发器和专供它用的那张查找表住同一格，和真的工具一样"""
    mods = json.loads(Path(path).read_text(encoding="utf-8"))["modules"].values()
    top = max(mods, key=lambda m: len(m["cells"]))
    luts, ffs, out = {}, {}, {}
    for n, c in top["cells"].items():
        k = c["connections"]
        if c["type"] == "SB_LUT4":
            luts[n] = {"in": [k[p][0] for p in ("I0", "I1", "I2", "I3")], "o": k["O"][0]}
        elif c["type"].startswith("SB_DFF"):
            ffs[n] = {"in": [b for p in ("D", "E", "R", "S") if p in k for b in k[p]], "o": k["Q"][0]}
    readers = [b for c in (*luts.values(), *ffs.values()) for b in c["in"]]
    cells, used = [], set()
    for n, f in ffs.items():
        pair = next((m for m, c in luts.items() if m not in used and c["o"] == f["in"][0] and readers.count(c["o"]) == 1), None)
        used.add(pair)
        cells.append({"in": (luts[pair]["in"] if pair else []) + f["in"][1 if pair else 0:], "o": f["o"]})
    cells += [c for n, c in luts.items() if n not in used]
    for i, c in enumerate(cells):
        out[c["o"]] = i
    nets: dict[int, set[int]] = {}
    for i, c in enumerate(cells):
        for b in c["in"]:
            if b in out and out[b] != i:
                nets.setdefault(out[b], {out[b]}).add(i)
    return cells, [sorted(s) for s in nets.values()]


def place(n: int, nets: list[list[int]], side: int, seed: int, hot: bool, frames: list | None = None) -> float:
    rng = random.Random(seed)
    grid = list(range(n)) + [-1] * (side * side - n)              # grid[格子] = 哪个单元；-1 是空格
    rng.shuffle(grid)
    pos = [0] * n
    for g, c in enumerate(grid):
        if c >= 0:
            pos[c] = g
    of = [[k for k, net in enumerate(nets) if c in net] for c in range(n)]

    def wire(k: int) -> int:
        xs, ys = [pos[c] % side for c in nets[k]], [pos[c] // side for c in nets[k]]
        return max(xs) - min(xs) + max(ys) - min(ys)
    cost = sum(wire(k) for k in range(len(nets)))
    temp, moves = (8.0 if hot else 0.0), 12 * n
    for step in range(70):
        if frames is not None:
            frames.append({"temp": round(temp, 3), "cost": cost, "pos": pos[:]})
        for _ in range(moves):
            a, b = rng.randrange(side * side), rng.randrange(side * side)
            ca, cb = grid[a], grid[b]
            if a == b or (ca < 0 and cb < 0):
                continue
            touched = set(of[ca] if ca >= 0 else ()) | set(of[cb] if cb >= 0 else ())
            old = sum(wire(k) for k in touched)
            for c, g in ((ca, b), (cb, a)):
                if c >= 0:
                    pos[c] = g
            d = sum(wire(k) for k in touched) - old
            if d <= 0 or (temp > 0 and rng.random() < math.exp(-d / temp)):
                grid[a], grid[b] = cb, ca
                cost += d
            else:
                for c, g in ((ca, a), (cb, b)):
                    if c >= 0:
                        pos[c] = g
        temp *= 0.9
    if frames is not None:
        frames.append({"temp": round(temp, 3), "cost": cost, "pos": pos[:]})
    return cost


def main() -> int:
    cells, nets = load(sys.argv[1])
    n, side = len(cells), math.ceil(math.sqrt(len(cells) * 1.25))
    frames: list[dict] = []
    warm = [place(n, nets, side, s, True, frames if s == 1 else None) for s in range(1, 6)]
    cold = [place(n, nets, side, s, False) for s in range(1, 6)]
    if "--json" in sys.argv:
        print(json.dumps({"n": n, "side": side, "nets": nets, "frames": frames, "warm": warm, "cold": cold}))
        return 0
    print(f"{n} 个单元，{len(nets)} 根线，{side} × {side} 格")
    print(f"随便摆      总线长 {frames[0]['cost']}")
    print("只许变好    总线长 " + "  ".join(map(str, cold)) + f"   五颗种子，平均 {sum(cold) / 5:.0f}")
    print("模拟退火    总线长 " + "  ".join(map(str, warm)) + f"   五颗种子，平均 {sum(warm) / 5:.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
