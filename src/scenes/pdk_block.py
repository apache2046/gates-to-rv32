"""第一颗处理器的一小块，7 × 5.4 微米，一层一层放上去。图形取自做完的 GDS（asic/gds/build/rv32），高度取自 PDK，长宽高同一个比例。绝缘层没有画。
这一块是用程序在版图中间找的：四层信号线都有。第 5 层在这里没有图形。"""
# data: src/scenes/_sky130.py asic/gds/designs/rv32/config.yaml
from kit import Scene

import _sky130 as sky

F = (170.0, 236.0, 177.0, 241.44)
gds = next((sky.ROOT / "asic/gds/build/rv32/run/final/gds").glob("*.gds"))
sh = sky.shapes(sky.load(gds), "rv32_top", F)
s = Scene(azim=-35, elev=33, margin=0.06)
Z = sky.STACK
s.step("硅和多晶硅", "有源区的层号是 65/20 和 65/44，多晶硅是 66/20。红线压过有源区的地方就是一只晶体管。")
sky.silicon(s, sh, F, base=0.6)
sky.gate(s, sh, F, lift=0.5)
s.step("局部互连", "接触孔 66/44，局部互连 67/20。单元里面的线到这里为止。")
sky.metal(s, sh, "li1", F, lift=0.8)
s.step("第 1 层金属", "孔 67/44，金属 68/20。横着的宽条是电源和地的轨道，细的是信号线。")
sky.metal(s, sh, "met1", F, lift=1.1)
s.step("第 2 层金属", "孔 68/44，金属 69/20。这一层竖着走。")
sky.metal(s, sh, "met2", F, lift=1.5)
s.step("第 3、第 4 层金属", "金属 70/20 和 71/20，比下面两层厚一倍多，也宽一倍多。")
sky.metal(s, sh, "met3", F, lift=2.0)
sky.metal(s, sh, "met4", F, lift=2.6)
s.label("多晶硅", (170.25, 236.2, 0.18), sub="66/20", side="L", steps=(1, 1))
s.label("局部互连", (170.0, 238.5, Z["li1"][2]), sub="67/20", side="L", steps=(2, 2))
s.label("第 1 层", (177.0, 238.0, Z["met1"][2]), sub="68/20", side="R", steps=(3, 3))
s.label("第 2 层", (177.0, 239.0, Z["met2"][2]), sub="69/20", side="R", steps=(4, 4))
s.label("第 3 层", (170.7, 236.15, Z["met3"][2]), sub="70/20", side="L", steps=(5, 5))
s.label("第 4 层", (175.9, 236.6, Z["met4"][2]), sub="71/20，宽的是电源条", side="R", steps=(5, 5))
s.done()
