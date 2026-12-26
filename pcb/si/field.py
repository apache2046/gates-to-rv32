"""二维场求解器：给出走线的截面，算出它的电容、特性阻抗和信号的速度。

把铜的表面切成小段，每段上放一份未知的电荷。一份电荷在别处造成多少电压，有公式。
铜的每一处都必须是同一个电压：有几段，就有几个方程。解出电荷，加起来就是电容。
尺寸用什么单位都行，只看比例；电容、电感的单位是每米。没有算阻焊，也没有算损耗。
"""
import math

C0, E0 = 299792458.0, 8.8541878128e-12            # 真空里的光速；真空的介电常数


def solve(m, b):
    """高斯消元，解 m · x = b。"""
    n = len(b)
    rows = [r[:] + [v] for r, v in zip(m, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(rows[r][i]))
        rows[i], rows[p] = rows[p], rows[i]
        top, d = rows[i], rows[i][i]
        for r in range(i + 1, n):
            f = rows[r][i] / d
            if f:
                rows[r] = [a - f * c for a, c in zip(rows[r], top)]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (rows[i][n] - sum(rows[i][k] * x[k] for k in range(i + 1, n))) / rows[i][i]
    return x


def cuts(a, b, n):
    """从 a 到 b 切 n 段，两头切得细：电荷爱挤在棱角上。"""
    p = [a + (b - a) * (1 - math.cos(math.pi * k / n)) / 2 for k in range(n + 1)]
    return list(zip(p, p[1:]))


def trace(x0, w, t, n=24):
    """一根走线的表面：左边在 x0，宽 w，厚 t，底面在 y = 0。厚度是 0 就只有一片。"""
    wall = [((a, 0.0), (b, 0.0)) for a, b in cuts(x0, x0 + w, n)]
    if t:
        wall += [((a, t), (b, t)) for a, b in cuts(x0, x0 + w, n)]
        wall += [((x, a), (x, b)) for x in (x0, x0 + w) for a, b in cuts(0.0, t, n // 3)]
    return wall


def pull(px, py, a, b):
    """线段 a–b 上均匀的电荷在 (px, py) 造成的电压，正比于 ln(距离) 沿线段的积分。"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    size = math.hypot(dx, dy)
    ux, uy = dx / size, dy / size
    s = (a[0] - px) * ux + (a[1] - py) * uy
    d = abs((a[1] - py) * ux - (a[0] - px) * uy)

    def part(s):
        r2 = s * s + d * d
        v = s * math.log(r2) / 2 - s if r2 else 0.0
        return v + d * math.atan2(s, d) if d else v
    return part(s + size) - part(s)


def mirrors(h, er):
    """走线贴在一层厚 h 的介质上，介质下面是铜平面。平面和介质的表面都像镜子，
    一份电荷就有一串镜像。返回 [(镜像在下面多深, 有多强)]。"""
    k = (er - 1) / (er + 1)
    out = [(0.0, -k)] if k else []
    amp, n = -(1 - k * k), 1
    while abs(amp) > 1e-7:
        out.append((2 * n * h, amp))
        amp, n = -amp * k, n + 1
    return out


def charges(traces, volts, h, er):
    """每根走线上的电荷（库仑每米）。volts 是各根走线的电压。"""
    walls = [(k, a, b) for k, wall in enumerate(traces) for a, b in wall]
    seen = mirrors(h, er)
    m = []
    for _, a, b in walls:
        x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        m.append([-(pull(x, y, c, d) + sum(s * pull(x, y, (c[0], -c[1] - z), (d[0], -d[1] - z))
                                           for z, s in seen)) / (2 * math.pi * E0)
                  for _, c, d in walls])
    q = solve(m, [volts[k] for k, _, _ in walls])
    total = [0.0] * len(traces)
    for (k, a, b), v in zip(walls, q):
        total[k] += v * math.hypot(b[0] - a[0], b[1] - a[1])
    return total


def one(w, h, t, er):
    """一根走线。返回 Z0（欧）、走一毫米要几皮秒、每米电容、每米电感。"""
    wall = [trace(0.0, w, t)]
    c = charges(wall, [1.0], h, er)[0]
    air = charges(wall, [1.0], h, 1.0)[0]          # 把介质换成空气，再算一次
    ind = 1 / (C0 * C0 * air)                      # 空气里信号以光速走：L · C = 1 / c²
    return math.sqrt(ind / c), math.sqrt(ind * c) * 1e9, c, ind


def two(w, gap, h, t, er):
    """两根一样的走线，边到边隔 gap。返回偶模和奇模：各自的 Z0（欧）和每毫米皮秒。
    偶模：两根一起升。奇模：一根升，一根降。"""
    walls = [trace(0.0, w, t), trace(w + gap, w, t)]
    own, other = charges(walls, [1.0, 0.0], h, er)            # 只升一根，看两根上各有多少电荷
    own0, other0 = charges(walls, [1.0, 0.0], h, 1.0)
    out = []
    for sign in (1, -1):                                      # 两根都动，是两种“只动一根”的叠加
        c, air = own + sign * other, own0 + sign * other0
        out.append((1 / (C0 * math.sqrt(c * air)), math.sqrt(c / air) / C0 * 1e9))
    return out
