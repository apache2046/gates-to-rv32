"""把一块板变成格点地图：线的中心走到这个格点上，会不会离别人太近？

板子切成 0.1 mm 的格点，正反两面各一张，编号连着排：正面是 0 … N-1，反面是 N … 2N-1。
线有宽度，格点没有。所以把别人的铜往外“描胖”一圈，胖出来的 = 间距 + 自己的半宽；
线的中心不踩进胖出来的圈里，边缘就隔得够开。每种线宽、每种过孔各描一张图：

    own[k][格点]    第 k 种线走到这里要看谁的脸色：FREE 随便走，WALL 谁都不行，其余是网络的编号
    vown[k][格点]   第 k 种过孔打在这里，同样的意思（过孔穿过整块板，正反面共用一张）

自己的网络可以踩进自己的圈：同一个网络的铜本来就连在一起。
"""
from __future__ import annotations

import math
from fnmatch import fnmatch

FREE, WALL = -1, -2
EDGE = 0.3                                             # 铜离板边，毫米
HOLE_GAP = 0.25                                        # 两个孔的孔壁之间
SLACK = 0.012                                          # 斜线从格点之间穿过，比格点量出来的近一点点，补上
Box = tuple                                            # (x0, y0, x1, y1)


def away(dx: float, dy: float) -> float:
    """横着差 dx、竖着差 dy 的两点相隔多远。

    不用 math.hypot 和 math.dist：它们的最后一位数字在 Python 3.10 前后不一样，两条一样省的路谁先谁后
    就会变，同一块板在两台电脑上布出来就不一样。乘、加、开平方在哪里算都是同一个结果。
    """
    return math.sqrt(dx * dx + dy * dy)


# ---- 一点离一个形状有多远，在里面是负数 ------------------------------------------------------
def to_box(px, py, cx, cy, hw, hh, r, cos, sin) -> float:
    """圆角矩形：中心、半宽、半高、圆角半径、转角。圆和长圆都是它的特例。"""
    dx, dy = px - cx, py - cy
    x, y = abs(dx * cos - dy * sin) - (hw - r), abs(dx * sin + dy * cos) - (hh - r)
    return away(max(x, 0.0), max(y, 0.0)) + min(max(x, y), 0.0) - r


def to_ring(px, py, ring) -> float:
    """多边形，顶点依次排列。"""
    best, inside = 1e9, False
    for (x0, y0), (x1, y1) in zip(ring[-1:] + ring[:-1], ring):
        best = min(best, to_segment(px, py, x0, y0, x1, y1))
        if (y0 > py) != (y1 > py) and px < x0 + (py - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside                        # 往右画一条射线，穿过奇数条边就是在里面
    return -best if inside else best


def to_segment(px, py, x0, y0, x1, y1) -> float:
    dx, dy = x1 - x0, y1 - y0
    n = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / n)) if n else 0.0
    return away(px - x0 - t * dx, py - y0 - t * dy)


def outline(p: dict) -> tuple[Box, object]:
    """一块焊盘 -> (外框, 距离函数)。"""
    if "ring" in p:
        ring = [tuple(q) for q in p["ring"]]
        return bounds(ring), lambda x, y: to_ring(x, y, ring)
    (cx, cy), (w, h), a = p["at"], p["size"], math.radians(p["angle"])
    cos, sin = math.cos(a), math.sin(a)
    ex, ey = (abs(w * cos) + abs(h * sin)) / 2, (abs(w * sin) + abs(h * cos)) / 2
    return (cx - ex, cy - ey, cx + ex, cy + ey), lambda x, y: to_box(
        x, y, cx, cy, w / 2, h / 2, p["radius"], cos, sin)


def bounds(pts) -> Box:
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    return min(xs), min(ys), max(xs), max(ys)


# ---- 地图 ------------------------------------------------------------------------------------
def class_of(net: str, patterns: list) -> str:
    """这个网络属于哪一类：从上到下，第一个名字对得上的；都对不上就是 Default。"""
    return next((c for p, c in patterns if fnmatch(net, p)), "Default")


