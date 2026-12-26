#!/usr/bin/env python3
"""摆放：count4 的 20 个器件摆在哪里、朝哪边，飞线才短？随便摆、程序摆、一个一个想好了摆，各布一次线来比。

    place.py all                  六种摆法全做一遍，各布一次线，列成一张表
    place.py random --seed 1      随便摆：只要不重叠、不出界
    place.py anneal               从随便摆的开始，模拟退火
    place.py anneal --rules       同上，再加上网表里没有写的几条规矩（下面的 FIXED 和 NEAR）
    place.py hand                 pcb/flow/boards/count4.py 里逐个写定的那一份
    place.py yours --file 文件    你自己的摆放：一行一个器件，写位号、x、y、角度

每一种都画一张图，放在 build/ 里，用浏览器打开。
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from parts import HERE, Desk, ratsnest, turn, wide

EDGE = 0.5                                             # 外框离板边至少这么远，毫米
# 网表里没有写、程序自己不会知道的事。插座靠边；按键在手指够得到的地方；四个灯排成一列，从上到下读数；
# 三个电容各有各要守着的电源脚。
FIXED = ("J1", "SW1", "SW2", "D1", "D2", "D3", "D4")
NEAR = [("C4.1", "U1.5"), ("C3.1", "U2.16"), ("C2.1", "J1.1")]


class Layout:
    """一种摆法，和它的飞线有多长。挪一个器件，只重算它碰到的那几个网络。"""

    def __init__(self, desk: Desk, place: dict, near=()):
        self.desk, self.at, (self.w, self.h) = desk, dict(place), desk.board["size"]
        self.pins: dict[str, list] = {}                # 网络 -> [(位号, 焊盘离器件中心多远), …]
        for ref, part in desk.parts.items():
            for p in part.pads:
                if p["net"] in desk.board["nets"]:
                    self.pins.setdefault(p["net"], []).append((ref, p["at"]))
        self.of = {ref: [n for n, q in self.pins.items() if any(r == ref for r, _ in q)]
                   for ref in desk.parts}
        spot = {f"{r}.{p['pad']}": (r, p["at"]) for r, d in desk.parts.items() for p in d.pads}
        self.near = [(spot[a], spot[b]) for a, b in near]
        self.mm = {n: self._net(n) for n in self.pins}

    def where(self, pin) -> tuple[float, float]:
        ref, (dx, dy) = pin
        x, y, a = self.at[ref]
        u, v = turn(dx, dy, a)
        return x + u, y + v

    def _net(self, n: str) -> float:
        return sum(math.dist(a, b) for a, b in ratsnest.tree([self.where(p) for p in self.pins[n]]))

    def far(self) -> float:
        """该紧挨着的，一共离了多远。"""
        return sum(math.dist(self.where(a), self.where(b)) for a, b in self.near)

    def total(self) -> float:
        return sum(self.mm.values())

    def fits(self, refs) -> bool:
        """refs 这几个器件现在的位置：不出界，不和别人重叠。"""
        frames = {r: self.desk.parts[r].frame(self.at[r]) for r in self.at}
        for r in refs:
            x0, y0, x1, y1 = frames[r]
            if x0 < EDGE or y0 < EDGE or x1 > self.w - EDGE or y1 > self.h - EDGE:
                return False
            for q, (u0, v0, u1, v1) in frames.items():
                if q != r and x0 < u1 and u0 < x1 and y0 < v1 and v0 < y1:
                    return False
        return True

    def attempt(self, new: dict, accept) -> bool:
        """把 new = {位号: 位置} 试一下。摆得下，而且 accept(代价变了多少) 说行，就留下；不然放回去。
        代价 = 飞线的长度 + 5 × 该紧挨着的离了多远。"""
        old = {r: self.at[r] for r in new}
        nets = {n for r in new for n in self.of[r]}
        before = sum(self.mm[n] for n in nets) + 5 * self.far()
        self.at.update(new)
        if self.fits(new):
            mm = {n: self._net(n) for n in nets}
            if accept(sum(mm.values()) + 5 * self.far() - before):
                self.mm.update(mm)
                return True
        self.at.update(old)
        return False


def scatter(desk: Desk, rnd: random.Random, keep=()) -> dict:
    """随便摆：大的先放，碰到别人就换个地方再试。keep 里的不动。"""
    w, h = desk.board["size"]
    area = {r: (p.box[2] - p.box[0]) * (p.box[3] - p.box[1]) for r, p in desk.parts.items()}
    lay = Layout(desk, desk.hand)
    lay.at = {r: desk.hand[r] for r in keep}
    for ref in sorted((r for r in desk.parts if r not in keep), key=lambda r: (-area[r], r)):
        while True:
            lay.at[ref] = (round(rnd.uniform(0, w), 1), round(rnd.uniform(0, h), 1),
                           90 * rnd.randrange(4))
            if lay.fits([ref]):
                break
    return lay.at


def anneal(desk: Desk, seed: int = 1, rules: bool = False, steps: int = 30000, watch=None) -> dict:
    """模拟退火。每一步：随便挑一个器件，挪一下、转一下，或者和另一个对调。"""
    rnd = random.Random(seed)
    keep = FIXED if rules else ()
    lay = Layout(desk, scatter(desk, rnd, keep), NEAR if rules else ())
    free = [r for r in desk.parts if r not in keep]
    hot, cold = 15.0, 0.05                             # 开始时变长 15 mm 也常常收，最后只收变短的
    for k in range(steps):
        t = hot * (cold / hot) ** (k / steps)
        ref = rnd.choice(free)
        x, y, a = lay.at[ref]
        kind = rnd.random()
        if kind < 0.15:                                # 对调位置，各自的朝向不变
            other = rnd.choice(free)
            u, v, c = lay.at[other]
            new = {ref: (u, v, a), other: (x, y, c)}
        elif kind < 0.35:
            new = {ref: (x, y, (a + 90 * rnd.randint(1, 3)) % 360)}
        else:                                          # 挪动：烫的时候跳得远，凉了只挪一点点
            far = 0.3 + 12 * math.sqrt(t / hot)
            new = {ref: (round(x + rnd.gauss(0, far), 1), round(y + rnd.gauss(0, far), 1), a)}
        lay.attempt(new, lambda d, t=t: d <= 0 or rnd.random() < math.exp(-d / t))
        if watch and k % (steps // 60) == 0:
            watch(k, t, lay)
    return lay.at


def read(f: Path) -> dict:
    """摆放表：一行一个器件，位号 x y 角度；# 后面是注释。"""
    rows = [line.split("#")[0].split() for line in f.read_text(encoding="utf-8").splitlines()]
    return {q[0]: (float(q[1]), float(q[2]), float(q[3]) % 360) for q in rows if q}


