"""带隙基准的核心，横竖同一个比例：九只 PNP 排成 3 × 3（中间一只是左边的支路，外面八只并联），旁边是电阻 R1 和一个普通的反相器。
PNP 的平面图形取自 PDK 的 sky130_fd_pr.gds（6.7 µm 见方，发射极 3.4 µm 见方），反相器是标准单元库里的 inv_1；深度取自工艺文档（见 _sky130.py）。
R1 是模型 res_high_po 的尺寸：宽 1 µm，长 32 µm，两头各多 1.04 µm 接线。排法是这本书摆的，不是哪颗真芯片的版图；接触孔、金属和绝缘层没有画。"""
# data: src/scenes/_sky130.py
import _sky130 as sky
from kit import Scene

s = Scene(azim=-28, elev=38, size=(1500, 1000))
A = 6.7                                                  # 一只 PNP 占的边长，µm
FRAME = (-8.0, -1.0, 28.5, 24.2)
pnp = sky.shapes(sky.load(sky.PDK / "libs.ref/sky130_fd_pr/gds/sky130_fd_pr.gds"), "sky130_fd_pr__rf_pnp_05v5_W3p40L3p40")
inv = sky.shapes(sky.load(), "sky130_fd_sc_hd__inv_1")
INV = (24.0, 1.0)                                        # 反相器摆在哪里
R1 = (-6.0, 22.0, -6.0 + 34.08, 23.0)


def moved(sh: dict, dx: float, dy: float, keys) -> dict:
    return {k: [[(x + dx, y + dy) for x, y in p] for p in sh.get(k, [])] for k in keys}


all_: dict = {}
for part in [moved(pnp, c * A, r * A, (sky.NWELL, sky.DIFF, sky.TAP)) for r in range(3) for c in range(3)] + [moved(inv, *INV, (sky.NWELL, sky.DIFF, sky.TAP, sky.STACK["poly"][0]))]:
    for k, v in part.items():
        all_.setdefault(k, []).extend(v)
x0, y0, x1, y1 = R1
all_[sky.STACK["poly"][0]].append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])

X0, Y0, X1, Y1 = FRAME                                   # 右前角的那一只剖掉前一半：硅片分成三块来搭，空出那个缺口
PARTS = ((X0, Y0, 2 * A, A / 2), (3 * A, Y0, X1, A / 2), (X0, A / 2, X1, Y1))
s.step("九只 PNP、一个电阻、一个反相器", "都按真实大小。PNP 每只 6.7 µm 见方；反相器放在旁边，几乎看不见")
for part in PARTS:
    sky.silicon(s, all_, part, base=2.4)
sky.gate(s, all_, FRAME, lift=3.0, bevel=0.03)
top = sky.STACK["poly"][2]
s.label("中间一只", (1.5 * A, 1.5 * A, 0), side="L", sub="左边的支路", steps=(1, 1))
s.label("外面八只", (0.5 * A, 1.5 * A, 0), side="L", sub="并联成右边的支路", steps=(1, 1))
s.label("电阻 R1", (4.0, 22.5, top), side="L", sub="1 µm 宽，32 µm 长", steps=(1, 1))
s.label("一个反相器", (INV[0] + 0.7, INV[1] + 1.3, top), side="R", sub="1.38 × 2.72 µm", steps=(1, 1))
s.dim("20.1 µm", (0, -1.0, -2.4), (3 * A, -1.0, -2.4), off=18)
s.step("剖开一只 PNP", "电流从上往下走：发射极、N 阱、硅片。集电极就是整块硅片，所以它只能接地",
       near=((2 * A, A / 2 - 0.6, -2.4), (3 * A, A, 0.1)))
cx = 2.5 * A
s.label("发射极", (cx + 0.6, A / 2 + 0.7, 0), side="R", sub="P 型，3.4 µm 见方", steps=(2, 2))
s.label("基极", (cx - 0.4, A / 2, -0.7), side="L", sub="N 阱，1.1 µm 深", steps=(2, 2))
s.label("集电极", (cx - 0.6, A / 2, -1.8), side="L", sub="P 型硅片", steps=(2, 2))
s.label("基极的接线", (2 * A + 5.57, A / 2 + 0.8, 0), side="R", sub="N 型的一圈", steps=(2, 2))
s.label("集电极的接线", (2 * A + 6.3, A / 2 + 1.6, 0), side="R", sub="P 型的一圈", steps=(2, 2))
s.done()
