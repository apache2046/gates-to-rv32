"""同一颗稳压器，两种封装，焊在同样的测试板上：热怎样摊开，硅片多热？解方程的是 asic/package/heat.py。

    python3 spread.py               两种封装的热阻，和手册对；再算 0.56 W 时各处的温度（约一分钟）
    python3 spread.py --vias 0      WSON-6 的焊盘底下不打孔
    python3 spread.py --fine 0.2    格子再细一些，看结果还变不变（几分钟）

外形尺寸照 TLV755P 手册第 31、32、39、40 页的图。里面的没有公布，是取的：硅片 1.0 × 0.8 × 0.2 mm，SOT-23-5 里托着它的铜片 1.5 × 1.0 mm，
和 2 号脚是一整块。板子照 JEDEC 的测试板：76 mm 见方，1.6 mm 厚，两层完整的铜平面；每只脚连着一条 0.25 mm 宽、25 mm 长的走线。
两种封装左右都对称（对称面穿过 2 号脚，或者穿过底部焊盘的正中），所以只算一半。

格子有多细，结果差多少（0.56 W 时的硅片，°C）：
    fine        0.4      0.3      0.2      0.14    外推到无限细
    SOT-23-5   139.1    136.0    133.0    130.5    约 125
    WSON-6      68.2     67.9     67.5     66.9    约 66
所以默认的 0.3 把 SOT-23-5 多算了大约 10 °C。和手册的差别更大，低两三成，那来自没有公布的尺寸。
"""
import math
import sys

from show import HERE, answer, option, table

LAB = HERE.parents[1] / "asic" / "package"
sys.path.append(str(LAB))
from heat import Model, grid  # noqa: E402

# 导热系数 W/mK：铜、引线框架的铜合金、硅、焊锡、塑封料、板材顺着和穿过、粘片胶
CU, FRAME, SI, TIN, MOLD, FR_XY, FR_Z, GLUE = 390.0, 260.0, 120.0, 58.0, 0.9, 0.87, 0.31, 1.5
HALF, PLANE = 38.1, 37.1                                                                   # 板边、铜平面的边
# 从下往上的高度，mm：板底 0，两层平面，表层铜 1.53 – 1.60，焊锡 0.05
Z_LOW, Z_UP, Z_CU, Z_TOP = 0.35, 1.145, 1.53, 1.60
PUBLISHED = {"SOT-23-5": 231.1, "WSON-6": 100.2}


def span(a, b):
    return (a, b) if a < b else (b, a)


def lines(parts, axis, fine):
    """这个方向上的格线。每一块材料的边都必须在线上：漏掉一条，焊盘的宽度就跟着格子的粗细变，算出来的温度也跟着变。
    热从 0.25 mm 宽的走线往下，在 0.35 mm 厚的板材里向两旁散开。所以横着跨过走线的方向，和表层下面这一层，要分得最细。"""
    edges, thin = [v for p in parts for v in p[axis]], 0.3 * fine
    if axis == 2:                                                                          # 高度：一层一层地分
        marks = sorted({round(v, 4) for v in edges})
        out = marks[:1]
        for a, b in zip(marks, marks[1:]):
            n = math.ceil((b - a) / (thin if Z_UP < a and b <= Z_CU + 1e-6 else fine) - 1e-9)
            out += [a + (b - a) * (i + 1) / n for i in range(n)]
        return out
    if axis == 0:
        return grid([v for v in edges if v > 0], HALF, thin, 1.5, 1.5)
    right = grid([v for v in edges if v > 0], HALF, fine, 1.5, 2.2)
    left = grid([-v for v in edges if v < 0], HALF, fine, 1.5, 2.2)
    return [-v for v in reversed(left)][:-1] + right


