"""一条引线框架上的六颗 QFN-48：从一片蚀刻好的铜，到锯开的成品。单位 mm，没有夸大。
每颗的尺寸和 package_qfn 是同一份（_bond.py）；裸片和线来自 asic/package/bond.py 的打线图。
取的（没有查到公开的数）：条带多宽、一条上几颗、连着各只脚的横条宽 0.15、边框上的定位孔。刀缝 0.3：锯 QFN 的刀厚 0.2 – 0.5（ADT）。"""
# data: asic/chip/pads.csv
# data: computer/pins.csv
# data: asic/package/bond.py
# data: src/scenes/_bond.py
import _bond as B
from kit import Scene

s = Scene(azim=-32, elev=38, size=(1400, 900), margin=0.04, exposure=0.1)
KERF, NX, NY, RIM = 0.30, 3, 2, 2.2
STEP, H, TOP = 7.0 + KERF, 3.5, 0.85
AT = [((i - (NX - 1) / 2) * STEP, (j - (NY - 1) / 2) * STEP) for j in range(NY) for i in range(NX)]
W, D = NX * STEP / 2, NY * STEP / 2                                # 六颗占的半宽、半深
dia = B.bond.ours()
w, h = dia.die
one = next(a for a in AT if a[0] > 1 and a[1] < 0)                 # 最后抬起来的那一颗：右前方


def shift(boxes, x, y, z=0.0):
    return [(a + x, b + y, c + z, d + x, e + y, f + z) for a, b, c, d, e, f in boxes]


def thin(p):
    """一根线，省着画：五个点，三条边。"""
    path, _ = B.loop(p)
    path = [path[0], path[8], path[12], path[-3], path[-1]]
    return B.sweep(path, [B.WIRE / 2 * 1.15] * 5, 3)


ONE = B.merge([thin(p) for p in dia.bonded])
PADS = [(p.x - p.open / 2, p.y - p.open / 2, B.TOP - .001, p.x + p.open / 2, p.y + p.open / 2, B.TOP + .001) for p in dia.wires]


def frame(x, y, z, until=None):
    s.boxes("copper", shift(B.leads(), x, y, z), bevel=0, until=until)
    s.prism("copper", B.pad_outline(B.P.pad / 2, dx=x, dy=y), z, z + B.HALF, bevel=0, until=until)
    s.prism("copper", B.pad_outline(B.P.pad / 2 + .12, dx=x, dy=y), z + B.HALF, z + B.FRAME, bevel=0, until=until)
    for q in B.bars(dx=x, dy=y):
        s.prism("copper", q, z + B.HALF, z + B.FRAME, bevel=0, until=until)


k1 = s.step("引线框架：一片铜，蚀刻成形", "一片 0.2 毫米厚的铜，刻出六个底部焊盘和 288 只脚，现在全都连在一起")
with s.group("frame", "引线框架"):
    for x, y in AT:
        frame(x, y, 0, until=None if (x, y) != one else 5)
with s.group("rail", "连着各只脚的横条"):
    lines = [(i * STEP - W, -D - .15, i * STEP - W, D + .15) for i in range(NX + 1)] + [(-W - .15, j * STEP - D, W + .15, j * STEP - D) for j in range(NY + 1)]
    s.boxes("copper", [(a - .15 if a == c else a, b - .15 if b == d else b, .06, c + .15 if a == c else c, d + .15 if b == d else d, B.FRAME) for a, b, c, d in lines], bevel=0, until=4)
with s.group("rim", "边框"):
    x0, y0, x1, y1 = W + .15, D + .15, W + RIM, D + RIM
    s.prism("copper", [(-x1, -y1), (x1, -y1), (x1, y1), (-x1, y1)], 0, B.FRAME, holes=[[(-x0, -y0), (x0, -y0), (x0, y0), (-x0, y0)]] + [
        [(cx + .45 * a, cy + .45 * b) for a, b in ((1, 0), (.7, .7), (0, 1), (-.7, .7), (-1, 0), (-.7, -.7), (0, -1), (.7, -.7))] for cx in (-W * .8, 0, W * .8) for cy in (-D - RIM / 2 - .1, D + RIM / 2 + .1)], bevel=0)
