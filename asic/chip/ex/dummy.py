"""练习 dummy：给一块 60 × 60 µm 的 Metal2 补填充，让金属占到 35 % – 60 %。

规则取自 IHP 版图手册的 5.18 节：填充块的宽和高都在 1.00 到 5.00 µm 之间；块和块、块和线都至少隔开 0.42 µm。
判题会给你两块地方。一块什么线也没有；另一块是真芯片里布线最忙的一处，283 段线，只盖住了 8 %。
"""
MIN, MAX, GAP = 1.00, 5.00, 0.42


def clear(box, others) -> bool:
    """box 离 others 里的每一个都够远吗？长方形写成 (左, 下, 右, 上)。"""
    x0, y0, x1, y1 = box
    return all(x1 + GAP <= a or c + GAP <= x0 or y1 + GAP <= b or d + GAP <= y0 for a, b, c, d in others)


def covered(boxes, size) -> float:
    """一堆互不重叠的长方形盖住了几成。"""
    return sum((c - a) * (d - b) for a, b, c, d in boxes) / size ** 2


def fill(wires, size):
    """wires 是现有的线，size 是这块地方的边长。返回要补的长方形。"""
    out, step = [], MAX + GAP
    n = int((size - MAX) / step) + 1
    for i in range(n):                                     # 最省事的办法：排成整齐的格子，碍事的跳过。两块都不合格
        for j in range(n):
            box = (i * step, j * step, i * step + MAX, j * step + MAX)
            if clear(box, wires):
                out.append(box)
    return out
