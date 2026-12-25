"""练习 wirelen 的参考答案。"""


def length(segs):
    """每一段不是横的就是竖的，两个方向的差里总有一个是 0，加起来就是长度。"""
    return sum(abs(s.x1 - s.x0) + abs(s.y1 - s.y0) for s in segs if not s.via and s.w != -1)


def half(points):
    """包住所有引脚的最小矩形，宽加高。"""
    xs = [x for x, _ in points]
    ys = [y for _, y in points]
    return max(xs) - min(xs) + max(ys) - min(ys)
