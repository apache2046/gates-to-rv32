"""处理器版图左下角，第一处电源条交叉的地方：从单元的轨道到第 5 层，电流一路经过哪些通孔。
图形取自做完的 GDS（asic/gds/build/rv32），高度取自 PDK，长宽高同一个比例。左边是电源网，右边是地网。单元里面的晶体管、第 1 层的信号线没有画；第 2、3 层的信号线画成半透明的。"""
# data: asic/gds/designs/rv32/config.yaml
from kit import Scene

import _sky130 as sky

FRAME = (19.7, 26.75, 27.3, 31.75)
gds = next((sky.ROOT / "asic/gds/build/rv32/run/final/gds").glob("*.gds"))
sh = sky.shapes(sky.load(gds), "rv32_top", FRAME)
s = Scene(azim=-28, elev=24, margin=0.07)
Z = {k: v[1:] for k, v in sky.STACK.items()}


def layer(name, *, until=None):
    """一层金属，连同它下面的孔。电源网和地网的图形实心，信号线淡一点。until 只管金属，孔一直留着。"""
    hole, (lo, hi) = sky.BELOW[name], Z[name]
    for key, mat, a, b in ((hole, sky.MAT[hole], *Z[hole]), (name, name, lo, hi)):
        mine, other = [], []
        for r in sky.union([p for p in sh.get(sky.STACK[key][0], []) if sky.straight(p)], FRAME):
            (mine if supply(key, r) else other).append((r[0], r[1], a, r[2], r[3], b))
        s.boxes(mat, mine, bevel=0.015 if key != "met1" else 0, until=until if key == name else None)
        if name != "met1":
            s.boxes(mat, other, bevel=0, alpha=0.3, until=until)


def supply(key, r):
    """这个长方形属于电源网或者地网吗。轨道 0.48 宽，在 y = 27.20 和 29.92；交叉处的一摞孔在 x = 21.84 和 25.14。"""
    cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
    if key in ("met4", "met5", "via4"):
        return True
    rail = min(abs(cy - 27.20), abs(cy - 29.92)) < 0.26
    if key == "met1":
        return rail and r[3] - r[1] > 0.05
    if key == "mcon":
        return rail
    return rail and min(abs(cx - 21.84), abs(cx - 25.14)) < 0.85


with s.group("sub", "单元那一层"):
    s.box("sti", (FRAME[0], FRAME[1], -0.35), (FRAME[2], FRAME[3], Z["mcon"][0]), bevel=0)
s.step("单元的轨道", "第 1 层金属，0.48 微米宽，一行单元的电都从这里取。左后方是电源，右前方是地。")
with s.group("met1", "第 1 层", lift=0.6):
    layer("met1")
s.step("一排排小通孔", "1 – 2 层之间五个，2 – 3 层之间四个。中间两层金属只有一小块，用来接住上下两排孔。")
with s.group("met2", "第 2 层", lift=1.6):
    layer("met2")
with s.group("met3", "第 3 层", lift=2.8):
    layer("met3")
s.step("竖着的电源条", "第 4 层，1.6 微米宽，底下又是四个小孔。它跨过全部 81 条轨道。")
with s.group("met4", "第 4 层", lift=4.2):
    layer("met4")
s.step("横着的电源条", "第 5 层最厚。它和第 4 层只靠交叉处的一个大通孔连着。")
with s.group("met5", "第 5 层", lift=6.0):
    layer("met5", until=4)
s.step("把第 5 层拿开", "整颗处理器的电流如果从这一角进来，这一个孔要流过 3.26 毫安，上限是 2.49。", near=((20.4, 26.75, 2.9), (23.6, 29.0, 5.0)))
s.label("电源的轨道", (19.75, 29.92, Z["met1"][1]), sub="VPWR", side="L", steps=(1, 2))
s.label("地的轨道", (27.25, 27.2, Z["met1"][1]), sub="VGND", side="R", steps=(1, 1))
s.label("四个小通孔", (25.14, 27.1, 3.5), sub="3 – 4 层", side="R", steps=(3, 3))
s.label("四个小通孔", (25.14, 27.1, 2.25), sub="2 – 3 层", side="R", steps=(2, 2))
s.label("五个小通孔", (25.14, 27.12, 1.55), sub="1 – 2 层", side="R", steps=(2, 2))
s.label("电源条", (21.84, 26.75, 4.1), sub="第 4 层", side="L", steps=(3, 4))
s.label("地条", (25.14, 26.75, 4.1), sub="第 4 层", side="R", steps=(3, 4))
s.label("电源条", (19.7, 27.53, 5.7), sub="第 5 层", side="L", steps=(4, 4))
s.label("只有一个孔", (21.84, 27.13, 4.8), sub="0.8 µm 见方", side="L", steps=(4, 5))
s.done()