def make(desk: Desk, how: str, seed: int, file: str | None = None) -> dict:
    if how == "hand":
        return desk.hand
    if how == "yours":
        return {**desk.hand, **read(Path(file))}
    if how == "random":
        return scatter(desk, random.Random(seed))
    return anneal(desk, seed, rules=how == "rules")


def measure(how: str, seed: int, grid: float, file: str | None = None) -> dict:
    """一种摆法：飞线多长、交叉几次，布出来多长、几个过孔，电容离它该守着的脚多远。"""
    desk = Desk("count4")
    place = make(desk, how, seed, file)
    lay = Layout(desk, place, NEAR)
    board = desk.build(place)
    rats = ratsnest.lines(board)
    t0 = time.time()
    r, ok, res = desk.route(board, grid)
    bad = desk.judge(board, res)
    return {"how": how, "seed": seed, "rats": round(lay.total(), 1), "cross": ratsnest.crossings(rats),
            "far": round(lay.far(), 1), "fits": lay.fits(place),
            "mm": round(sum(math.dist(t["a"], t["b"]) for t in res["tracks"]), 1),
            "vias": len(res["vias"]), "rounds": len(r.log), "ok": ok and not bad,
            "seconds": round(time.time() - t0, 1), "place": place, "rat_lines": rats,
            "tracks": res["tracks"], "via_list": res["vias"]}


