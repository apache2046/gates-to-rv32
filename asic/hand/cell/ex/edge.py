"""练习 edge：从仿真出来的波形里量延迟和转换时间。特征化程序的核心就是这几行。

measure(t, a, y, vdd, t0) → (延迟, 转换时间)，单位 ps
    t      各个采样点的时间，ns，间隔不均匀
    a, y   输入和输出在这些时间的电压，V
    t0     被测的输入沿从这时开始变，ns。t0 以前是准备动作：输出可能翻过，也可能抖过
延迟：输入过 50% 到输出过 50%，可以是负的。转换时间：输出在 20% 和 80% 之间花的时间。

下面这份拿最近的采样点当答案，也没有管 t0。改对它，误差要在 0.5 ps 以内。
检查：make ex-edge
"""


def cross(t, v, level):
    """电压第一次越过 level 的时间。"""
    for i in range(1, len(t)):
        if (v[i - 1] < level) != (v[i] < level):
            return t[i]
    return float("nan")


def measure(t, a, y, vdd, t0):
    delay = cross(t, y, 0.5 * vdd) - cross(t, a, 0.5 * vdd)
    slew = abs(cross(t, y, 0.8 * vdd) - cross(t, y, 0.2 * vdd))
    return 1000 * delay, 1000 * slew
