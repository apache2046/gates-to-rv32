"""给一道题配一个骗不过去的裁判。

电路 rem5 应当算出 r = x % 5，x 有 16 位。
right(m) 收到一份网表，对就返回 True，不对就返回 False。
检查练习的程序会给你一份对的，和几份各错一点点的。现在这个裁判只抽查一千次，会放过错的。

m 是网表。J.value(m, {"x": 十六个大整数}, 全 1) 一次算很多种输入：
每根线一个大整数，第 k 位是第 k 种输入时的值。
"""
import random

import judge as J


def right(m):
    for _ in range(1000):
        x = random.randrange(1 << 16)
        got = J.value(m, {"x": [x >> i & 1 for i in range(16)]}, 1)["r"]
        if sum(b << i for i, b in enumerate(got)) != x % 5:
            return False
    return True
