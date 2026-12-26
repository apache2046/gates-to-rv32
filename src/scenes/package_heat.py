"""热从哪里走：QFN-48 焊在电路板上，从正中切开的四分之一，颜色是算出来的温度。单位 mm；竖直方向拉高到 2 倍，不然几十微米的铜和胶看不见。
温度来自 asic/package/qfn.py 和 heat.py：iCE40UP5K-SG48，1 W，静止空气，和正文里 make up5k、make unsolder 是同一道题。
模型只算 x > 0、y > 0 的四分之一，两个镜面正好是切面，朝着我们。只画离中心 9 mm 以内的一块；板子实际有 76 mm 宽。
板子多切掉 0.6 mm，切面正好穿过一排过孔。计算时一排脚和走线合成一种材料；第一张图照实物画成一条一条。"""
# data: asic/package/qfn.py
# data: asic/package/heat.py
# data: asic/package/shapes.py
import sys
from pathlib import Path

from kit import Scene

LAB = Path(__file__).resolve().parents[2] / "asic" / "package"
sys.path.insert(0, str(LAB))
import qfn  # noqa: E402

sys.path.remove(str(LAB))
s = Scene(azim=-38, elev=24, size=(1400, 930), margin=0.05, zscale=2.0, exposure=0.3)
EDGE, ROOM, DEEP, SKIN = 9.0, 25, 0.6, 1.53                    # 画到多远；室温；板子多切掉多少；表层铜从这个高度开始
# 十一级颜色：从常温的灰蓝，经过黄、橙，到最热的深红
RAMP = ["#6f8fb3", "#8fb0c4", "#b9cfc6", "#e3e0b4", "#f6d782", "#f8bd5c", "#f39c46", "#e87738", "#d5512f", "#b52f2a", "#8a1a26"]


def solved(**kw):
    m = qfn.build(**{**qfn.UP5K, **kw}, through=DEEP)
    return m, m.solve()


def names(m, r):
    """每一格是哪种材料。"""
    return {c: r.name[n] for c, n in r.at.items()}


def merged(m, r, key):
    """相邻的同类格子并成长条：先沿 x 并，再把一样长的沿 y 并。返回 {类: [长方体]}。"""
    xs, ys, zs = r.axes
    nx = sum(x < EDGE - 1e-9 for x in xs)
    ny = sum(y < EDGE - 1e-9 for y in ys)
    out = {}
    for k in range(len(zs) - 1):
        runs = {}
        for j in range(ny):
            i = 0
            while i < nx:
                c = key(i, j, k)
                e = i
                while e < nx and key(e, j, k) == c:
                    e += 1
                if c is not None:
                    runs.setdefault((c, i, e), []).append(j)
                i = e
        for (c, i, e), js in runs.items():
            a = js[0]
            for j, nxt in zip(js, js[1:] + [None]):
                if nxt != j + 1:
                    out.setdefault(c, []).append((xs[i], ys[a], zs[k], min(xs[e], EDGE), min(ys[j + 1], EDGE), zs[k + 1]))
                    a = nxt
    return out


def there(r, i, j, k):
    """这一格画不画：切掉的一条不画。"""
    xs, ys, zs = r.axes
    return (i, j, k) in r.at and not (zs[k + 1] < SKIN + 1e-6 and (xs[i + 1] < DEEP + 1e-6 or ys[j + 1] < DEEP + 1e-6))


def surface(r, i, j, k):
    """看得见的格子：贴着切面、外侧面，或者旁边没有东西。里面的不画，省一大半。"""
    xs, ys, _ = r.axes
    near = lambda v, n: n + 1 >= len(v) - 1 or v[n + 1] >= EDGE                       # noqa: E731
    return there(r, i, j, k) and (i == 0 or j == 0 or near(xs, i) or near(ys, j) or not all(there(r, *c) for c in ((i, j, k + 1), (i + 1, j, k), (i, j + 1, k), (i, j, k - 1), (i - 1, j, k), (i, j - 1, k))))


good, warm = solved()
loose, hot = solved(solder=False)
LOOK = {"板": ("fr4", "电路板", None), "平面": ("copper", "铜", None), "板上的焊盘": ("copper", "铜", None), "走线": ("copper", "铜", None), "过孔": ("copper", "铜", "#b5622f"), "塑封": ("mold", "塑封料", "#4a4f57"),
        "脚下的焊锡": ("solder", "焊锡", None), "底部的焊锡": ("solder", "焊锡", None), "脚": ("copper", "铜", "#d08a5a"), "底部焊盘": ("copper", "铜", "#d08a5a"), "胶": ("epoxy", "粘片胶", None), "裸片": ("die", "裸片", None), "结": ("red", "发热的一薄层", None)}

