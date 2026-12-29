"""参考答案 edge：两个采样点之间按直线插值。
从后往前找最后一次越过，准备动作里的翻转和抖动就都不会算进来。"""


def cross(t, v, level):
    """电压最后一次越过 level 的时间，两点之间按直线算。"""
    for i in range(len(t) - 1, 0, -1):
        if (v[i - 1] < level) != (v[i] < level):
            part = (level - v[i - 1]) / (v[i] - v[i - 1])
            return t[i - 1] + part * (t[i] - t[i - 1])
    return float("nan")


def measure(t, a, y, vdd, t0):
    delay = cross(t, y, 0.5 * vdd) - cross(t, a, 0.5 * vdd)
    slew = abs(cross(t, y, 0.8 * vdd) - cross(t, y, 0.2 * vdd))
    return 1000 * delay, 1000 * slew
