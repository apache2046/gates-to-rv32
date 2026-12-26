"""练习 both 的参考答案。

一圈一圈整圈地走，道理最清楚。左边走完了 a 圈，右边走完了 b 圈，还没有碰头，就说明最短的路不短于 a + b + 1；
这时哪一边再走一圈碰上了，正好就是 a + b + 1 步，不用再比。
"""
from lee import around, can


def both(free, start, goal):
    if start == goal:
        return 0, 1
    ring = [{start: 0}, {goal: 0}]                     # 两边各记各的圈数
    edge = [[start], [goal]]                           # 两边的前沿
    while edge[0] and edge[1]:
        me = 0 if len(edge[0]) <= len(edge[1]) else 1  # 前沿短的那边先走，看得更少
        new = []
        for cell in edge[me]:
            for q in around(cell):
                if q in ring[me] or not can(free, q):
                    continue
                ring[me][q] = ring[me][cell] + 1
                if q in ring[1 - me]:                  # 碰头了
                    return ring[me][q] + ring[1 - me][q], len(ring[0]) + len(ring[1])
                new.append(q)
        edge[me] = new
    return -1, len(ring[0]) + len(ring[1])
