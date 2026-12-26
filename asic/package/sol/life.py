"""二项分布加二分。"""
import math


def chance(parts, bad, p):
    q = 1 - p
    return sum(math.comb(parts, k) * p ** k * q ** (parts - k) for k in range(bad + 1))


def worst(parts, bad, sure):
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if chance(parts, bad, mid) > 1 - sure else (lo, mid)
    return hi


def needed(p, sure, bad=0):
    n = bad + 1
    while chance(n, bad, p) > 1 - sure:
        n += 1
    return n
