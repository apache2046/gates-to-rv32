"""同一颗稳压器的两种封装，焊在同样的板子上，从正中切开；第二张图按算出来的温度上色。单位 mm；竖直方向拉高到 1.6 倍，不然铜箔看不见。
温度来自 pcb/sch/spread.py：0.56 W，静止空气，25 °C，和正文里是同一道题。模型只算对称面的一半，切面朝着我们。
只画离封装中心 3.3 mm 以内的一块；板子实际有 76 mm 宽，走线长 25 mm。"""
# data: pcb/sch/spread.py
# data: asic/package/heat.py
import sys
from pathlib import Path

from kit import Scene

LAB = Path(__file__).resolve().parents[2] / "pcb" / "sch"
sys.path.insert(0, str(LAB))
import spread  # noqa: E402

s = Scene(azim=-24, elev=30, size=(1500, 820), margin=0.05, zscale=1.6, exposure=0.3)
EDGE, DEEP, WATT, ROOM = 3.3, 3.0, 0.56, 25
RAMP = ["#6f8fb3", "#8fb0c4", "#b9cfc6", "#e3e0b4", "#f6d782", "#f8bd5c", "#f39c46", "#e87738", "#d5512f", "#b52f2a", "#8a1a26"]
PLACE = {"SOT-23-5": -3.75, "WSON-6": 3.75}
fields = {}
for kind in PLACE:
    m = spread.build(kind, WATT)
    fields[kind] = m.solve()
top = max(max(r.rise) for r in fields.values())
LOOK = {"板": ("fr4", "电路板", None), "平面": ("copper", "铜", None), "铜": ("copper", "铜", None), "过孔": ("copper", "铜", "#b5622f"), "焊锡": ("solder", "焊锡", None),
        "脚": ("copper", "引线框架", "#d08a5a"), "铜片": ("copper", "引线框架", "#d08a5a"), "胶": ("epoxy", "粘片胶", None), "硅片": ("die", "硅片", None), "结": ("red", "硅片", None)}


def shown(r):
    """画得到的格子：左右的编号，前后有几层。压着边界的那一格也算，画的时候切齐。"""
    xs, ys, _ = r.axes
    return [j for j in range(len(ys) - 1) if ys[j + 1] > -EDGE + 1e-6 and ys[j] < EDGE - 1e-6], sum(x < DEEP - 1e-6 for x in xs)


def merged(r, key, dx):
    """相邻的同类格子并成长条，减少方块的数目。原来的 x（离切面多远）变成深度，原来的 y 变成左右。"""
    xs, ys, zs = r.axes
    out = {}
    js, ni = shown(r)
    for k in range(len(zs) - 1):
        runs = {}
        for i in range(ni):
            j = 0
            while j < len(js):
                c = key(i, js[j], k)
                e = j
                while e < len(js) and key(i, js[e], k) == c:
                    e += 1
                if c is not None:
                    runs.setdefault((c, j, e), []).append(i)
                j = e
        for (c, j, e), rows in runs.items():
            a = rows[0]
            for i, nxt in zip(rows, rows[1:] + [None]):
                if nxt != i + 1:
                    out.setdefault(c, []).append((max(ys[js[j]], -EDGE) + dx, xs[a], zs[k], min(ys[js[e - 1] + 1], EDGE) + dx, min(xs[i + 1], DEEP), zs[k + 1]))
                    a = nxt
    return out


def surface(r, i, j, k, clear=()):
    """看得见的格子：贴着切面、外侧面，或者旁边没有东西（或者旁边是透明的塑封料）。"""
    if (i, j, k) not in r.at:
        return False
    js, ni = shown(r)
    if i in (0, ni - 1) or j in (js[0], js[-1]):
        return True
    return any(c not in r.at or r.name[r.at[c]] in clear for c in ((i, j, k + 1), (i + 1, j, k), (i, j + 1, k), (i, j, k - 1), (i - 1, j, k), (i, j - 1, k)))


