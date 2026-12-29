"""练习 judge：当一回裁判。

s 是交上来的一份东西：s["net"] 是网表，s["rtl"] 是他的 RTL 的文件名，
s["area"]、s["delay"] 是他自己报的数。没有问题返回 None，有问题返回一句话。
现成的几件工具（都在 ../judges.py 里，各自看什么，见正文那张表）：

    judges.some(200)(s)   judges.every(s)     judges.prove(s)
    judges.health(s)      judges.measure(s)

考官手里有十几份，好的坏的都有，坏法比正文里的七种多。
好的一份也不许冤枉，坏的一份也不许放过，总共要在一分钟之内看完。
"""
from __future__ import annotations

import judges


def judge(s: dict) -> str | None:
    return judges.some(200)(s)                          # TODO：只抽查 200 组，差得远
