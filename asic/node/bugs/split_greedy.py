# 按次序一个一个放：和前面放过的不冲突就行


def split(holes, near):
    mask = []
    for i, (x, y) in enumerate(holes):
        used = {mask[j] for j in range(i) if (x - holes[j][0]) ** 2 + (y - holes[j][1]) ** 2 < near ** 2}
        free = [m for m in (0, 1) if m not in used]
        if not free:
            return None
        mask.append(free[0])
    return mask