k1 = s.step("左边 SOT-23-5，右边 WSON-6，从正中切开", "里面是同一颗硅片。左边的热要顺着脚走下来，脚连着的是一条细走线；右边的铜片直接焊在板上，底下还有过孔")
MOLD = {"SOT-23-5": (0.8, 1.45, 1.75, 2.85), "WSON-6": (1.0, 1.0, 1.65, 2.40)}                # 塑封体：半宽，多深，从多高到多高
for kind, r in fields.items():
    for name, boxes in merged(r, lambda i, j, k: r.name[r.at[i, j, k]] if surface(r, i, j, k, ("塑封",)) else None, PLACE[kind]).items():
        if name == "塑封":                                                                       # 画成一整块透明的，不然看得见里面一格一格的缝
            continue
        mat, title, tint = LOOK[name]
        with s.group(title, title):
            s.boxes(mat, boxes, bevel=0, tint=tint, until=k1)
    w, d, z0, z1 = MOLD[kind]
    with s.group("塑封料", "塑封料"):
        s.box("mold_clear", (PLACE[kind] - w, 0.03, z0), (PLACE[kind] + w, d, z1), tint="#59616d", until=k1)
a, b = PLACE["SOT-23-5"], PLACE["WSON-6"]
s.label("硅片", (a, 0, 2.52), side="T", sub="发热的在表面", steps=(1, 1))
s.label("2 号脚", (a - 1.15, 0, 1.85), side="L", sub="托着硅片的铜片伸出来的", steps=(1, 1))
s.label("走线", (a - 2.6, 0.1, 1.6), side="L", sub="0.25 mm 宽", steps=(1, 1))
s.label("散热焊盘", (b + 0.6, 0, 1.72), side="R", sub="1.0 × 1.6 mm，直接焊下去", steps=(1, 1))
s.label("过孔", (b + 0.6, 0, 1.3), side="R", sub="两个，0.2 mm", steps=(1, 1))
s.label("铜平面", (b + 2.9, 0, 1.16), side="R", sub="整块板都有", steps=(1, 1))

hot = {kind: ROOM + max(r.rise) for kind, r in fields.items()}
k2 = s.step("同样的 0.56 W", f"左边 {hot['SOT-23-5']:.0f} °C，右边 {hot['WSON-6']:.0f} °C。左边的热堵在脚上，下不去；右边一下来就摊到了铜平面上")
for kind, r in fields.items():
    def level(i, j, k):
        return min(10, int(11 * r.rise[r.at[i, j, k]] / top)) if surface(r, i, j, k) else None
    for lev, boxes in merged(r, level, PLACE[kind]).items():
        with s.group("t", "按温度上色"):
            s.boxes("white", boxes, bevel=0, tint=RAMP[lev], until=k2)
with s.group("ruler", "色尺"):
    for n, c in enumerate(RAMP):
        s.box("white", (EDGE + 4.6, 0, 0.2 * n), (EDGE + 5.0, 0.4, 0.2 * n + 0.18), bevel=0, tint=c, until=k2)
s.label(f"{hot['SOT-23-5']:.0f} °C", (a, 0, 2.52), side="T", sub="硅片", steps=(2, 2))
s.label(f"{ROOM + fields['SOT-23-5'].hot('铜'):.0f} °C", (a - 1.2, 0, 1.6), side="L", sub="2 号脚底下的铜", steps=(2, 2))
s.label(f"{hot['WSON-6']:.0f} °C", (b, 0, 2.05), side="T", sub="硅片", steps=(2, 2))
s.label(f"{ROOM + fields['WSON-6'].hot('平面'):.0f} °C", (b + 0.7, 0, 1.16), side="R", sub="地平面，焊盘底下", steps=(2, 2))
s.label(f"{ROOM + top:.0f} °C", (EDGE + 4.8, 0, 2.12), side="R", sub="最热", steps=(2, 2))
s.label(f"{ROOM} °C", (EDGE + 4.8, 0, 0.1), side="R", sub="周围的空气", steps=(2, 2))
s.done()
