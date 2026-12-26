"""书里那颗芯片装进 QFN-48 以后的样子：买来的样子，揭开一角，再凑近看线的两头。单位 mm，三个方向同一个比例，没有夸大。
裸片的大小、焊盘和每根线的两端：asic/package/bond.py 按 asic/chip/pads.csv 排出来的打线图。24 脚没有线：芯片里是空的。
外形、脚、底部焊盘：Lattice FPGA-DS-02053-8.8 第 31 节（iCE40UP5K-SG48，脚对脚兼容）。裸片厚 0.254、线径 20.3 µm：同一颗芯片的材料申报表。
取的（没有公布）：胶膜厚 20 µm、线弧高 150 µm、悬出来的半层、四角的连筋。这颗芯片没有制造过，所以塑封体上没有印字，只有第 1 脚的记号。"""
# data: asic/chip/pads.csv
# data: computer/pins.csv
# data: asic/package/bond.py
# data: asic/package/shapes.py
# data: src/scenes/_bond.py
import _bond as B
from kit import Scene

s = Scene(azim=-32, elev=33, size=(1400, 930), margin=0.05, exposure=0.35)
dia = B.bond.ours()
(w, h), H, top = dia.die, 3.5, 0.85
z0, z1 = B.FRAME, B.FRAME + B.shapes.GLUE
OPEN = ((-H - 1, -H - 1, B.FRAME), (2.15, 2.15, 2))                          # 揭掉的部分：只在远处留一条边，看得见断面

s.step("买来的样子", "一块 7 毫米见方、不到 1 毫米厚的黑塑料。侧面一排小铜点是脚，圆点标着第 1 脚")
with s.group("mold", "塑封料", lift=(0, 0, 2.2)):
    s.box("mold", (-H, -H, 0.02), (H, H, top), bevel=0.012, until=1)
    s.cyl("mold", (-H + 0.62, H - 0.62), 0.22, top - 0.001, top + 0.0015, bevel=0, tint="#3d434b", until=1)
with s.group("frame", "引线框架"):
    s.boxes("copper", B.leads(), bevel=0)
    s.prism("copper", B.pad_outline(B.P.pad / 2), 0, B.HALF, bevel=0)
    s.prism("copper", B.pad_outline(B.P.pad / 2 + 0.12), B.HALF, B.FRAME, bevel=0.006)
    for q in B.bars():
        s.prism("copper", q, B.HALF, B.FRAME, bevel=0)
s.label("塑封料", (0.6, -0.6, top), side="R", sub="环氧树脂加石英粉", steps=(1, 1))
s.label("第 1 脚的记号", (-H + 0.62, H - 0.62, top), side="L", steps=(1, 1))
s.label("脚", (-H, -1.75, 0.1), side="L", sub="和侧面齐平，焊在底下", steps=(1, 1))
s.dim("7.0 mm", (-H, -H, 0.02), (H, -H, 0.02), off=20, steps=(1, 1))

s.step("揭开一角", "中间那一小片才是裸片。它粘在一整块铜上，四周一圈细线，一头在裸片上，一头在脚上")
with s.group("mold", "塑封料", lift=(0, 0, 2.2)):
    with s.cutaway(*OPEN):
        s.box("mold", (-H, -H, B.FRAME), (H, H, top), bevel=0)
with s.group("fill", "脚之间的塑封料"):
    s.box("mold", (-H, -H, 0.02), (H, H, B.FRAME - 0.0005), bevel=0)
with s.group("glue", "粘片胶", lift=(0, 0, 0.5)):
    s.box("epoxy", (-w / 2 - 0.02, -h / 2 - 0.02, z0), (w / 2 + 0.02, h / 2 + 0.02, z1), bevel=0)
with s.group("die", "裸片", lift=(0, 0, 1.0)):
    s.box("die", (-w / 2, -h / 2, z1), (w / 2, h / 2, B.TOP), bevel=0.003)
    s.boxes("aluminium", [(p.x - p.open / 2, p.y - p.open / 2, B.TOP - 0.001, p.x + p.open / 2, p.y + p.open / 2, B.TOP + 0.001) for p in dia.wires], bevel=0)
with s.group("wire", "键合线", lift=(0, 0, 1.0)):
    close = [p for p in dia.wires if dia.side(p) == "S"][:7]                  # 第 3 步凑近看的那几根，球画得圆一些
    s.mesh("copper", *B.wires(dia, keep=lambda p: p not in close), smooth=True, tint="#d98a55")
    s.mesh("copper", *B.wires(dia, 18, keep=lambda p: p in close), smooth=True, tint="#d98a55")
s.label("裸片", (0.1, 0.1, B.TOP), side="T", sub=f"{w:.2f} mm 见方", steps=(2, 2))
q = next(p for p in dia.wires if p.to == "6")
s.label("键合线", ((q.x + 2 * q.tx) / 3, (q.y + 2 * q.ty) / 3, z0 + 0.15), side="L", sub="铜，粗 0.02 mm", steps=(2, 2))
s.label("底部焊盘", (-1.0, -2.2, z0), side="L", sub="一整块铜，从底面露出", steps=(2, 2))
s.label("脚", (-3.3, -2.25, z0), side="L", sub="每边 12 只，间距 0.5 mm", steps=(2, 2))
g = min((p for p in dia.wires if p.to == "EP" and dia.side(p) == "S"), key=lambda p: -p.x)
s.label("地线打到底下", (g.tx, g.ty, z0 + 0.01), side="R", sub="底部焊盘就是地", steps=(2, 2))
s.label("塑封料的断面", (2.15, -2.9, 0.62), side="R", steps=(2, 2))

corner = [p for p in dia.wires if dia.side(p) == "S"][:4]
xs = [p.x for p in corner]
s.step("凑近看：球压在裸片上", "线先被火花烧出一个小球，再压扁在铝焊盘上。焊盘只有 0.066 毫米宽，和一根头发丝差不多",
       near=((min(xs) - 0.07, -h / 2 - 0.05, B.TOP - 0.10), (max(xs) + 0.05, -h / 2 + 0.20, B.TOP + 0.13)))
p = corner[3]
s.label("压扁的球", (p.x, p.y - 0.02, B.TOP + 0.008), side="R", sub="直径约 46 µm", steps=(3, 3))
s.label("铝焊盘", (corner[1].x - 0.02, corner[1].y + 0.029, B.TOP + 0.001), side="L", sub="开口 66 µm", steps=(3, 3))
s.label("线颈", (corner[2].x, corner[2].y, B.TOP + 0.075), side="T", steps=(3, 3))

foot = [q for q in dia.wires if q.to in ("14", "15", "16")]
s.step("再看另一头：线压在脚上", "这一头没有球，劈刀把线直接压扁、扯断，留下一片薄薄的鱼尾",
       near=((foot[0].tx - 0.20, -H - 0.02, 0.0), (foot[-1].tx + 0.20, -H + 0.62, 0.34)))
s.label("压扁的线尾", (foot[1].tx, foot[1].ty, B.FRAME + 0.008), side="T", steps=(4, 4))
s.label("悬出来的半层", (foot[2].tx + 0.06, -H + 0.50, B.FRAME), side="R", sub="塑封料钻到底下，把脚抓牢", steps=(4, 4))
s.label("脚", (foot[0].tx - 0.05, -H, 0.12), side="L", sub="宽 0.225 mm", steps=(4, 4))
s.done()
