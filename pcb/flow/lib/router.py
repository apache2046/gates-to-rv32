"""布线器：把同一个网络的焊盘用铜线连起来，谁也不碰谁。不需要 KiCad。

一条线好走，难的是几十条线抢同一块地方。先布的占了好位置，后布的就过不去。办法是谈判：
    1 第一轮谁都可以压着谁走，只是压着要多付钱。
    2 一轮走完，看哪里有两条线抢着用。那里从此变贵（记住历史），抢的线拆掉重走。
    3 一轮比一轮罚得重。有别的路可走的先让开，直到谁也不压着谁。
这是 McMurchie 和 Ebeling 1995 年给 FPGA 写的 PathFinder；布电路板同样管用。

内层是整片的地和电源：这些网络的贴片焊盘不用互相连，各自找最近的地方打一个过孔下去就行。
"""
from __future__ import annotations

import math
import time

from . import search
from .walls import SLACK, Walls, away, outline, to_segment


class Net:
    """一个网络：要连起来的几团焊盘，和它现在走的路。"""

    def __init__(self, w: Walls, name: str, terms: list[dict]):
        c = w.classes[w.cls(name)]
        self.name, self.cls, self.terms = name, c, terms       # terms：每团是 {格点: 离焊盘中心多远的价钱}
        self.kind = w.kinds.index((c["track"], c["clearance"]))
        self.via = w.vkinds.index((c["via"], c["drill"], c["clearance"]))
        self.paths: list[list[int]] = []                       # 每段路是一串格点；跳到另一面就是过孔
        self.drops: set[int] = set()                           # 打到内层去的过孔
        self.marks: list[tuple[list, set]] = []                # 在地图上占过的地方，拆线时擦掉
        self.lost = 0                                          # 有几团找不到路