s.label("底部焊盘", (AT[0][0], AT[0][1], B.FRAME), side="L", steps=(1, 1))
s.label("连筋", (AT[0][0] - 3.0, AT[0][1] + 3.0, B.FRAME), side="L", sub="把焊盘吊在四角", steps=(1, 1))
s.label("脚", (AT[1][0] + .25, AT[1][1] - 3.2, B.FRAME), side="B", sub="一头连着横条", steps=(1, 1))
s.label("横条", (AT[2][0] + STEP / 2, AT[2][1] + 1.0, B.FRAME), side="R", sub="以后沿着它锯开", steps=(1, 1))

k2 = s.step("粘片：放上裸片", "点一滴胶，或者用裸片背面自带的胶膜。晶圆测试没有通过的裸片不拿")
with s.group("die", "裸片"):
    for x, y in AT:
        u = None if (x, y) != one else 5
        s.box("epoxy", (x - w / 2 - .02, y - h / 2 - .02, B.FRAME), (x + w / 2 + .02, y + h / 2 + .02, B.FRAME + .02), bevel=0, until=u)
        s.box("die", (x - w / 2, y - h / 2, B.FRAME + .02), (x + w / 2, y + h / 2, B.TOP), bevel=0.004, until=u)
        s.boxes("aluminium", shift(PADS, x, y), bevel=0, until=u)
s.label("裸片", (AT[1][0], AT[1][1], B.TOP), side="T", sub=f"{w:.2f} mm 见方", steps=(2, 2))

k3 = s.step(f"打线：每颗 {len(dia.bonded)} 根", f"一台机器一秒钟最多打 17 根，这六颗至少要 {round(6 * len(dia.bonded) / 17)} 秒")
with s.group("wire", "键合线"):
    for x, y in AT:
        s.mesh("copper", [(a + x, b + y, c) for a, b, c in ONE[0]], ONE[1], smooth=True, tint="#d98a55", until=None if (x, y) != one else 5)
s.label("键合线", (AT[2][0] + 1.9, AT[2][1] - 0.5, 0.40), side="R", steps=(3, 3))

k4 = s.step("塑封：一次灌满整片", "170 多度的树脂压进模具，漫过裸片和细线，两三分钟变硬。灌得太快，线会被冲弯")
with s.group("mold", "塑封料", lift=(0, 0, 3)):
    s.box("mold", (-W - .3, -D - .3, .02), (W + .3, D + .3, TOP), bevel=0.03, until=4)
s.label("塑封料", (0, 0, TOP), side="T", sub="六颗连成一整块", steps=(4, 4))
s.label("边框", (W + 1.2, -D - 1.2, B.FRAME), side="R", sub="露在外面，机器夹着它走", steps=(4, 4))

k5 = s.step("切单：沿着横条锯开", "金刚石刀片横一刀、竖一刀，把横条整条锯掉。到这时候，每只脚才和别的脚断开")
with s.group("mold", "塑封料", lift=(0, 0, 3)):
    for x, y in AT:
        s.box("mold", (x - H, y - H, .02), (x + H, y + H, TOP), bevel=0, until=None if (x, y) != one else 5)
s.label("刀缝", (AT[0][0] + STEP / 2, -D, .6), side="L", sub="横条已经没有了", steps=(5, 5))

k6 = s.step("一颗一颗拿走", "接着逐颗测试，好的装进编带。侧面露出来的铜，就是刚才锯断的脚")
x, y = one
with s.group("out", "拿走的一颗"):
    frame(x + 1.2, y - 1.4, 2.6)
    s.box("mold", (x + 1.2 - H, y - 1.4 - H, 2.62), (x + 1.2 + H, y - 1.4 + H, 2.6 + TOP), bevel=0)
s.label("锯断的脚", (x + 1.2 + 1.25, y - 1.4 - H, 2.7), side="R", sub="断面和塑封料齐平", steps=(6, 6))
s.label("一颗 QFN-48", (x + 1.2 + 1, y - 1.4, 2.6 + TOP), side="R", sub="7 × 7 × 0.85 mm", steps=(6, 6))
s.done()
