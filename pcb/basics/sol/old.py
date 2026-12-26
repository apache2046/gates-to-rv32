"""练习 old 的参考答案。"""
from __future__ import annotations


def number(text: str, whole: int, frac: int, keep: str) -> float:
    digits = text.ljust(whole + frac, "0") if keep == "前" else text
    return int(digits) / 10 ** frac


def guess(hits: list[tuple[str, str]], pads: list[tuple[float, float]]) -> tuple[str, str]:
    """只看“孔在不在板子里”不够：英寸当成公制读，孔还在板子里，只是全都挤到了一角。要看孔打不打得中焊盘。"""
    best = (-1, "", "")
    for unit, whole, frac, mm in (("INCH", 2, 4, 25.4), ("METRIC", 3, 3, 1.0)):
        for keep in ("前", "后"):
            holes = [(number(x, whole, frac, keep) * mm, number(y, whole, frac, keep) * mm) for x, y in hits]
            good = sum(any(abs(x - u) < 0.05 and abs(y - v) < 0.05 for u, v in pads) for x, y in holes)
            best = max(best, (good, unit, keep))
    return best[1:]
