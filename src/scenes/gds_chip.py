"""读者自己做出来的那颗计数器芯片，从 GDS 里的每一个图形搭起来：平面图形来自 asic/gds/build/counter/run/final/gds/counter.gds（make gds D=counter），高度来自工艺文档（见 _sky130.py）。
横竖同一个比例。绝缘层没有画；硅片只画了最上面 3 微米。标签的位置（引脚、触发器、时钟线、电源条、decap）取自同一次运行的 DEF。"""
# data: src/scenes/_sky130.py
# data: asic/gds/build/counter/run/final/gds/counter.gds
import _sky130 as sky
from kit import Scene

s = Scene(azim=-30, elev=36, size=(1250, 820))
sh = sky.shapes(sky.load(sky.ROOT / "asic/gds/build/counter/run/final/gds/counter.gds"), "counter")
F, BASE, L = (0.0, 0.0, 50.0, 50.0), 3.0, 5.0
P, M1, M2, M3, M4, M5 = (sky.STACK[k][2] for k in ("poly", "met1", "met2", "met3", "met4", "met5"))

s.step("晶体管", "红条压过青块或橙块的地方，一处就是一只晶体管；大片的红是填空格的小电容")
sky.silicon(s, sh, F, base=BASE)
sky.gate(s, sh, F, lift=L)
s.dim("50 µm", (0, 0, -BASE), (50, 0, -BASE), off=16)
s.label("decap", (9.7, 18.6, P), side="L", sub="小电容", steps=(1, 2))
s.label("触发器", (24.6, 14.9, P), side="R", sub="存 q[0]", steps=(1, 2))
s.step(sky.TITLE["li1"], "单元里面的连线，把晶体管接成门")
sky.metal(s, sh, "li1", F, lift=L)
s.step(sky.TITLE["met1"], "每行上下各一条电源轨；夹在中间、横着走的是信号线")
sky.metal(s, sh, "met1", F, lift=L)
s.label("电源轨", (44.0, 10.88, M1), side="R", steps=(3, 3))
s.step(sky.TITLE["met2"], "信号线竖着走，和第 1 层垂直；交叉的地方打一个通孔，就能换层")
sky.metal(s, sh, "met2", F, lift=L)
s.label("时钟线", (21.39, 8.8, M2), side="R", sub="通到第 1 个缓冲器", steps=(4, 4))
s.step(sky.TITLE["met3"], "横着走，把信号送到左右两边的引脚")
sky.metal(s, sh, "met3", F, lift=L)
for n, y in (("en", 41.1), ("rst", 24.8), ("clk", 8.5)):
    s.label(n, (0.3, y, M3), side="L", steps=(5, 6))
for n, y in (("q[7]", 43.9), ("q[0]", 5.8)):
    s.label(n, (49.7, y, M3), side="R", steps=(5, 6))
s.step("第 4、5 层金属", "四竖两横的宽条全是电源和地，一根信号线也没有。做到这里，芯片就完整了")
sky.metal(s, sh, "met4", F, lift=L)
sky.metal(s, sh, "met5", F, lift=L)
s.label("VPWR", (9.72, 30.0, M4 - 0.4), side="L", steps=(6, 6))
s.label("VGND", (44.16, 19.2, M5 - 0.6), side="R", steps=(6, 6))
s.done()
