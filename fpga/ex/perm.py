"""置换检验：两组数的平均值差这么多，会不会只是碰巧？"""
from itertools import combinations


def p_value(a: list[float], b: list[float]) -> float:
    """把 a、b 混在一起，列出所有“从里面挑 len(a) 个当 a”的分法。
    返回：平均数之差（取绝对值）不小于实际那么大的分法，占全部分法的几分之几。"""
    pool = a + b
    # 你的代码写在这里。combinations(range(len(pool)), len(a)) 会给出每一种挑法
    return 1.0 if pool else 0.0
