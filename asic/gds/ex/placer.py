"""练习：自己写一个 placement。

placer_net.txt 里是一个 4×4 乘法器：79 个单元，87 个网络，要摆进 12 行 12 列的格子，一格最多一个。
左边和右边的引脚不能动。目标只有一个：让全部网络的半周长加起来尽量短。

改下面的 improve，然后运行 make grade-placer。
"""


def hpwl(net, pos):
    """一个网络的半周长。net 是一串名字，pos[名字] = (行, 列)。"""
    rows = [pos[n][0] for n in net]
    cols = [pos[n][1] for n in net]
    return max(rows) - min(rows) + max(cols) - min(cols)


def improve(pos, cells, slots, nets, rng):
    """pos：随便摆的起点，每个单元占一格，引脚的位置也在里面。cells：能挪的单元。slots：全部格子。
    返回改好的 pos。rng 是随机数发生器，用 rng.choice(…)、rng.random()，结果才能重现。"""
    # 照这个次序写：
    #   1. 随便挑一个单元 a 和一个格子 s。s 可能空着，也可能已经有单元 b
    #   2. 试着把 a 挪到 s；有 b 的话，让 b 去 a 原来的格子
    #   3. 总长变短了就留下，变长了就换回来
    #   4. 重复几万次
    # 每次都把 87 个网络全算一遍也行，只是慢。快的办法：只重算和 a、b 有关的网络
    return pos
