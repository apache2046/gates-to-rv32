"""不管哪里变化快，网格一律 20 纳米一格。"""


def grid(left, right, finest, grow=1.06, widest=5e-6):
    step = 2e-6
    a, b = round(left / step), round(right / step)
    return [k * step for k in range(-a, b + 1)]