def build(kind, watt=1.0, vias=2, fine=0.3):
    """x ≥ 0 的一半。y 是从一排脚到另一排脚的方向。先把东西一件一件摆好，再照它们的边画格线。"""
    parts = []

    def put(name, k, x, y, z, w=0.0):
        parts.append((x, y, z, k, w, name))
    sot = kind == "SOT-23-5"
    # 焊盘：(离对称面多远, 中心的 y)；离对称面 0 的只算一半
    pads = [(0.0, -1.3), (0.95, -1.3), (0.95, 1.3)] if sot else [(0.0, -0.975), (0.65, -0.975), (0.0, 0.975), (0.65, 0.975)]
    wide, long = (0.6, 1.1) if sot else (0.3, 0.45)
    bx, by, z0, tall = (1.45, 0.8, 0.10, 1.1) if sot else (1.0, 1.0, 0.0, 0.75)                 # 塑封体的半长、半宽，离板多高，多厚
    lead = 0.15 if sot else 0.20
    t = Z_TOP + 0.05                                                                       # 焊锡上面
    paddle = t + z0 + 0.45 if sot else t                                                   # 托着硅片的铜片在多高
    die = paddle + lead + 0.02
    a = 0.2 * math.sqrt(math.pi) / 4                                                       # 0.2 mm 的过孔换成截面一样大的方柱，这是半边长
    wall = math.pi * (0.1 ** 2 - 0.08 ** 2)                                                # 孔壁那一圈铜的截面
    k_via = (wall * CU + (4 * a * a - wall) * FR_Z) / (4 * a * a)
    put("板", (FR_XY, FR_XY, FR_Z), (0, HALF), (-HALF, HALF), (0, Z_TOP))
    for z in (Z_LOW, Z_UP):
        put("平面", CU, (0, PLANE), (-PLANE, PLANE), (z, z + 0.035))
    for x, y in pads:                                                                      # 焊盘和走线
        s = 1 if y > 0 else -1
        put("铜", CU, (max(0, x - wide / 2), x + wide / 2), (y - long / 2, y + long / 2), (Z_CU, Z_TOP))
        put("铜", CU, (max(0, x - 0.125), x + 0.125), span(y, s * 25.0), (Z_CU, Z_TOP))
    if not sot:                                                                            # 底部焊盘，过孔通到两层平面
        put("铜", CU, (0, 0.5), (-0.8, 0.8), (Z_CU, Z_TOP))
        for n in range(vias):
            y = -0.55 + 1.1 * n / max(1, vias - 1)
            put("过孔", (k_via / 2, k_via / 2, k_via), (0, a), (y - a, y + a), (Z_LOW, Z_CU))
    put("塑封", MOLD, (0, bx), (-by, by), (t + z0, t + z0 + tall))
    for x, y in pads:
        s, w = (1 if y > 0 else -1), (0.4 if sot else 0.3) / 2
        across, foot = (max(0, x - w), x + w), span(s * 1.0, s * 1.4) if sot else span(s * 0.75, s * 1.0)
        put("焊锡", TIN, across, foot, (Z_TOP, t))
        put("脚", FRAME, across, foot, (t, t + lead))
        if sot:                                                                            # 弯脚：立起来的一段，再伸进塑封体
            put("脚", FRAME, across, span(s * 0.8, s * 1.0), (t, paddle + lead))
            put("脚", FRAME, across, span(s * (0.5 if x else 0.4), s * 0.8), (paddle, paddle + lead))
    if sot:
        put("铜片", FRAME, (0, 0.75), (-0.5, 0.4), (paddle, paddle + lead))
    else:
        put("焊锡", TIN, (0, 0.5), (-0.8, 0.8), (Z_TOP, t))
        put("铜片", FRAME, (0, 0.5), (-0.8, 0.8), (t, t + lead))
    put("胶", GLUE, (0, 0.5), (-0.4, 0.4), (paddle + lead, die))
    put("硅片", SI, (0, 0.5), (-0.4, 0.4), (die, die + 0.18))
    put("结", SI, (0, 0.5), (-0.4, 0.4), (die + 0.18, die + 0.20), watt / 2)
    m = Model(*(lines(parts, axis, fine) for axis in range(3)))
    for p in parts:
        m.box(*p)
    return m


def main():
    vias, fine, watt, out = int(option("vias", 2)), option("fine", 0.3), 0.56, []
    for kind, says in PUBLISHED.items():
        r = build(kind, watt, vias, fine).solve()
        out.append([kind, r.hot("结") / watt, says, 25 + r.hot("结"), 25 + r.hot("铜"), 25 + r.hot("平面"), (r.lost["上面"] + r.lost["下面"]) * 2 / watt])
    if answer(out):
        return
    table(["焊在测试板上，0.56 W，周围 25 °C", "算出来 K/W", "手册 K/W", "硅片 °C", "脚下的铜 °C", "地平面最热处 °C"], [[k, f"{a:.0f}", f"{b:.0f}", f"{c:.0f}", f"{d:.0f}", f"{e:.0f}"] for k, a, b, c, d, e, _ in out])
    print(f"  散走的热 ÷ 放进去的热：{' '.join(f'{r[6]:.3f}' for r in out)}")


if __name__ == "__main__":
    main()
