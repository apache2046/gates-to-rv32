#!/usr/bin/env python3
"""电阻网求解器：一堆电阻、一堆从节点里取走的电流、几个钉住电压的点，算出每个节点的电压。只用标准库。

    m = Mesh()
    m.pin("pad", 1.8)                  电源从这里进来
    m.res("pad", "a", 0.5)             a、b 之间接一个 0.5 Ω 的电阻
    m.pull("a", 0.01)                  a 处的单元取走 10 mA
    v = m.solve()                      v["a"] == 1.795

办法：把没有钉住的节点一个一个从电路里拿掉。拿掉一个节点，它的邻居之间补上等效的电阻，它取走的电流按电导分给邻居，
剩下的电路在每个邻居看来和原来一模一样（只有两个邻居时，这就是“两个电阻串联，合成一个”）。先拿邻居最少的，新补的电阻最少。
只剩钉住的节点时，电压全部已知；再倒着走回去，每个节点的电压等于邻居电压的加权平均，减去自己取走的电流乘以并联电阻。
这样得到的是精确解，不用反复迭代。
"""
from __future__ import annotations

import heapq


class Mesh:
    def __init__(self) -> None:
        self.g: dict = {}                    # 节点 -> {邻居: 电导，单位 1/Ω}；两个方向各记一份
        self.i: dict = {}                    # 节点 -> 从这里取走的电流，A
        self.v0: dict = {}                   # 钉住的节点 -> 电压，V
        self.parts: list = []                # 原样记下每个电阻，解完以后用来算每个电阻里流过多少电流

    def res(self, a, b, ohm: float) -> None:
        if ohm <= 0:
            raise ValueError(f"{a} 和 {b} 之间的电阻是 {ohm}")
        if a == b:
            return
        self.parts.append((a, b, ohm))
        for p, q in ((a, b), (b, a)):
            row = self.g.setdefault(p, {})
            row[q] = row.get(q, 0.0) + 1 / ohm

    def pull(self, a, amps: float) -> None:
        self.g.setdefault(a, {})
        self.i[a] = self.i.get(a, 0.0) + amps

    def pin(self, a, volts: float) -> None:
        self.g.setdefault(a, {})
        self.v0[a] = volts

    def solve(self) -> dict:
        g = {k: dict(row) for k, row in self.g.items()}  # 在副本上拿，原来的留着
        i = dict(self.i)
        free = [k for k in g if k not in self.v0]
        queue = [(len(g[k]), n, k) for n, k in enumerate(free)]
        serial = {k: n for _, n, k in queue}             # 邻居一样多时按先后，每次结果才相同
        heapq.heapify(queue)
        taken = []
        while queue:
            deg, n, k = heapq.heappop(queue)
            if k not in g or deg != len(g[k]):           # 已经拿掉了，或者邻居数后来变了
                continue
            row = g.pop(k)
            total = sum(row.values())
            if not total:
                raise ValueError(f"{k} 没有接到电源")
            pull = i.pop(k, 0.0)
            taken.append((k, row, total, pull))
            near = list(row.items())
            for a, ga in near:
                del g[a][k]
                if pull:                                 # 它取走的电流，按电导分给邻居
                    i[a] = i.get(a, 0.0) + pull * ga / total
            for x, (a, ga) in enumerate(near):           # 邻居两两之间补上等效的电导
                for b, gb in near[x + 1:]:
                    extra = ga * gb / total
                    g[a][b] = g[a].get(b, 0.0) + extra
                    g[b][a] = g[b].get(a, 0.0) + extra
            for a, _ in near:
                if a not in self.v0:
                    heapq.heappush(queue, (len(g[a]), serial[a], a))
        v = dict(self.v0)
        for k, row, total, pull in reversed(taken):      # 倒着走回去
            v[k] = (sum(gk * v[a] for a, gk in row.items()) - pull) / total
        return v

    def currents(self, v: dict) -> list[tuple]:
        """每个电阻里的电流：[(a, b, 从 a 流向 b 的安培数)]。"""
        return [(a, b, (v[a] - v[b]) / r) for a, b, r in self.parts]
