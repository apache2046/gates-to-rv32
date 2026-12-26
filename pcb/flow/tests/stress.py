#!/usr/bin/env python3
"""布线器靠得住吗：把电阻和电容随机挪动零点几毫米，再布一次。每个种子都是一道新题。不需要 KiCad。

    stress.py core              九道题，三个进程同时做
    stress.py core -n 3 --no-history     抢过的地方不记账：看看没有记性会怎样
    stress.py core --together            僵住时把附近的线一起拆掉再走，不是一根一根来
    stress.py core --tight 1.2           线宽和间距都放大到 1.2 倍，题目更挤
"""
import json
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import board, router, walls  # noqa: E402


def one(seed: int, a) -> tuple:
    b = board.load(a.board)
    d = json.loads((b.OUT / "board.json").read_text(encoding="utf-8"))
    rnd, move = random.Random(seed), {}
    for p in d["pads"]:
        if p["ref"][0] in "RC" and seed:               # 0 号是原题
            dx, dy = move.setdefault(p["ref"], (rnd.randint(-3, 3) / 10, rnd.randint(-3, 3) / 10))
            p["at"] = [round(p["at"][0] + dx, 3), round(p["at"][1] + dy, 3)]
    rules = board.rules(b)
    for c in rules.values():
        c["track"] = round(c["track"] * a.tight, 3)
        c["clearance"] = round(c["clearance"] * a.tight, 3)
    t0 = time.time()
    w = walls.Walls(d, rules, b.PATTERNS, b.PLANES, b.VIAS, b.WIRES, b.GRID)
    r = router.Router(w, say=lambda *_: None)
    r.together = a.together
    if a.no_history:
        r.learn = 0.0
    ok = r.run(a.rounds)
    res = r.result()
    return (seed, ok, len(r.log), r.log[-1]["fighting"], time.time() - t0, len(res["vias"]),
            sum(router.lengths(res).values()))


def main() -> int:
    ap = board.parser(__doc__)
    ap.add_argument("board")
    ap.add_argument("-n", type=int, default=9, help="几道题")
    ap.add_argument("--rounds", type=int, default=150, help="每道题最多谈判几轮")
    ap.add_argument("--tight", type=float, default=1.0)
    ap.add_argument("--together", action="store_true")
    ap.add_argument("--no-history", action="store_true")
    a = ap.parse_args()
    good = 0
    with ProcessPoolExecutor(3) as pool:
        for seed, ok, n, left, t, vias, mm in pool.map(one, range(a.n), [a] * a.n):
            good += ok
            print(f"  第 {seed} 题：{'布通' if ok else f'还有 {left} 个网络在抢'}，{n} 轮，{t:.0f} s，"
                  f"{vias} 个过孔，{mm:.0f} mm", flush=True)
    print(f"{'PASS' if good == a.n else 'FAIL'}  stress {a.board}：{a.n} 道题布通 {good} 道")
    return 0 if good == a.n else 1


if __name__ == "__main__":
    sys.exit(main())
