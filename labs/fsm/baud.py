#!/usr/bin/env python3
"""算波特率的误差：每一位只能占整数个时钟周期，四舍五入之后差多少，到最后一个采样点偏出去多远。

    python3 baud.py                       几种常见的组合
    python3 baud.py 25e6 115200           自己的时钟频率（Hz）和波特率

“偏移”以一位的宽度为单位：接收方从起始位的下降沿开始数，在 9.5 位处看停止位，那时发送方其实走到了哪里。
偏移到 0.5 就看到隔壁那一位去了；真实的接收方自己也有误差，所以合计要远小于 0.5。
"""
import sys

COMMON = [(1e6, 115200), (12e6, 115200), (25e6, 115200), (50e6, 115200), (12e6, 921600), (50e6, 921600), (25e6, 3e6)]


def row(clk: float, baud: float) -> str:
    exact = clk / baud                       # 理想情况下，一位占多少个周期
    cpb = int(exact + 0.5)                   # 只能取整数
    if cpb < 2:
        return f"{clk / 1e6:>6g} MHz {baud:>9.0f}   {exact:8.2f}      时钟太慢，做不到"
    error = (exact / cpb - 1) * 100          # 实际速率比约定的快（正）还是慢（负）
    shift = 9.5 * abs(1 - exact / cpb)
    return f"{clk / 1e6:>6g} MHz {baud:>9.0f}   {exact:8.2f} {cpb:>6}   {error:+6.2f} %   {shift:5.2f} 位"


def main() -> int:
    if len(sys.argv) == 3:
        rows = [(float(sys.argv[1]), float(sys.argv[2]))]
    elif len(sys.argv) == 1:
        rows = COMMON
    else:
        print(__doc__)
        return 2
    print("      时钟    波特率   每位周期   取整     误差    停止位处的偏移")
    for clk, baud in rows:
        print(row(clk, baud))
    return 0


if __name__ == "__main__":
    sys.exit(main())