class Walls:
    """一块板上不会动的东西：板边、焊盘、孔、禁止区，还有事先画好的线和过孔。"""

    def __init__(self, board: dict, classes: dict, patterns: list, planes=None, vias=(), wires=(),
                 grid: float = 0.1):
        """board     kipcb.py 写的 board.json：外形、焊盘、孔、网络
        classes   {类别: {"track": 线宽, "clearance": 间距, "via": 过孔直径, "drill": 孔径}}
        patterns  [(网络名或通配符, 类别)]，先写的优先，都不中就是 Default
        planes    {网络: (范围, [挖掉的范围, …])}：在内层有整片铜皮的网络。范围是多边形，None 是整块板
        vias      [(网络, x, y, 直径, 孔径)]：事先打好的过孔，比如芯片肚子底下散热的那几个
        wires     [(网络, "F" 或 "B", 线宽, [(x, y), …])]：事先画好的线"""
        self.board, self.classes, self.patterns = board, classes, patterns
        self.planes, self.vias, self.wires, self.g = planes or {}, list(vias), list(wires), grid
        w, h = board["size"]
        self.W, self.H = round(w / grid) + 1, round(h / grid) + 1
        self.N = self.W * self.H
        self.X = [i % self.W for i in range(self.N)] * 2
        self.Y = [i // self.W for i in range(self.N)] * 2
        self.ids = {n: i for i, n in enumerate(board["nets"])}
        self.kinds = sorted({(c["track"], c["clearance"]) for c in classes.values()})
        self.vkinds = sorted({(c["via"], c["drill"], c["clearance"]) for c in classes.values()})
        self.own = [[FREE] * (2 * self.N) for _ in self.kinds]
        self.vown = [[FREE] * self.N for _ in self.vkinds]
        self._edge()
        for p in board["pads"]:
            self._pad(p)
        for q in board["holes"]:
            self._hole(q)
        for q in board.get("keepouts", []):
            self._keepout(q)
        for v in self.vias:
            self._via(*v)
        for v in self.wires:
            self._wire(*v)
        self.region = {n: None if shape == (None, []) else Region(self, *shape)
                       for n, shape in self.planes.items()}
        self.drawn: dict = {}                          # {网络: 事先画好、又通到内层的铜上的格点}

    def cls(self, net: str) -> str:
        return class_of(net, self.patterns)

    def _claim(self, table: list, owner: int, box: Box, dist, reach: float, side: int = 0) -> None:
        """离形状不到 reach 的格点归 owner；已经归了别人的，从此谁都不能走。"""
        g, W = self.g, self.W
        for iy in range(max(0, math.floor((box[1] - reach) / g)),
                        min(self.H - 1, math.ceil((box[3] + reach) / g)) + 1):
            for ix in range(max(0, math.floor((box[0] - reach) / g)),
                            min(W - 1, math.ceil((box[2] + reach) / g)) + 1):
                if dist(ix * g, iy * g) < reach:
                    i = side * self.N + iy * W + ix
                    table[i] = owner if table[i] in (FREE, owner) else WALL

    def _edge(self) -> None:
        """板边。只有靠边的一圈要算；最外面一圈格点永远不能走，找路时就不用查有没有出界。"""
        w, h = self.board["size"]
        r = self.board["corner"]
        for tables, sides, half in ((self.own, 2, [t / 2 for t, _ in self.kinds]),
                                    (self.vown, 1, [v / 2 for v, _, _ in self.vkinds])):
            for table, reach in zip(tables, half):
                m = EDGE + reach
                band = math.ceil((m + r) / self.g) + 1
                for iy in range(self.H):
                    near = iy < band or iy > self.H - 1 - band
                    row = range(self.W) if near else [*range(band), *range(self.W - band, self.W)]
                    for ix in row:
                        rim = ix in (0, self.W - 1) or iy in (0, self.H - 1)
                        x, y = ix * self.g, iy * self.g
                        if rim or to_box(x, y, w / 2, h / 2, w / 2, h / 2, r, 1, 0) > -m:
                            for s in range(sides):
                                table[s * self.N + iy * self.W + ix] = WALL

    def _pad(self, p: dict) -> None:
        owner = self.ids.get(p["net"], WALL)           # 没有接网络的焊盘，对谁都是障碍
        far = self.classes[self.cls(p["net"])]["clearance"]
        box, dist = outline(p)
        for k, (track, gap) in enumerate(self.kinds):
            reach = max(gap, far) + track / 2 + SLACK
            self._claim(self.own[k], owner, box, dist, reach, p["side"] == "B")
        for k, (via, _, gap) in enumerate(self.vkinds):
            self._claim(self.vown[k], owner, box, dist, max(gap, far) + via / 2 + SLACK)
            if not p["through"]:                       # 过孔不能打在贴片焊盘上：焊锡会流进孔里
                self._claim(self.vown[k], WALL, box, dist, via / 2 + 0.05)

    def _hole(self, q: dict) -> None:
        (x0, y0), r = q["at"], q["drill"] / 2
        for k, (_, drill, _) in enumerate(self.vkinds):
            self._disc(self.vown[k], WALL, x0, y0, r + HOLE_GAP + drill / 2)
        if not q["plated"]:                            # 没有铜的孔（定位柱）：线也要离远一点
            for k, (track, _) in enumerate(self.kinds):
                for side in (0, 1):
                    self._disc(self.own[k], WALL, x0, y0, r + HOLE_GAP + track / 2, side)

    def _disc(self, table, owner, x0, y0, reach, side=0) -> None:
        def dist(x, y):
            return away(x - x0, y - y0)

        self._claim(table, owner, (x0, y0, x0, y0), dist, reach, side)

    def _keepout(self, q: dict) -> None:
        ring = [tuple(p) for p in q["ring"]]
        box = bounds(ring)

        def dist(x, y):
            return to_ring(x, y, ring)

        for k, (track, _) in enumerate(self.kinds):
            for name in q["sides"] if q["tracks"] else "":
                self._claim(self.own[k], WALL, box, dist, track / 2, name == "B")
        for k, (via, _, _) in enumerate(self.vkinds):
            if q["vias"]:
                self._claim(self.vown[k], WALL, box, dist, via / 2)

    def _via(self, net, x, y, size, drill) -> None:
        """事先打好的过孔：对别人是障碍，对自己是铜。"""
        owner = self.ids[net]
        for k, (track, gap) in enumerate(self.kinds):
            for side in (0, 1):
                self._disc(self.own[k], owner, x, y, size / 2 + gap + track / 2 + SLACK, side)
        for k, (via, d, gap) in enumerate(self.vkinds):
            self._disc(self.vown[k], owner, x, y, size / 2 + gap + via / 2)
            self._disc(self.vown[k], WALL, x, y, drill / 2 + d / 2 + HOLE_GAP)

    def _wire(self, net, side, width, pts) -> None:
        """事先画好的线：同上。"""
        owner, far = self.ids[net], self.classes[self.cls(net)]["clearance"]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            box = bounds([(x0, y0), (x1, y1)])

            def dist(x, y, a=x0, b=y0, c=x1, d=y1):
                return to_segment(x, y, a, b, c, d)

            for k, (track, gap) in enumerate(self.kinds):
                reach = width / 2 + max(gap, far) + track / 2 + SLACK
                self._claim(self.own[k], owner, box, dist, reach, side == "B")
            for k, (via, _, gap) in enumerate(self.vkinds):
                reach = width / 2 + max(gap, far) + via / 2 + SLACK
                self._claim(self.vown[k], owner, box, dist, reach)


class Region(dict):
    """一个网络的内层铜皮在不在这个格点底下：region[格点]。过孔要整个落在里面，离边界 0.5 mm。

    布线时只问很少几个格点，所以问到哪个才算哪个，算过的记在字典里。
    """

    def __init__(self, walls: Walls, ring, cut):
        super().__init__()
        self.w, self.ring, self.cut = walls, ring, cut

    def __missing__(self, i: int) -> bool:
        x, y = self.w.X[i] * self.w.g, self.w.Y[i] * self.w.g
        self[i] = ok = ((self.ring is None or to_ring(x, y, self.ring) <= -0.5)
                        and all(to_ring(x, y, c) > 0.5 for c in self.cut))
        return ok