NAMES = {"random": "随便摆", "anneal": "退火", "rules": "退火，加规矩", "hand": "逐个摆", "yours": "你的"}


def table(rows: list[dict]) -> None:
    print("  摆法             飞线   交叉    布好的线   过孔    谈判   三个电容离它们的脚")
    for q in rows:
        name = NAMES[q["how"]] + (f" {q['seed']}" if q["how"] == "random" else "")
        print(f"  {wide(name, 14)}{q['rats']:6.1f} mm {q['cross']:4d} 次 {q['mm']:7.1f} mm {q['vias']:4d} 个"
              f" {q['rounds']:4d} 轮 {q['far']:8.1f} mm" + ("" if q["ok"] else "   没有布通")
              + ("" if q["fits"] else "   有重叠或者出界"))


def web(desk: Desk) -> dict:
    """给网页部件 pcblayout_place 的数据：器件的外框和焊盘，都从器件自己的中心算起。"""
    parts = []
    for ref, part in desk.parts.items():
        pads: dict = {}
        for p in part.pads:                            # 通孔焊盘两面各有一份，只画一份
            w, h = p["size"] if round(p["angle"]) % 180 == 0 else p["size"][::-1]
            net = p["net"] if p["net"] in desk.board["nets"] else ""
            x, y = (round(v, 4) for v in p["at"])
            pads[x, y] = [x, y, w, h, net, p["radius"] * 2 >= min(w, h) - 1e-6]
        parts.append({"ref": ref, "box": [round(v, 4) for v in part.box], "pads": list(pads.values())})
    spot = {f"{q['ref']}.{p['pad']}": [q["ref"], *(round(v, 4) for v in p["at"])] for q in parts for p in desk.parts[q["ref"]].pads}
    return {"w": desk.board["size"][0], "h": desk.board["size"][1], "parts": parts, "fixed": list(FIXED),
            "near": [spot[a] + spot[b] for a, b in NEAR]}


def picture(q: dict) -> str:
    """画成 build/ 里的一张 SVG。"""
    import view                                        # pcb/flow/view.py
    f = HERE / "build" / f"place_{q['how']}{q['seed'] or ''}.svg"
    f.parent.mkdir(exist_ok=True)
    board = Desk("count4").build(q["place"])
    f.write_text(view.draw(board, {"tracks": q["tracks"], "vias": q["via_list"]}), encoding="utf-8")
    return f"build/{f.name}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("how", choices=["all", "random", "anneal", "hand", "yours", "web"])
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--rules", action="store_true")
    ap.add_argument("--file")
    ap.add_argument("--grid", type=float, default=0.2, help="布线的格子，毫米；0.1 更准，慢四倍")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.how == "web":
        print(json.dumps(web(Desk("count4")), ensure_ascii=False))
        return 0
    if a.how == "yours" and not a.file:
        ap.error("yours 要用 --file 说清楚是哪个文件")
    if a.how != "all":
        how = "rules" if a.how == "anneal" and a.rules else a.how
        q = measure(how, 0 if how in ("hand", "yours") else a.seed, a.grid, a.file)
        table([q])
        print("  图：", picture(q))
        return 0 if q["ok"] and q["fits"] else 1
    jobs = [("random", 1), ("random", 2), ("random", 3), ("anneal", 1), ("rules", 1), ("hand", 0)]
    with ProcessPoolExecutor(3) as pool:
        rows = list(pool.map(measure, *zip(*jobs), [a.grid] * len(jobs)))
    if a.json:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    table(rows)
    for q in rows:
        picture(q)
    good = all(q["ok"] for q in rows)
    print("PASS  六种摆法都布通了；图在 build/place_*.svg" if good else "FAIL  有的摆法布不通")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
