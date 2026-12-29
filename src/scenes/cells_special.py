"""一行里的六个单元：阱接触、与非门、去耦电容、常数、天线二极管、填充，左右紧挨着。图形取自 sky130_fd_sc_hd 的 GDS，高度取自工艺文档（见 _sky130.py），横竖同一个比例。绝缘层没有画。"""
# data: src/scenes/_sky130.py
import _sky130 as sky
from kit import Scene

ROW = [("tapvpwrvgnd_1", 1), ("nand2_1", 3), ("decap_3", 3), ("conb_1", 3), ("diode_2", 2), ("fill_1", 1)]
g, sh, x, at = sky.load(), {}, 0.0, {}
for name, n in ROW:
    for key, polys in sky.shapes(g, f"sky130_fd_sc_hd__{name}").items():
        sh.setdefault(key, []).extend([[(a + x, b) for a, b in p] for p in polys])
    at[name] = x
    x = round(x + 0.46 * n, 4)

s = Scene(azim=-28, elev=36, size=(1700, 980))
F = (0.0, -0.24, x, 2.96)
B, L = 0.55, 0.7
P = sky.STACK["poly"][2]
s.step("硅面和多晶硅", "只有与非门像你见过的样子；别的几个，有的没有栅极，有的栅极宽得出奇")
sky.silicon(s, sh, F, base=B)
sky.gate(s, sh, F, lift=L)
s.label("去耦电容", (at["decap_3"] + 0.45, 2.45, P), side="L", sub="两块宽栅极", steps=(1, 1))
s.label("与非门", (at["nand2_1"] + 0.5, 2.5, P), side="L", sub="两根栅极", steps=(1, 1))
s.label("阱接触", (at["tapvpwrvgnd_1"] + 0.23, 0.5, 0.0), side="L", sub="没有栅极", steps=(1, 1))
s.label("常数", (at["conb_1"] + 1.02, 2.35, P), side="R", sub="两条多晶硅电阻", steps=(1, 1))
s.label("天线二极管", (at["diode_2"] + 0.62, 0.8, 0.0), side="R", sub="一块扩散区", steps=(1, 1))
s.label("填充", (at["fill_1"] + 0.23, 0.2, 0.0), side="R", sub="什么也没有", steps=(1, 1))
s.step("凑近看阱接触", "只有 0.46 µm 宽。两块硅的类型和旁边的晶体管正好相反：这样才和底下的阱、衬底连成一体，不成二极管", near=((0.25, 0.4, -0.05), (1.05, 2.3, 0.15)))
s.label("N 型硅", (0.23, 2.1, 0.0), side="L", sub="把 N 阱接到 VPWR", steps=(2, 2))
s.label("P 型硅", (0.23, 0.6, 0.0), side="L", sub="把衬底接到 VGND", steps=(2, 2))
s.label("与非门的 P 管", (at["nand2_1"] + 0.28, 1.9, 0.0), side="R", sub="P 型，正好相反", steps=(2, 2))
s.step("凑近看去耦电容", "1.38 µm 宽。栅极接一条电源轨，两边的硅接另一条：管子一直通着，栅极和硅隔着一层薄氧化物，就是电容", near=((at["decap_3"] - 0.1, -0.24, -0.4), (at["decap_3"] + 1.48, 2.96, 0.3)))
s.label("上面的栅极", (at["decap_3"] + 0.62, 2.1, P), side="L", sub="接 VGND，P 管常通", steps=(3, 3))
s.label("下面的栅极", (at["decap_3"] + 0.75, 0.5, P), side="R", sub="接 VPWR，N 管常通", steps=(3, 3))
s.step("接上局部互连和金属 1", "六个单元的电源轨左右相接，从头到尾是一整条；填充单元存在，就是为了不让它断开")
sky.metal(s, sh, "li1", F, lift=L)
sky.metal(s, sh, "met1", F, lift=L)
Z = sky.STACK["met1"][2]
s.label("VPWR", (at["nand2_1"] + 0.6, 2.72, Z), side="L", steps=(4, 4))
s.label("VGND", (at["nand2_1"] + 0.6, 0.0, Z), side="L", steps=(4, 4))
s.label("输出 HI、LO", (at["conb_1"] + 0.95, 1.55, sky.STACK["li1"][2]), side="R", sub="隔着电阻接到两条轨", steps=(4, 4))
s.done()
