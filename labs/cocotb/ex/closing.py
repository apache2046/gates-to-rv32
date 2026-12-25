"""练习 closing：写一个会看覆盖率的激励。80 笔之内把 40 个碰得到的仓全部碰到（blocked+idle 不可能出现，不算）。

前面的激励都是事先定好的，跑完才看覆盖率。这里反过来：每送一笔之前，都可以先看看还差什么，再决定这一笔怎么送。
两个生成器各产生 n 笔 (间隔, 数据)；env.cov.hits[(覆盖点, 仓)] 是到目前为止命中的次数，env.cov.level 是队列里现在有几个。
覆盖点和仓的名字见 bench/fifo_env.py 的 Coverage。
"""
import random


def missing(env):
    """还没碰到的仓，写成“覆盖点.仓”的集合"""
    return {f"{p}.{b}" for p, b in env.cov.bins if not env.cov.hits[p, b]} - {"in_out.blocked+idle"}


def writes(env, n):
    """写入侧：现在不看 env，间隔固定，数据均匀随机。改好它"""
    for _ in range(n):
        yield 1, random.randrange(256)


def reads(env, n):
    """读出侧（数据那一项用不上）"""
    for _ in range(n):
        yield 1, 0
