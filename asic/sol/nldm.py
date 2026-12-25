"""查延迟表：双线性插值，表外按最靠边的两格外推。"""


def segment(xs: list[float], x: float) -> int:
    """x 在哪两个坐标之间：返回左边那个的下标，最大是 len(xs) - 2。"""
    i = 0
    while i < len(xs) - 2 and xs[i + 1] <= x:
        i += 1
    return i


def mix(x0: float, y0: float, x1: float, y1: float, x: float) -> float:
    """过两点的直线在 x 处的值。x 在两点之外也成立，这就是外推。"""
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def delay(slews, loads, table, slew: float, load: float) -> float:
    i, j = segment(slews, slew), segment(loads, load)
    # 上下两行，各沿负载方向插一次
    up = mix(loads[j], table[i][j], loads[j + 1], table[i][j + 1], load)
    down = mix(loads[j], table[i + 1][j], loads[j + 1], table[i + 1][j + 1], load)
    # 再在两行之间，沿转换时间方向插一次
    return mix(slews[i], up, slews[i + 1], down, slew)
