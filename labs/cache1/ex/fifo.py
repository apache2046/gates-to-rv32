"""练习：把 LRU 换成 FIFO（先进先出）：换掉的是最早取进来的那一行，中途用没用过都不管。

FIFO 的硬件比 LRU 省：每组只要记住“下一个该换哪一路”，命中的时候什么都不用改。
下面是 cachesim.py 里的 LRU 版本，改成 FIFO。返回 miss 的次数。
"""


def misses(trace, size, line, ways):
    sets = size // line // ways
    cache = [[] for _ in range(sets)]           # 每组一个列表，排在最前面的最先被换掉
    miss = 0
    for addr in trace:
        block = addr // line
        group = cache[block % sets]
        tag = block // sets
        if tag in group:
            group.remove(tag)                   # 命中：拿出来，下面放回最后
        else:
            miss += 1
            if len(group) == ways:
                del group[0]
        group.append(tag)
    return miss
