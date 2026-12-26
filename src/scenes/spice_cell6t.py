"""一个真实的六管 SRAM 位元，一层一层搭起来。版图是 SkyWater 公开的 sram_sp_cell_opt1（正文里仿真的就是它的网表），高度取自工艺文档（见 _sky130.py），横竖同一个比例。
绝缘层没有画；第 2 层金属（把地和电源横着接通）也没有画。节点的名字和网表对过：BL 经后面那只传输管接 Q，BR 经前面那只接 Q_bar。"""
# data: src/scenes/_sky130.py
# data: src/scenes/data/sram_sp_cell_opt1/sky130_fd_bd_sram__sram_sp_cell_opt1.gds
import _sky130 as sky
from kit import Scene

s = Scene(azim=-30, elev=42, size=(1500, 1100))
sh = sky.shapes(sky.load(sky.ROOT / "src/scenes/data/sram_sp_cell_opt1/sky130_fd_bd_sram__sram_sp_cell_opt1.gds"), "sky130_fd_bd_sram__sram_sp_cell_opt1")
F = (0.0, 0.0, 1.2, 1.58)
L, B = 0.55, 0.6
P = sky.STACK["poly"][2]
a = s.step("两条有源区", "左边一条做 N 管；右边一条在 N 阱里，做 P 管")
sky.silicon(s, sh, F, base=B, doped=False, until=a)
s.dim("1.20 µm", (0, 0, -B), (1.2, 0, -B), off=16)
s.dim("1.58 µm", (0, 1.58, -B), (0, 0, -B), off=16)
s.label("有源区", (0.26, 0.95, 0.0), side="L", sub="以后是四只 N 管", steps=(1, 1))
s.label("有源区", (0.94, 0.95, 0.0), side="R", sub="以后是两只 P 管", steps=(1, 1))
s.label("隔离沟", (0.6, 0.5, 0.0), side="R", sub="氧化硅", steps=(1, 1))
s.label("N 阱", (1.0, 0, -0.45), side="R", steps=(1, 1))
b = s.step("四条多晶硅，六只管子", "红线每压过一次有源区，就是一只管子；前后两条是同一根字线")
sky.silicon(s, sh, F, base=B)
sky.gate(s, sh, F, lift=L)
for y, name, sub in ((1.385, "传输管", "宽 0.14 µm"), (0.985, "下拉管", "宽 0.21 µm"), (0.595, "下拉管", "宽 0.21 µm"), (0.195, "传输管", "宽 0.14 µm")):
    s.label(name, (0.26, y, P), side="L", sub=sub, steps=(2, 2))
for y in (0.985, 0.595):
    s.label("上拉管", (0.94, y, P), side="R", sub="宽 0.14 µm", steps=(2, 2))
s.label("字线 wl", (1.12, 0.195, P), side="R", sub="管着两只传输管", steps=(2, 2))
c = s.step("两片局部互连，咬成一个环", "每一片接着一对管子的漏极，又伸过去接另一对管子的栅极：两个反相器首尾相接")
sky.metal(s, sh, "li1", F, lift=L)
Z = sky.STACK["li1"][2]
s.label("节点 q", (0.92, 1.0, Z), side="R", sub="后面一对的漏极", steps=(3, 3))
s.label("节点 qb", (0.28, 0.6, Z), side="L", sub="前面一对的漏极", steps=(3, 3))
s.label("接触孔", (0.26, 0.0, 0.4), side="R", sub="只有一半，另一半在隔壁", steps=(3, 3))
d = s.step("第 1 层金属", "中间两条是位线，一直通到整列位元的尽头；两边是地和电源，和隔壁各分一半")
sky.metal(s, sh, "met1", F, lift=L)
Z = sky.STACK["met1"][2]
s.label("位线 bl", (0.42, 0.6, Z), side="L", steps=(4, 4))
s.label("位线 blb", (0.78, 0.45, Z), side="R", steps=(4, 4))
s.label("地", (0.035, 0.9, Z), side="L", steps=(4, 4))
s.label("电源", (1.165, 0.9, Z), side="R", steps=(4, 4))
s.done()
