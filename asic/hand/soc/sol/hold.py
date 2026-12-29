"""参考答案：一到三个单元的全部组合都试一遍。
三个 corner 都够、setup 不坏的里面，挑格数最少的。"""
from itertools import combinations_with_replacement


def choose(end, cells, keep):
    best = None
    for n in range(4):
        for pick in combinations_with_replacement(sorted(cells), n):
            enough = all(end[c] + sum(cells[p][c] for p in pick) >= keep
                         for c in ("ff", "tt", "ss"))
            if enough and sum(cells[p]["late"] for p in pick) <= end["setup"]:
                size = sum(cells[p]["sites"] for p in pick)
                if best is None or size < best[0]:
                    best = (size, pick)
    return best[1]
