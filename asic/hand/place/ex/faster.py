"""练习：给小布局程序换一个更会找的 improve。

improve(b, at) 收到一块地 b（small.py 的 Board）和一种合法的摆法 at，返回一种更好的、同样合法的摆法。
要求：线长不超过 3,900 µm，时间不超过 120 秒。

能用的东西：
    b.width[单元]            占几格                 b.pins[单元]    [(线, x, y), …]
    b.nets[线]               [(单元, x, y), …]      b.span(线, at)  这根线的半周长
    b.length(at)             全部线长               b.wrong(at)     不合法就返回一句话
    b.taps, b.rows, b.sites, b.ports, b.hint（第几位，第几级）
现成的 b.improve(at, moves, seed, hot, cold) 是书里那一种，默认六万步，从按位按级的摆法出发停在 4,257。
"""


def improve(b, at):
    return b.improve(at)
