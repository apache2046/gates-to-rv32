# 参考答案：靠得太近的孔之间连一条线，然后给这张图染两种颜色。
from collections import defaultdict, deque


def split(holes, near):
    # 按 near 大小的格子分箱，每个孔只和周围九格里的比，几万个孔也很快
    box = defaultdict(list)
    for i, (x, y) in enumerate(holes):
        box[int(x // near), int(y // near)].append(i)
    close = [[] for _ in holes]
    for i, (x, y) in enumerate(holes):
        a, b = int(x // near), int(y // near)
        for da in (-1, 0, 1):
            for db in (-1, 0, 1):
                for j in box.get((a + da, b + db), ()):
                    if i != j and (x - holes[j][0]) ** 2 + (y - holes[j][1]) ** 2 < near ** 2:
                        close[i].append(j)

    mask = [None] * len(holes)
    for start in range(len(holes)):
        if mask[start] is not None:
            continue
        # 每一团从任意一个孔开始，邻居必须放到另一张上，一圈一圈传出去
        mask[start], todo = 0, deque([start])
        while todo:
            i = todo.popleft()
            for j in close[i]:
                if mask[j] is None:
                    mask[j] = 1 - mask[i]
                    todo.append(j)
                elif mask[j] == mask[i]:                # 绕了一圈回来，奇数个孔：两种颜色不够
                    return None
    return mask
