"""拿掉一个节点：补上了等效的电导。"""


def remove(g: dict, pull: dict, n) -> None:
    near = g.pop(n)
    total = sum(near.values())
    pull.pop(n, None)
    for a, ga in near.items():
        del g[a][n]
        for b, gb in near.items():
            if b != a:
                g[a][b] = g[a].get(b, 0.0) + ga * gb / total
