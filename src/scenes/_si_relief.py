"""把一张网格上的数画成起伏的面，再按高低切成几条色带。si_return、si_slot、si_wave 共用。"""


def clip(poly, level, above):
    """多边形里 z 高于（或低于）level 的那一部分。"""
    out = []
    for p, n in zip(poly, poly[1:] + poly[:1]):
        inside, after = (p[2] >= level) == above or p[2] == level, (n[2] >= level) == above or n[2] == level
        if inside:
            out.append(p)
        if inside != after:
            t = (level - p[2]) / (n[2] - p[2])
            out.append((p[0] + t * (n[0] - p[0]), p[1] + t * (n[1] - p[1]), level))
    return out


def quads(grid, x, y, skip=()):
    """grid[行][列] 是高度，x(列)、y(行) 是位置：每一格一个四边形。skip：不画的格子 {(行, 列)}（平面上的缝）。"""
    return [[(x(a), y(b), grid[b][a]) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            for j in range(len(grid) - 1) for i in range(len(grid[0]) - 1) if (j, i) not in skip]


def fans(grid, mids, x, y):
    """每一格正中间也有一个高度：切成四个三角形，两个方向的折痕都画得直。"""
    out = []
    for q, z in zip(quads(grid, x, y), (v for r in mids for v in r)):
        c = ((q[0][0] + q[1][0]) / 2, (q[0][1] + q[3][1]) / 2, z)
        out += [[p, n, c] for p, n in zip(q, q[1:] + q[:1])]
    return out


def bands(polys, levels):
    """levels 把高度分成几段：每一段一份（顶点, 面）。"""
    edges = [-1e9, *levels, 1e9]
    parts = [({}, [], []) for _ in edges[1:]]
    for poly in polys:
        low, high = min(p[2] for p in poly), max(p[2] for p in poly)
        for (index, verts, faces), lo, hi in zip(parts, edges, edges[1:]):
            if high < lo or low > hi:
                continue
            f = []
            for p in clip(clip(poly, lo, True), hi, False):
                key = tuple(round(v, 4) for v in p)
                if key not in index:
                    index[key] = len(verts)
                    verts.append(p)
                if index[key] not in f:
                    f.append(index[key])
            if len(f) > 2:
                faces.append(tuple(f))
    return [(v, f) for _, v, f in parts]


def finer(grid, n):
    """每一格再分成 n 份，中间的值用 Catmull–Rom 曲线补：经过原来的每一个数，不高过也不低过两边的数，只是看上去光滑。"""
    def row(r):
        out = []
        for i in range(len(r) - 1):
            a, b, c, d = r[max(i - 1, 0)], r[i], r[i + 1], r[min(i + 2, len(r) - 1)]
            for k in range(n):
                t = k / n
                v = b + t / 2 * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))
                out.append(min(max(v, min(b, c)), max(b, c)))
        return out + [r[-1]]
    wide = [row(r) for r in grid]
    return [list(r) for r in zip(*[row(list(c)) for c in zip(*wide)])]


def skirt(grid, x, y, floor):
    """四周的侧面：从边上的高度垂到 floor，免得起伏的面像一张飘着的布。"""
    ny, nx = len(grid) - 1, len(grid[0]) - 1
    ring = ([(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)]
            + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)])
    verts = [(x(i), y(j), grid[j][i]) for i, j in ring] + [(x(i), y(j), floor) for i, j in ring]
    n = len(ring)
    return verts, [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