k1 = s.step("一颗 QFN 焊在板子上，切开看", "热从裸片表面那一薄层晶体管里出来，往下要穿过胶、铜、焊锡、过孔")
kind = names(good, warm)
kind = {c: "板" if n == "走线" else n for c, n in kind.items() if n not in ("脚", "脚下的焊锡")}          # 这三样另外一条一条地画
rows, body, tip = [0.25 + 0.5 * n for n in range(6)], 3.5, 3.1
strips = [("走线", tip, EDGE, SKIN, 1.6), ("脚下的焊锡", tip, body, 1.6, 1.65), ("脚", tip, body, 1.65, 1.853)]
STRIPS = {n: [b for v in rows for b in ((a, v - 0.1125, z0, e, v + 0.1125, z1), (v - 0.1125, a, z0, v + 0.1125, e, z1))] for n, a, e, z0, z1 in strips}
solid = merged(good, warm, lambda i, j, k: kind.get((i, j, k)) if surface(warm, i, j, k) else None)
for name, boxes in [*solid.items(), *((n, [(x0, y0, z0, x1, y1, z1 + 0.004 * (n == "走线")) for x0, y0, z0, x1, y1, z1 in b]) for n, b in STRIPS.items())]:
    mat, title, tint = LOOK[name]
    with s.group(title, title):
        s.boxes(mat, boxes, bevel=0, tint=tint, until=k1)
z = warm.axes[2]
top, land = z[-1], 1.6
s.label("裸片", (0, 0.5, 2.06), side="L", sub="表面一薄层在发热", steps=(1, 1))
s.label("塑封料", (0, 2.6, 2.3), side="L", sub="导热只有铜的四百分之一", steps=(1, 1))
s.label("底部焊盘和焊锡", (1.9, 0, 1.72), side="R", sub="热主要从这里下去", steps=(1, 1))
s.label("过孔", (1.8, 0.6, 0.75), side="R", sub="孔壁上一层铜", steps=(1, 1))
s.label("两层铜平面", (5.6, 0.6, 1.16), side="R", sub="把热摊开到整块板", steps=(1, 1))


def painted(m, r, until):
    """按温度上色。两次用同一把尺子：最热的那一级是没焊上时的结温。"""
    full = max(hot.rise)

    def level(i, j, k):
        c = (i, j, k)
        return min(10, int(11 * r.rise[r.at[c]] / full)) if surface(r, i, j, k) else None
    for lev, boxes in merged(m, r, level).items():
        with s.group("t", "按温度上色"):
            s.boxes("white", boxes, bevel=0, tint=RAMP[lev], until=until)


def ruler(until):
    """色尺：站在旁边的一摞小方块。"""
    with s.group("ruler", "色尺"):
        for n, c in enumerate(RAMP):
            s.box("white", (EDGE + 0.9, -0.2, 0.22 * n), (EDGE + 1.5, 0.4, 0.22 * n + 0.20), bevel=0, tint=c, until=until)


tj, tl = ROOM + max(warm.rise), ROOM + max(hot.rise)
k2 = s.step("底部焊盘焊好了，1 W", f"结温 {tj:.0f} °C。热穿过焊锡和过孔摊到铜平面上，整块板帮着散，塑封料的顶上几乎不出力")
painted(good, warm, k2)
ruler(k2 + 1)
s.label(f"{tj:.0f} °C", (0.3, 0, 2.08), side="T", sub="结温", steps=(2, 2))
s.label(f"{ROOM + warm.hot('板上的焊盘'):.0f} °C", (2.2, 0, 1.55), side="L", sub="板子上，焊盘底下", steps=(2, 2))
s.label("25 °C", (EDGE + 1.2, -0.2, 0.1), side="R", sub="周围的空气", steps=(2, 3))
s.label(f"{tl:.0f} °C", (EDGE + 1.2, -0.2, 2.32), side="R", sub="没焊上时的结温", steps=(2, 3))
k3 = s.step("同一颗，底部焊盘没有焊上", f"中间隔着 0.05 mm 的空气，热只能绕道四周的脚：结温 {tl:.0f} °C。从上面看，两颗一模一样")
painted(loose, hot, k3)
s.label(f"{tl:.0f} °C", (0.3, 0, 2.08), side="T", sub="结温", steps=(3, 3))
s.label("一层空气", (1.9, 0, 1.625), side="L", sub="厚 0.05 mm，热过不去", steps=(3, 3))
s.label("脚", (3.3, 0.25, 1.75), side="R", sub="热只好走这里", steps=(3, 3))
s.done()