class Router:
    """use、vuse：每个格点上有几个网络占着（按来者的线宽算）；hist：这里抢得有多凶。"""

    def __init__(self, walls: Walls, hurry: float = 1, say=print):
        self.w, self.hurry, self.say = walls, hurry, say       # hurry 的意思见 search.py
        self.calm = hurry == 1                                 # 小板从头到尾不着急
        self.use = [[0] * (2 * walls.N) for _ in walls.kinds]
        self.vuse = [[0] * walls.N for _ in walls.vkinds]
        self.hist = [0.0] * (2 * walls.N)
        self.moves = search.moves(walls)
        self.learn = 0.5                                       # 抢过一次，历史加多少；0 就是没有记性
        self.together = False                                  # 僵住时附近的线一起拆掉再走（实验用）
        self.looked, self.log, self.discs = 0, [], {}
        self.nets = [Net(walls, n, t) for n, t in terminals(walls).items()]

    # ---- 占地方、让地方 ----------------------------------------------------------------------
    def disc(self, radius: float) -> list[int]:
        """半径 radius 的圆里有哪些格点，写成相对圆心的编号差。"""
        w, key = self.w, round(radius, 4)
        if key not in self.discs:
            n = int(radius / w.g) + 1
            self.discs[key] = [dx + dy * w.W for dy in range(-n, n + 1) for dx in range(-n, n + 1)
                               if away(dx, dy) * w.g < radius - 1e-9]
        return self.discs[key]

    def put(self, net: Net) -> None:
        """把线放到地图上：以每个格点为圆心盖一个章，半径 = 自己的半宽 + 间距 + 来者的半宽。"""
        w, c = self.w, net.cls
        line, holes = ({*()}, {*()}), set(net.drops)
        for path in net.paths:
            for a, b in zip(path, path[1:] + path[-1:]):
                line[a // w.N].add(a % w.N)
                if abs(a - b) == w.N:
                    holes.add(a % w.N)
        half, vhalf = c["track"] / 2, c["via"] / 2

        def stamp(table, nodes, radius, side=0):
            d = self.disc(radius)
            spots = {i + e for i in nodes for e in d}
            return {side * w.N + i for i in spots if 0 <= i < w.N}

        for k, (track, gap) in enumerate(w.kinds):
            gap = max(gap, c["clearance"]) + track / 2 + SLACK
            for s in (0, 1):
                self._mark(net, self.use[k], stamp(self.use[k], line[s], half + gap, s)
                           | stamp(self.use[k], holes, vhalf + gap, s))
        for k, (via, drill, gap) in enumerate(w.vkinds):
            gap = max(gap, c["clearance"]) + via / 2 + SLACK
            apart = max(vhalf + gap, c["drill"] / 2 + drill / 2 + 0.25)      # 孔壁之间也要留够
            self._mark(net, self.vuse[k], stamp(self.vuse[k], line[0] | line[1], half + gap)
                       | stamp(self.vuse[k], holes, apart))

    @staticmethod
    def _mark(net, table, nodes) -> None:
        for i in nodes:
            table[i] += 1
        net.marks.append((table, nodes))

    def lift(self, net: Net) -> None:
        """拆掉一个网络的线。"""
        for table, nodes in net.marks:
            for i in nodes:
                table[i] -= 1
        net.marks, net.paths, net.drops, net.lost = [], [], set(), 0

    def fights(self, net: Net) -> set[int]:
        """这个网络的哪些格点还和别人抢着。自己的章算 1，多出来的就是别人。"""
        use, vuse, N = self.use[net.kind], self.vuse[net.via], self.w.N
        out = {i for p in net.paths for i in p if use[i] > 1}
        for p in net.paths:
            for a, b in zip(p, p[1:]):
                if abs(a - b) == N and vuse[a % N] > 1:
                    out |= {a, b}
        return out | {q for i in net.drops if vuse[i] > 1 for q in (i, i + N)}

    # ---- 一个网络 ----------------------------------------------------------------------------
    def _find(self, net, start, goal, press, aim=(), to_plane=False):
        path, drop, looked = search.find(self.w, self, net, start, goal, press, aim, to_plane)
        self.looked += looked
        return path, drop

    def route(self, net: Net, press: float) -> None:
        if net.name in self.w.planes:
            self._to_plane(net, press)
            return
        left = list(net.terms)
        mid = min(range(len(left)), key=lambda k: self._crowd(left, k))
        tree = dict(left.pop(mid))                             # 从最靠中间的焊盘长出去，
        while left:                                            # 每次连上最近的一团
            goal = {i: c for t in left for i, c in t.items()}
            path, _ = self._find(net, tree, goal, press, self._nearest(tree, left))
            if path is None:
                net.lost += len(left)
                return
            net.paths.append(path)
            tree.update(left.pop(next(k for k, t in enumerate(left) if path[-1] in t)))
            tree.update((i, 0.0) for i in path)

    def _nearest(self, tree, left) -> dict:
        """不着急的时候不指方向；着急的时候，朝着离长好的那一片最近的一团走。"""
        if self.calm:
            return {}
        X, Y, some = self.w.X, self.w.Y, list(tree)[::3]
        return min(left, key=lambda t: min((X[i] - X[j]) ** 2 + (Y[i] - Y[j]) ** 2
                                           for j in list(t)[:1] for i in some))

    def _crowd(self, terms, k) -> float:
        """第 k 团到别的各团一共多远。"""
        w = self.w
        at = [(sum(w.X[i] for i in t) / len(t), sum(w.Y[i] for i in t) / len(t)) for t in terms]
        return math.fsum(away(at[k][0] - x, at[k][1] - y) for x, y in at)

    def _to_plane(self, net: Net, press: float) -> None:
        """每团焊盘各自找一条最短的路去内层；碰到自己已经打好的过孔也行。"""
        mine = dict(self.w.drawn.get(net.name, {}))
        for t in sorted(net.terms, key=len):
            path, drop = self._find(net, t, mine, press, to_plane=True)
            if path is None:
                net.lost += 1
                continue
            if len(path) > 1:
                net.paths.append(path)
            if drop:
                n = path[-1] % self.w.N
                net.drops.add(n)
                mine[n] = mine[n + self.w.N] = 0.0

    # ---- 一轮一轮谈判 ------------------------------------------------------------------------
    def run(self, rounds: int = 150) -> bool:
        """返回是不是全部布通。每一轮的情况记在 self.log 里。"""
        nets = [n for n in self.nets if len(n.terms) > (0 if n.name in self.w.planes else 1)]
        nets.sort(key=lambda n: (n.name in self.w.planes, self._span(n)))    # 短的先走，电源最后
        todo, press, t0 = nets, 0.6, time.time()
        best, stale, stuck, bad = 1 << 30, 0, 0, {}
        for r in range(1, rounds + 1):
            self.looked = 0
            for n in todo:
                self.lift(n)
                self.route(n, press)
                self.put(n)
            bad = {n.name: c for n in nets for c in [self.fights(n)] if c}
            for c in bad.values():
                for i in c:
                    self.hist[i] += self.learn
            points = sum(map(len, bad.values()))
            self.log.append({"round": r, "routed": len(todo), "fighting": len(bad),
                             "points": points, "looked": self.looked})
            self._tell(nets, bad, time.time() - t0)
            if not bad:
                if not self.calm:
                    self.polish(nets, t0)
                return not any(n.lost for n in nets)
            todo = [n for n in nets if n.name in bad]
            stale, best = 0 if points < best else stale + 1, min(best, points)
            press = min(press * 1.4, 12.0)                     # 罚款有上限：再高，历史就说不上话了
            if stale >= 8:                                     # 僵住了：旁边的线不动，抢的人让不开
                stuck, stale, best = stuck + 1, 0, 1 << 30
                todo += self._near(nets, bad, min(1.5 * stuck, 6.0) if self.together else 1.5)
                self.say(f"  第 {r:3} 轮以后僵住了：附近的线也重走，一共 {len(todo)} 个网络")
                if self.together:
                    press = 1.5
                    for n in todo:
                        self.lift(n)
        for name, c in sorted(bad.items()):
            x, y = self._mm(min(c))
            self.say(f"  还在抢：{name}，在 ({x:.1f}, {y:.1f}) 一带")
        return False

    def polish(self, nets: list[Net], t0: float) -> None:
        """着急布出来的线，难免多拐几个弯。都布通以后，每个网络不着急地重走一次，别的线都不动。

        用不着再让路了，所以也不分横竖：能在一面走完，就不打过孔。前面的让开一点，后面的又更直，所以走两遍。
        """
        self.hurry, self.looked, self.hist = 1, 0, [0.0] * len(self.hist)
        self.moves = search.moves(self.w, 1.0)
        before = self.result()
        for n in nets * 2:
            old = n.paths, n.drops
            self.lift(n)
            self.route(n, 50.0)                                # 压着别人走要贵 50 倍：等于不许
            self.put(n)
            if n.lost or self.fights(n):                       # 没有更好的走法：照原来的样子放回去
                self.lift(n)
                n.paths, n.drops = old
                self.put(n)
        after = self.result()
        self.log.append({"round": self.log[-1]["round"] + 1, "routed": len(nets), "fighting": 0,
                         "points": 0, "looked": self.looked, "polish": True})
        self.say("  收拾一遍：" + "，".join(
            f"{name}从 {a:.0f} 减到 {b:.0f}{unit}" for name, a, b, unit in (
                ("线", *(sum(lengths(r).values()) for r in (before, after)), " mm"),
                ("线段", *(len(r["tracks"]) for r in (before, after)), " 根"),
                ("过孔", *(len(r["vias"]) for r in (before, after)), " 个")))
            + f"；看过 {self.looked} 个格点，{time.time() - t0:.1f} s")

    def _span(self, n: Net) -> int:
        """这个网络的焊盘散得多开：外框的半周长。"""
        x = [self.w.X[i] for t in n.terms for i in t]
        y = [self.w.Y[i] for t in n.terms for i in t]
        return max(x) - min(x) + max(y) - min(y)

    def _near(self, nets, bad, reach: float) -> list[Net]:
        """离抢的地方不到 reach 毫米、自己没有在抢的网络。"""
        N, d = self.w.N, self.disc(reach)
        spots = {i % N + e for c in bad.values() for i in c for e in d}
        return [n for n in nets if n.name not in bad
                and (any(i % N in spots for p in n.paths for i in p) or n.drops & spots)]

    def _tell(self, nets, bad, seconds: float) -> None:
        q = self.log[-1]
        if q["round"] < 10 or q["round"] % 10 == 0 or not bad:
            lost = " ".join(n.name for n in nets if n.lost)
            self.say(f"  第 {q['round']:3} 轮：走了 {q['routed']:3} 个网络，还有 {q['fighting']:3} 个在抢 "
                     f"{q['points']:5} 个格点，看过 {q['looked']:8} 个格点，{seconds:6.1f} s"
                     + (f"，没有路：{lost}" if lost else ""))

    # ---- 结果 --------------------------------------------------------------------------------
    def result(self) -> dict:
        """{"tracks": 线段, "vias": 过孔, "log": 每一轮}，坐标是毫米，从板子左上角算起。"""
        w = self.w
        tracks = [{"net": n, "side": s, "width": d, "a": list(a), "b": list(b)}
                  for n, s, d, pts in w.wires for a, b in zip(pts, pts[1:])]
        vias = [{"net": n, "at": [x, y], "size": s, "drill": d} for n, x, y, s, d in w.vias]
        for net in self.nets:
            holes = set(net.drops)
            for path in net.paths:
                run = [path[0]]
                for a, b in zip(path, path[1:]):
                    if abs(a - b) == w.N:                      # 换面：线在这里断开，打一个过孔
                        holes.add(a % w.N)
                        tracks += self._lines(net, run)
                        run = []
                    run.append(b)
                tracks += self._lines(net, run)
            vias += [{"net": net.name, "at": self._mm(i), "size": net.cls["via"],
                      "drill": net.cls["drill"]} for i in sorted(holes)]
        return {"tracks": tracks, "vias": vias, "log": self.log}

    def _mm(self, i: int) -> list[float]:
        return [round(self.w.X[i] * self.w.g, 4), round(self.w.Y[i] * self.w.g, 4)]

    def _lines(self, net: Net, run: list[int]) -> list[dict]:
        """一串格点 -> 线段，方向相同的并成一段。"""
        out, k = [], 0
        while k < len(run) - 1:
            d, m = run[k + 1] - run[k], k + 1
            while m < len(run) - 1 and run[m + 1] - run[m] == d:
                m += 1
            out.append({"net": net.name, "side": "F" if run[k] < self.w.N else "B",
                        "width": net.cls["track"], "a": self._mm(run[k]), "b": self._mm(run[m])})
            k = m
        return out


def lengths(res: dict) -> dict[str, float]:
    """每个网络的线一共多长，毫米。"""
    out: dict[str, float] = {}
    for t in res["tracks"]:
        (x0, y0), (x1, y1) = t["a"], t["b"]
        out[t["net"]] = out.get(t["net"], 0.0) + away(x1 - x0, y1 - y0)
    return out


# ---- 每个网络有哪几团焊盘要连 ----------------------------------------------------------------
def terminals(w: Walls) -> dict[str, list[dict]]:
    """{网络: [{格点: 价钱}, …]}。通孔焊盘两面都算；事先画好的线连着的几块焊盘，合成一团。

    内层有铜皮的网络，只留下还没有碰到铜皮的那几团：通孔焊盘自己就穿过内层。
    """
    groups: dict[str, dict] = {}
    for p in w.board["pads"]:
        if p["net"] not in w.ids:
            continue
        key = (p["ref"], p["pad"], tuple(p["at"]), "" if p["through"] else p["side"])
        spot = groups.setdefault(p["net"], {}).setdefault(key, {"nodes": {}, "pads": []})
        spot["nodes"].update(_inside(w, p))
        spot["pads"].append(p)
    out = {}
    for name, spots in groups.items():
        joined = _join(w, name, list(spots.values()))
        if name in w.planes:
            joined = [t for t, down in joined if not down]
        else:
            joined = [t for t, _ in joined]
        out[name] = joined
    return out


def _inside(w: Walls, p: dict) -> dict[int, float]:
    """焊盘里面的格点。离中心越远越贵：线最好接在焊盘中间。"""
    (x0, y0, x1, y1), dist = outline(p)
    (cx, cy), g, out = p["at"], w.g, {}
    for iy in range(max(1, math.ceil(y0 / g)), min(w.H - 2, math.floor(y1 / g)) + 1):
        for ix in range(max(1, math.ceil(x0 / g)), min(w.W - 2, math.floor(x1 / g)) + 1):
            if dist(ix * g, iy * g) < -0.02:
                i = (w.N if p["side"] == "B" else 0) + iy * w.W + ix
                out[i] = 0.8 * search.STEP * away(ix * g - cx, iy * g - cy) / g
    if not out:
        raise ValueError(f"{p['ref']}.{p['pad']} 里一个格点也没有：格子太大")
    return out


def _join(w: Walls, name: str, spots: list[dict]) -> list[tuple[dict, bool]]:
    """用事先画好的线和过孔把几块焊盘并成一团。返回 [(格点, 有没有通到内层)]。"""
    wires = [(s, d, pts) for n, s, d, pts in w.wires if n == name]
    vias = [(x, y, size) for n, x, y, size, _ in w.vias if n == name]
    things = [("pad", s) for s in spots] + [("wire", v) for v in wires] + [("via", v) for v in vias]
    boss = list(range(len(things)))                            # 并查集：每样东西跟着哪个头

    def head(i):
        while boss[i] != i:
            i = boss[i]
        return i

    for i, a in enumerate(things):
        for j in range(i):
            if _touch(a, things[j]):
                boss[head(i)] = head(j)
    teams: dict[int, tuple] = {}
    for i, (kind, t) in enumerate(things):
        nodes, down, pads = teams.get(head(i), ({}, False, 0))
        holes = []
        if kind == "pad":
            nodes, pads = {**nodes, **t["nodes"]}, pads + 1
            holes = [p["at"] for p in t["pads"] if p["through"]]
        elif kind == "via":
            holes = [t[:2]]
        else:                                                  # 线的中间也接得上
            nodes = {**nodes, **_along(w, *t)}
        teams[head(i)] = nodes, down or any(_over_plane(w, name, *q) for q in holes), pads
    w.drawn[name] = {i: 0.0 for nodes, down, _ in teams.values() if down for i in nodes
                     if name in w.planes and wires}
    return [(nodes, down) for nodes, down, pads in teams.values() if pads]


def _along(w: Walls, side: str, width: float, pts: list) -> dict[int, float]:
    """一根事先画好的线，中间有哪些格点。"""
    out, g = {}, w.g
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        for iy in range(math.floor(min(y0, y1) / g), math.ceil(max(y0, y1) / g) + 1):
            for ix in range(math.floor(min(x0, x1) / g), math.ceil(max(x0, x1) / g) + 1):
                if to_segment(ix * g, iy * g, x0, y0, x1, y1) < width / 2 - 0.04:
                    out[(w.N if side == "B" else 0) + iy * w.W + ix] = 0.0
    return out


def _over_plane(w: Walls, name: str, x: float, y: float) -> bool:
    """在这里穿过内层，碰不碰得到这个网络自己的铜皮。"""
    if name not in w.planes:
        return False
    region = w.region[name]
    return region is None or region[round(y / w.g) * w.W + round(x / w.g)]


def _touch(a, b) -> bool:
    """两样铜碰没碰到。"""
    (ka, ta), (kb, tb) = sorted((a, b), key=lambda t: ("pad", "via", "wire").index(t[0]))
    if ka == "pad":
        for p in ta["pads"]:
            dist = outline(p)[1]
            if kb == "via" and dist(*tb[:2]) < 0:
                return True
            if kb == "wire" and tb[0] == p["side"] and any(dist(*q) < 0 for q in tb[2]):
                return True
        return False
    if ka == "via":
        return kb == "wire" and any(away(ta[0] - x, ta[1] - y) < ta[2] / 2
                                    for x, y in tb[2])
    return ta[0] == tb[0] and any(
        to_segment(*q, *u, *v) < 1e-3 for p, o in ((ta, tb), (tb, ta))
        for q in p[2] for u, v in zip(o[2], o[2][1:]))
