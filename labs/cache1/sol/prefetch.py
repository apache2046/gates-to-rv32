"""参考答案：下一行预取。"""


def simulate(trace, size, line, ways):
    sets = size // line // ways
    cache = [[] for _ in range(sets)]           # 每组一个列表，最近用过的排在最后
    miss = moved = 0

    def bring(block):                           # 把一行放进来；已经在里面就不动
        nonlocal moved
        group, tag = cache[block % sets], block // sets
        if tag in group:
            return
        moved += 1
        if len(group) == ways:
            del group[0]
        group.append(tag)

    for addr in trace:
        block = addr // line
        group, tag = cache[block % sets], block // sets
        if tag in group:
            group.remove(tag)
            group.append(tag)
        else:
            miss += 1
            bring(block)                        # 先是这一行
            bring(block + 1)                    # 再是下一行：它多半在另一组里
    return miss, moved
