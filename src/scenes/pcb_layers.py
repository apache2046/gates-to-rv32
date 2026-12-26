"""四层板 core 中间的一块（28 × 17 mm，FPGA 的那一圈），一张一张拆开，再压回去。
每一层的图形来自送去工厂的 Gerber 和钻孔文件，由 pcb/basics 里的程序读出来；厚度来自同一套文件里的 .gbrjob（嘉立创的 JLC04161H-7628 叠层）。
夸大的地方：拆开以后，铜箔、阻焊、丝印画成 0.12 mm 厚（真的是 0.015 – 0.035），不然看不见边。压紧的一步全部是真的厚度。红色细线不是实物，标出同一个过孔在各层的位置。"""
# data: src/scenes/_pcb.py
# data: pcb/basics/bitmap.py
# data: pcb/basics/gerber.py
# data: pcb/basics/files.py
# data: pcb/flow/out/core/fab/core-F_Cu.gtl
# data: pcb/flow/out/core/fab/core-In1_Cu.g1
# data: pcb/flow/out/core/fab/core-In2_Cu.g2
# data: pcb/flow/out/core/fab/core-B_Cu.gbl
import _pcb as P
from kit import Scene

s = Scene(azim=-30, elev=31, size=(1100, 1420), margin=0.03, exposure=0.1)
X0, Y0, X1, Y1 = 13.0, 14.0, 41.0, 31.0
art = P.files.Files("core", 40)
TOL = 0.045


def sheet(function=None, holes=True, invert=False, least=0.05):
    """这一层在窗口里的多边形。没有给层名就是一张整的板材。"""
    b = art.layer(function) if function else art.blank().full()
    b = ~b if invert else b
    return P.trace(P.crop(art.drilled(b) if holes else b, X0, Y0, X1, Y1), TOL, X0, Y0, least)


L1, L2, L3, L4 = art.copper()
fr4 = sheet()
plain = [([(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)], [])]
thick = {q["Name"]: q["Thickness"] for q in art.stack if q.get("Thickness")}
SHEETS = [  # 编号，名字，材料，图形，真的厚度，拆开时离上一张多远
    ("silk", "丝印", "silk", sheet("Legend,Top", holes=False, least=0.02), 0.0152, 0.0),
    ("mask1", "正面阻焊", "oil", sheet("SolderMask,Top", holes=False, invert=True), thick["Top Solder Mask"], 0.4),
    ("cu1", "正面铜箔", "foil", sheet(L1), thick["F.Cu"], 7.0),
    ("pp1", "半固化片", "prepreg", fr4, thick["F.Cu/In1.Cu"], 2.6),
    ("cu2", "地平面", "foil", sheet(L2), thick["In1.Cu"], 7.0),
    ("core", "芯板", "laminate", fr4, thick["In1.Cu/In2.Cu"], 2.6),
    ("cu3", "电源平面", "foil", sheet(L3), thick["In2.Cu"], 7.0),
    ("pp2", "半固化片", "prepreg", fr4, thick["In2.Cu/B.Cu"], 2.6),
    ("cu4", "背面铜箔", "foil", sheet(L4), thick["B.Cu"], 7.0),
    ("mask2", "背面阻焊", "oil", sheet("SolderMask,Bot", holes=False, invert=True), thick["Bottom Solder Mask"], 1.6),
]
VIA = (25.3, 15.4)                                                     # 一个接地的过孔，在窗口靠前的地方
assert any(abs(x - VIA[0]) + abs(y - VIA[1]) < 0.01 for x, y, _ in art.holes)
total, high = sum(q[4] for q in SHEETS), sum(q[5] for q in SHEETS)

s.step("拆开：十张片", "四张铜箔，三张绝缘板，两层绿油，一层白字。铜箔和绝缘板上的孔，上下一个个对齐")
z, at = high / 2, {}
for gid, title, mat, polys, real, gap in SHEETS:
    z -= gap
    with s.group(gid, title):
        P.plate(s, mat, polys, z - max(real, 0.12), z, sides=3.0, until=1)
    at[gid] = z
s.tube("red", [(*VIA, at["cu1"] + 1.7), (*VIA, at["cu4"] - 0.5)], 0.08, until=1, sides=2, smooth=False)
F, R = Y0 + 1.0, X1 - 1.0
s.label("丝印", (X0 + 4.6, 20.9, at["silk"]), side="L", sub="白色的字和线", steps=(1, 1))
s.label("阻焊", (X1 - 0.6, 24.0, at["mask1"]), side="R", sub="绿油，焊盘处开窗", steps=(1, 1))
s.label("正面铜箔", (R, F + 1, at["cu1"]), side="R", sub="走线和焊盘", steps=(1, 1))
s.label("半固化片", (X0 + 0.6, F, at["pp1"]), side="L", sub="0.21 mm", steps=(1, 1))
s.label("地平面", (R, F, at["cu2"]), side="R", sub="第 2 层铜，整片", steps=(1, 1))
s.label("芯板", (X0 + 0.6, F, at["core"]), side="L", sub="1.065 mm", steps=(1, 1))
s.label("电源平面", (R, F, at["cu3"]), side="R", sub="第 3 层铜", steps=(1, 1))
s.label("背面铜箔", (R, F, at["cu4"]), side="R", sub="第 4 层铜", steps=(1, 1))
s.label("同一个过孔", (*VIA, at["cu1"] + 0.9), side="L", sub="红线穿过它的四层", steps=(1, 1))

s.step("压紧：1.6 毫米", "十张片压回去，一共 1.6 毫米厚，铜只占百分之六。从外面只看得见最上面几样")
z = at["mask2"] - 0.12 + total                                         # 放在地上，和拆开时最下面一张一样低
top = z
for gid, title, mat, polys, real, _ in SHEETS:                         # 里面的几层只露出侧边，画成整片
    with s.group(gid, title):
        P.plate(s, mat, polys if gid in ("silk", "mask1", "cu1") else plain, z - real, z, sides=3.0)
    if gid == "cu1":
        with s.group("gold", "焊盘上的金"):
            P.plate(s, "enig", P.trace(P.crop(art.layer("SolderMask,Top") & art.layer(L1), X0, Y0, X1, Y1), TOL, X0, Y0, 0.05), z, z + 0.002, sides=99)
    z -= real
s.label("焊盘", (24.0, 23.0, top - 0.03), side="R", sub="露出来的铜，镀了金", steps=(2, 2))
s.label("侧面", (X0 + 9.0, Y0, top - total / 2), side="L", sub="四条铜线细得看不见", steps=(2, 2))
s.done()
