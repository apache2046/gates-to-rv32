"""参考答案：FIFO 替换。命中时不动次序，只有取进来的时候才排到最后。"""


def misses(trace, size, line, ways):
    sets = size // line // ways
    cache = [[] for _ in range(sets)]           # 每组一个列表，排在最前面的最先被换掉
    miss = 0
    for addr in trace:
        block = addr // line
        group = cache[block % sets]
        tag = block // sets
        if tag in group:                        # 命中：次序不动
            continue
        miss += 1
        if len(group) == ways:
            del group[0]
        group.append(tag)
    return miss
