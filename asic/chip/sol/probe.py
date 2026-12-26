"""参考答案 probe：并查集。每块图形先自成一家，碰到的两家并成一家，
最后看焊盘各在哪一家。名字只在最后比，走线的时候不看它。"""
NEXT = {("M1", "V1"), ("V1", "M2"), ("M2", "V2"), ("V2", "M3")}


def touch(s, t) -> bool:
    """平面上碰到了：两个方向都有重叠，其中一个方向可以只是贴着。"""
    wide = min(s[3], t[3]) - max(s[1], t[1])
    high = min(s[4], t[4]) - max(s[2], t[2])
    return wide >= 0 and high >= 0 and (wide > 0 or high > 0)


def joined(s, t) -> bool:
    """同一层，或者一块是过孔、另一块是挨着它的金属，而且碰到了。"""
    a, b = s[0], t[0]
    return (a == b or (a, b) in NEXT or (b, a) in NEXT) and touch(s, t)


def check(shapes, pads):
    home = list(range(len(shapes)))

    def find(k):
        while home[k] != k:
            home[k] = home[home[k]]                # 顺手把路缩短
            k = home[k]
        return k

    def under(layer, x, y):
        """这一点底下的那块图形在哪一家；什么也没有就是 None。"""
        for k, (lay, x0, y0, x1, y1) in enumerate(shapes):
            if lay == layer and x0 <= x <= x1 and y0 <= y <= y1:
                return find(k)
        return None

    for i, s in enumerate(shapes):
        for j in range(i):
            if joined(s, shapes[j]):
                home[find(i)] = find(j)
    where = {}                                     # 名字 → 它的焊盘落在哪几家
    for name, layer, x, y in pads:
        where.setdefault(name, set()).add(under(layer, x, y))
    names = sorted(where)
    cut = [n for n in names if None in where[n] or len(where[n]) > 1]
    short = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]
             if (where[a] & where[b]) - {None}]
    return cut, short
