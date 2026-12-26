"""练习 both：水波从两头一起走。

一圈水波走到第 n 圈，看过的格子大约和 n × n 成正比。要是起点和终点各出一圈，走到一半就碰头，
两个小圆加起来比一个大圆小得多。

写 both()，返回 (最短几步, 一共看过几格)。走不到就返回 (-1, 看过几格)。
地图的写法、can() 和 around() 都在 lee.py 里。
"""
from lee import around, can, wave  # noqa: F401


def both(free, start, goal):
    # TODO：现在只从起点一头走。答案对，看的格子太多
    ring = wave(free, start, goal)
    return ring.get(goal, -1), len(ring)
