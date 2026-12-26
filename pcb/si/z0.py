"""特性阻抗：场求解器先和精确解对一次，再拿它去量两条有名的公式。

    python3 z0.py                                 一张表：线宽从 0.10 到 1.05 mm
    python3 z0.py --w 0.35 --h 0.21 --er 4.4      只算一种截面（单位 mm；铜厚 --t，不写是 0.035）
"""
import math
import sys

import field
from show import answer, option, plant, table

H, T, ER = 0.2104, 0.035, 4.4                     # 我们的四层板，外层：离平面多远，铜多厚，介电常数


def ipc(w, h, t, er):
    """IPC-2141 的微带线公式。板厂的网页、软件里的小计算器，到处都是它。"""
    return 87 / math.sqrt(er + 1.41) * math.log(5.98 * h / (0.8 * w + t))


def hj(w, h, t, er):
    """Hammerstad 和 Jensen 1980 年的公式，照 KiCad 的计算器里的写法。"""
    def air(u):
        f = 6 + (2 * math.pi - 6) * math.exp(-((30.666 / u) ** 0.7528))
        return 60 * math.log(f / u + math.sqrt(1 + 4 / u ** 2))
    u, th = w / h, t / h
    fat = th / math.pi * math.log(1 + 4 * math.e * math.tanh(math.sqrt(6.517 * u)) ** 2 / th)
    u += fat / 2 * (1 + 1 / math.cosh(math.sqrt(er - 1)))         # 有厚度的线，像一根更宽的薄线
    a = (1 + math.log((u ** 4 + u ** 2 / 2704) / (u ** 4 + 0.432)) / 49
         + math.log(1 + u ** 3 / 5929.741) / 18.7)
    b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
    return air(u) / math.sqrt((er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b))


def buried(w, b, er, n=24, far=30):
    """内层走线：零厚度的一片，夹在相距 b 的两块平面正中间。上下各有一串镜像，一负一正地排下去。
    这种级数收得很慢；把最后两项的分量减轻，30 项就够了。"""
    wall = [((p, 0.0), (q, 0.0)) for p, q in field.cuts(0.0, w, n)]
    last = {far - 1: 0.75, far: 0.25}
    seen = [(k * b, (-1) ** k * last.get(k, 1.0)) for k in range(1, far + 1)]
    m = [[-(field.pull(*mid, c, d) + 2 * sum(s * field.pull(mid[0], z, c, d) for z, s in seen))
          / (2 * math.pi * field.E0 * er) for c, d in wall]
         for mid in [((p[0] + q[0]) / 2, 0.0) for p, q in wall]]
    c = sum(v * (q[0] - p[0]) for v, (p, q) in zip(field.solve(m, [1.0] * n), wall))
    return math.sqrt(er) / (field.C0 * c)


def exact(w, b, er):
    """同一个截面的精确解（Cohn 1954）：两个椭圆积分的比，用算术几何平均来算。"""
    def agm(x, y):
        while abs(x - y) > 1e-14:
            x, y = (x + y) / 2, math.sqrt(x * y)
        return x
    k = 1 / math.cosh(math.pi * w / (2 * b))
    return 376.7303 / (4 * math.sqrt(er)) * agm(1.0, k) / agm(1.0, math.sqrt(1 - k * k))


def off(x, ref):
    return f"{100 * (x / ref - 1):+.1f} %"


def main():
    plant(field, sys.modules[__name__])
    w, h, t, er = (option("--" + k, v) for k, v in (("w", 0), ("h", H), ("t", T), ("er", ER)))
    if w:
        z, ps, c, ind = field.one(w, h, t, er)
        if not answer({"z": z, "ps": ps, "c": c, "l": ind}):
            print(f"线宽 {w:g} mm，离平面 {h:g} mm，铜厚 {t:g} mm，εr {er:g}")
            print(f"  特性阻抗 {z:.1f} Ω，信号走 1 mm 要 {ps:.2f} ps")
            print(f"  每毫米 {c * 1e12:.1f} fF、{ind * 1e6:.3f} nH")
            print(f"  IPC-2141 的公式说 {ipc(w, h, t, er):.1f} Ω（{off(ipc(w, h, t, er), z)}）")
        return
    known = [(r, buried(r, 1.0, ER), exact(r, 1.0, ER)) for r in (0.1, 0.5, 1.0, 3.0)]
    ws = (0.10, 0.15, 0.20, 0.35, 0.50, 0.70, 1.05)
    rows = [(w, *field.one(w, h, t, er)[:2], ipc(w, h, t, er), hj(w, h, t, er)) for w in ws]
    if answer({"known": known, "rows": rows}):
        return
    print("先考求解器：内层的薄片，有精确解")
    table(("线宽 / 平面间距", "求解器 Ω", "精确解 Ω", "差"),
          [(r, f"{a:.2f}", f"{b:.2f}", f"{100 * (a / b - 1):+.2f} %") for r, a, b in known])
    print(f"\n再量公式：外层走线，离平面 {h:g} mm，铜厚 {t:g} mm，εr {er:g}")
    table(("线宽 mm", "求解器 Ω", "IPC-2141", "差", "Hammerstad", "差", "ps / mm"),
          [(f"{w:.2f}", f"{z:.1f}", f"{a:.1f}", off(a, z), f"{b:.1f}", off(b, z), f"{ps:.2f}")
           for w, z, ps, a, b in rows])


if __name__ == "__main__":
    main()
