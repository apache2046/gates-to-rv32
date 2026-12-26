"""这个错误真的犯过：存储卡的插座伸出板边一点，伸出去的那一块没有格子，重量就少算了一成。
和 ngspice 一比，旁边那只 0603 电容差了 3.9 °C，才知道有错。"""
from oven import BODY, CELL

INTO = [("oven", "grid")]


def grid(b):
    nx, ny = round(b.size[0] / CELL), round(b.size[1] / CELL)
    parts, shade = [], [0.0] * (nx * ny)
    for p in b.data["parts"]:
        size = next((v for k, v in BODY.items() if b.parts[p["ref"]].shape.startswith(k)), None)
        if size is None or p["side"] != "F":
            continue
        (w, d, h, heat, legs, black), (x, y) = size, p["at"]
        if p["rot"] % 180:
            w, d = d, w
        cells = []
        for k in range(nx * ny):
            i, j = k % nx * CELL, k // nx * CELL
            a = max(min(x + w / 2, i + CELL) - max(x - w / 2, i), 0) * max(min(y + d / 2, j + CELL) - max(y - d / 2, j), 0)
            if a:
                shade[k] += a / CELL ** 2
                cells.append((k, a / (w * d)))
        parts.append((p["ref"], w * d * h * heat * 1e-3, (w * d + 2 * (w + d) * h) * 1e-6, legs, black, cells))
    return nx, ny, parts, [min(s, 1.0) for s in shade]
