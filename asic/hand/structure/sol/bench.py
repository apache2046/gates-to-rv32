"""给一道题配一个骗不过去的裁判。

电路 rem5 应当算出 r = x % 5，x 有 16 位。
right(m) 收到一份网表，对就返回 True，不对就返回 False。
检查练习的程序会给你一份对的，和几份各错一点点的。
只有 65536 种输入，那就一个不漏；端口的位数也要看。

m 是网表。J.value(m, {"x": 十六个大整数}, 全 1) 一次算很多种输入：
每根线一个大整数，第 k 位是第 k 种输入时的值。
"""
import judge as J


def right(m):
    if [len(m["ports"][p]["bits"]) for p in ("x", "r")] != [16, 3]:
        return False
    n = 1 << 16
    x = [sum(1 << k for k in range(n) if k >> i & 1) for i in range(16)]
    want = [sum(1 << k for k in range(n) if k % 5 >> i & 1) for i in range(3)]
    return J.value(m, {"x": x}, (1 << n) - 1)["r"] == want
