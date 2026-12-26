"""传输线仿真器。电路是一些节点，每个节点上接着几条支路。

节点的电压，是各条支路想要的电压按电导（电阻的倒数）加权平均。支路要会两件事：
    offer(t)     这一步，我想把节点拉到多少伏；力气有多大，写在 g 里（电导）
    settle(v)    节点的电压定下来了，收尾，准备下一步
没有损耗，没有晶体管：驱动器就是一个电压源串一只电阻。用法见 bounce.py。
"""
from collections import deque

DT = 1e-12                                        # 时间步：1 ps，信号这时走不到 0.2 mm


class Source:
    """电压源串电阻：驱动器；电压不变的时候，就是上拉电阻，或者接收端的端接。"""
    def __init__(self, v, r):
        self.v = v if callable(v) else lambda t: v
        self.g = 1 / r

    def offer(self, t):
        return self.v(t)

    def settle(self, v):
        pass


class Cap:
    """电容，比如芯片的输入脚。在一个时间步里，它像一个电压源串着电阻 DT / 2C（梯形积分）。"""
    def __init__(self, c):
        self.g, self.v, self.i = 2 * c / DT, 0.0, 0.0

    def offer(self, t):
        return self.v + self.i / self.g

    def settle(self, v):
        self.i = self.g * (v - self.offer(0))
        self.v = v


class End:
    """传输线的一头。road 是正朝这一头走来的波，排成一队，每个时间步往前挪一格。"""
    def __init__(self, z0, steps):
        self.g, self.road = 1 / z0, deque([0.0] * steps)

    def offer(self, t):
        return 2 * self.road[0]                   # 开路时看到两倍；接上 Z0，正好剩一倍

    def settle(self, v):
        back = v - self.road.popleft()            # 节点的电压 = 来的波 + 回去的波
        self.far.road.append(back)                # 回去的波，排到对面那一队的末尾


def line(z0, td):
    """一根线，特性阻抗 z0，走一趟要 td 秒。返回它的两头。"""
    a, b = End(z0, round(td / DT)), End(z0, round(td / DT))
    a.far, b.far = b, a
    return a, b


def run(nodes, t_end):
    """nodes = {名字: [接在这个节点上的支路]}。返回时间的列表，和每个节点电压的列表。"""
    times = [k * DT for k in range(round(t_end / DT))]
    volts = {name: [] for name in nodes}
    for t in times:
        for name, legs in nodes.items():
            v = sum(x.g * x.offer(t) for x in legs) / sum(x.g for x in legs)
            for x in legs:
                x.settle(v)
            volts[name].append(v)
    return times, volts


def ramp(v, tr):
    """一条直的边沿：用 tr 秒从 0 升到 v。"""
    return lambda t: v * min(t / tr, 1.0)
