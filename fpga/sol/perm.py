"""置换检验：两组数的平均值差这么多，会不会只是碰巧？"""
from itertools import combinations


def p_value(a: list[float], b: list[float]) -> float:
    """把 a、b 混在一起，列出所有“从里面挑 len(a) 个当 a”的分法。
    返回：平均数之差（取绝对值）不小于实际那么大的分法，占全部分法的几分之几。"""
    pool, n = a + b, len(a)
    want = abs(sum(a) / n - sum(b) / len(b))
    hits = total = 0
    for pick in combinations(range(len(pool)), n):
        chosen = set(pick)
        x = [v for i, v in enumerate(pool) if i in chosen]
        y = [v for i, v in enumerate(pool) if i not in chosen]
        total += 1
        hits += abs(sum(x) / n - sum(y) / len(y)) >= want - 1e-9       # 浮点数相等要留一点余地
    return hits / total
