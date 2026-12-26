"""工艺库里真实的反相器 sky130_fd_sc_hd__inv_1，一层一层搭起来：平面图形取自 GDS，高度取自工艺文档（见 _sky130.py），横竖同一个比例。绝缘层没有画。"""
# data: src/scenes/_sky130.py
import _sky130 as sky
from kit import Scene

s = Scene(azim=58, elev=32, size=(1500, 1000))         # 绕到输出那一侧看：长边朝着读者，两只管子一左一右，输出在最前面
sh = sky.shapes(sky.load(), "sky130_fd_sc_hd__inv_1")
F = (0.0, -0.24, 1.38, 2.96)                            # 左右是单元的边，上下到电源轨的外沿
L = 0.75
a = s.step("留出两块有源区", "硅片的一半做成 N 阱；要放晶体管的两块留着，其余挖成浅沟、填上氧化物")
sky.silicon(s, sh, F, base=0.75, doped=False, until=a)
s.label("有源区", (0.75, 0.5, 0.0), side="L", sub="以后是 N 管", steps=(1, 1))
s.label("有源区", (0.85, 2.15, 0.0), side="R", sub="以后是 P 管", steps=(1, 1))
s.label("隔离沟", (1.38, 2.55, -0.16), side="R", sub="氧化硅", steps=(1, 1))
s.label("P 型硅片", (1.38, 0.3, -0.55), side="L", steps=(1, 4))
s.label("N 阱", (1.38, 2.3, -0.55), side="R", steps=(1, 4))
b = s.step("一条多晶硅，两只晶体管", "红线压过两块有源区，再往它两边打进杂质：左边一只 N 管，右边一只 P 管")
sky.silicon(s, sh, F, base=0.75)
sky.gate(s, sh, F, lift=L)
s.label("栅极", (0.72, 2.56, 0.184), side="R", sub="两只管子共用", steps=(2, 2))
s.label("N 管", (0.9, 0.56, 0.0), side="L", sub="源极、漏极是 N 型硅", steps=(2, 2))
s.label("P 管", (0.9, 1.98, 0.0), side="R", sub="源极、漏极是 P 型硅", steps=(2, 2))
c = s.step("接触孔和局部互连", "柱子把硅和多晶硅接上来，紫色的薄线是单元里面的连线")
sky.metal(s, sh, "li1", F, lift=L)
s.label("输出 Y", (1.0, 1.2, 0.71), side="R", sub="两只管子的漏极接在一起", steps=(3, 4))
s.label("输入 A", (0.48, 1.2, 0.71), side="L", sub="接到栅极", steps=(3, 4))
s.label("接触孔", (0.97, 0.4, 0.3), side="L", sub="通到硅的柱子", steps=(3, 3))
d = s.step("第 1 层金属", "两条粗线是地和电源，和左右邻居的单元一碰就连成一条")
sky.metal(s, sh, "met1", F, lift=L)
s.label("地 VGND", (1.38, 0.0, 1.25), side="L", steps=(4, 4))
s.label("电源 VPWR", (1.38, 2.72, 1.25), side="R", steps=(4, 4))
s.done()
