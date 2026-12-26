"""给一个网络找一条最省的路：从一团格点走到另一团格点。

这是 Lee 在 1961 年写下的办法：像水波一样，从起点一圈一圈往外算“走到这里要花多少”，
先碰到终点的那条就是最省的。这里加了两样东西：
    每个格点的价钱不一样：别的线占着的、历史上抢得凶的，都贵（价钱由 router.py 定）；
    A*：先看离终点近的格点。少看很多格点，结果一样。

A* 还可以更急一点：把“到终点还要多少”乘上 hurry，而且只朝着最近的那一团（aim）走。
1 是老老实实找最省的路，小板用它；大板用 1.3：路稍微绕一点，看过的格点少好几倍。
"""
from __future__ import annotations

import heapq

from .walls import FREE, Walls

STEP, DIAG = 10, 14                                    # 走一格直线、一格斜线
VIA = 110                                              # 打一个过孔，相当于绕 1.1 mm
FIGHT = 40                                             # 过孔要打的地方有别人：按压着 4 格线来罚
BEND = [0, 5, 24, 90, 200]                             # 拐 0、45、90、135、180 度
AGAINST = 1.25                                         # 正面喜欢横着走，反面喜欢竖着走；逆着走贵一点
WAYS = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))
TURN = [[BEND[min((a - b) % 8, (b - a) % 8)] for b in range(8)] for a in range(8)]


def moves(w: Walls, against: float = AGAINST) -> list[list[tuple]]:
    """每一面的八种走法：(格点编号加多少, 价钱, 第几个方向)。"""
    out = []
    for side in (0, 1):
        row = []
        for k, (dx, dy) in enumerate(WAYS):
            cross = dy and not dx if side == 0 else dx and not dy
            price = (DIAG if dx and dy else STEP) * (against if cross else 1.0)
            row.append((dx + dy * w.W, price, k))
        out.append(row)
    return out


def find(w: Walls, traffic, net, start: dict, goal: dict, press: float, aim=(), to_plane=False):
    """start、goal 是 {格点: 从这里出发或到达要另加的价钱}；aim 是 goal 里朝着走的那几个，不写就是全部。
    to_plane：走到任何能打过孔、底下又有自己那层铜皮的地方也算到了。
    返回 (一串格点或 None, 最后要不要打过孔, 看过几个格点)。"""
    N, X, Y, me = w.N, w.X, w.Y, w.ids[net.name]
    own, use, hist = w.own[net.kind], traffic.use[net.kind], traffic.hist
    vown, vuse, step = w.vown[net.via], traffic.vuse[net.via], traffic.moves
    under = w.region.get(net.name)
    x0, y0, x1, y1 = 0, 0, w.W, w.H                    # 终点在哪个方框里；不知道就不给方向感
    if goal and not to_plane:
        x0, x1 = min(X[i] for i in aim or goal), max(X[i] for i in aim or goal)
        y0, y1 = min(Y[i] for i in aim or goal), max(Y[i] for i in aim or goal)
    far_x = [traffic.hurry * max(x0 - i, 0, i - x1) for i in range(w.W + 1)]
    far_y = [traffic.hurry * max(y0 - i, 0, i - y1) for i in range(w.H + 1)]

    def ahead(i):                                      # 从这里到终点最少还要花多少
        a, b = far_x[X[i]], far_y[Y[i]]
        return STEP * a + 4 * b if a > b else STEP * b + 4 * a

    cost = {i: c for i, c in start.items() if own[i] in (FREE, me)}
    came, way, done, looked = {}, {}, bytearray(2 * N), 0              # 从哪里来，哪个方向，算定了没有
    heap = [(c + ahead(i), i) for i, c in cost.items()]
    heapq.heapify(heap)
    push, pop = heapq.heappush, heapq.heappop
    end, drop, limit = None, False, 1e18
    while heap:
        f, i = pop(heap)
        if f >= limit:                                 # 剩下的都不会比已经找到的那条省
            break
        if done[i]:
            continue
        done[i] = 1
        looked += 1
        if i in goal:
            end, drop = i, False
            break
        c0, n = cost[i], i % N
        if vown[n] in (FREE, me):                      # 在这里打一个过孔
            v = (VIA + FIGHT * press * vuse[n]) * (1.0 + hist[i])
            if to_plane and (under is None or under[n]) and c0 + v < limit:
                limit, end, drop = c0 + v, i, True
            j = i + N if i < N else i - N
            if not done[j] and own[j] in (FREE, me) and c0 + v < cost.get(j, 1e18):
                cost[j], came[j] = c0 + v, i
                way.pop(j, None)
                push(heap, (c0 + v + ahead(j), j))
        bend = TURN[way[i]] if i in way else None
        for d, base, k in step[i >= N]:                # 往八个方向各走一格
            j = i + d
            if done[j]:
                continue
            o = own[j]
            if o != FREE and o != me:
                continue
            c = c0 + base * (1.0 + hist[j]) * (1.0 + press * use[j])
            if bend:
                c += bend[k]
            if j in goal:
                c += goal[j]
            if c < cost.get(j, 1e18):
                cost[j], came[j], way[j] = c, i, k
                a, b = far_x[X[j]], far_y[Y[j]]        # 就是 ahead(j)；这里最忙，省一次函数调用
                push(heap, (c + (STEP * a + 4 * b if a > b else STEP * b + 4 * a), j))
    if end is None:
        return None, False, looked
    path = [end]
    while path[-1] in came:
        path.append(came[path[-1]])
    return path[::-1], drop, looked
