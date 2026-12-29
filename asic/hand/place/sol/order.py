"""参考答案：48 种全试一遍。"""
import itertools

SITE, ROW = 0.46, 2.72
WIDTH = {"q": 4, "n": 4, "r": 5}


def length(cells, book, order, flip):
    nets = {}
    for name, w, pins, _ in cells:
        row, site, _ = book[name]
        k = order.index(name[0])
        # 这一位的左边，加上排在它前面的几个
        left = 13 * (site // 13) + sum(WIDTH[c] for c in order[:k])
        for net, x, y, _ in pins:
            px = left * SITE + (w * SITE - x if flip[k] == "1" else x)
            py = row * ROW + (ROW - y if row % 2 else y)
            nets.setdefault(net, []).append((px, py))
    total = 0.0
    for xy in nets.values():
        xs, ys = [p[0] for p in xy], [p[1] for p in xy]
        total += max(xs) - min(xs) + max(ys) - min(ys)
    return total


def best(cells, book):
    orders = ["".join(o) for o in itertools.permutations("qnr")]
    flips = ["".join(f) for f in itertools.product("01", repeat=3)]
    every = itertools.product(orders, flips)
    return min(every, key=lambda x: length(cells, book, *x))
