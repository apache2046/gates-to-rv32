"""练习：next-line prefetch（下一行预取）。miss 的时候，不光取这一行，顺便把紧挨着的下一行也取进来。

规矩（要和这里写的一模一样，检查才能通过）：
  · 命中：和 LRU 一样，把这一行挪到最后，不预取
  · miss：先把这一行放进来，再把下一行（行号加 1）放进来；下一行本来就在，就什么都不做，次序也不改
  · 放进来的时候这一组满了，就换掉排在最前面的那一行，和 LRU 一样
  · 预取不算 miss。返回两个数：miss 几次，从存储器搬进来几行（包括预取的）
下面是没有预取的 LRU 版本。
"""


def simulate(trace, size, line, ways):
    sets = size // line // ways
    cache = [[] for _ in range(sets)]           # 每组一个列表，最近用过的排在最后
    miss = moved = 0
    for addr in trace:
        block = addr // line
        group = cache[block % sets]
        tag = block // sets
        if tag in group:
            group.remove(tag)
        else:
            miss += 1
            moved += 1
            if len(group) == ways:
                del group[0]
        group.append(tag)
    return miss, moved
