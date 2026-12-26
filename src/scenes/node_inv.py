"""SKY130 和 ASAP7 的反相器，同一把尺子。两个都是真实的版图：sky130_fd_sc_hd__inv_1 和 INVx1_ASAP7_75t_R，横竖同一个比例。
两种工艺不会做在同一片硅上，放在一起只为比大小；ASAP7 是预测工艺，没有工厂能制造它。绝缘层和栅极两侧的侧墙没有画。

SKY130 的高度见 _sky130.py。ASAP7 的平面图形取自 GDS；竖直方向，论文和手册里写明的只有：鳍高 32 nm、厚 6.5 nm，栅长 21 nm，
金属和通孔的高是宽的两倍（线宽 18 nm，所以第 1 层金属和它下面的孔各高 36 nm）。栅极顶、接触层的高度没有写成数，是从论文图 2 上按鳍高量出来的：
栅极顶 57，源漏接触 39 – 80，局部互连 80 – 108（接栅极的从 57 起），单位 nm，从隔离沟的表面量起。隔离沟的深度没有公布，和 SKY130 的画成一样。"""
# data: src/scenes/_sky130.py
# data: src/scenes/data/asap7_invx1/INVx1_ASAP7_75t_R.gds
import _sky130 as sky
from kit import Scene

s = Scene(azim=-33, elev=34, size=(1500, 1040))
NM = 0.001
FIN, THICK, GATE, SDT, LISD, V0, M1 = 32 * NM, 6.5 * NM, 57 * NM, (39 * NM, 80 * NM), (80 * NM, 108 * NM), (108 * NM, 144 * NM), (144 * NM, 180 * NM)
BASE = 0.55
CW, CH, COLS, ROWS = 0.162, 0.270, 8, 10               # ASAP7 单元的宽和高；铺几列几行。左下角那一个在原点
DX = 1.84                                              # SKY130 的反相器往右挪多远
F = (DX, -0.24, DX + 1.38, 2.96)
SLAB = (-0.30, -0.42, DX + 1.38 + 0.12, 3.08)
sh = {k: [[(x + DX, y) for x, y in p] for p in ps] for k, ps in sky.shapes(sky.load(), "sky130_fd_sc_hd__inv_1").items()}
g = sky.shapes(sky.load(sky.ROOT / "src/scenes/data/asap7_invx1/INVx1_ASAP7_75t_R.gds"), "INVx1_ASAP7_75t_R")
L = {"fin": 2, "gate": 7, "cut": 10, "act": 11, "lig": 16, "lisd": 17, "v0": 18, "m1": 19, "sdt": 88}


def rects(name):
    return sky.union(g[(L[name], 0)])


GATES = sky.minus(rects("gate"), rects("cut"))         # 栅极先印成长条，再用另一张掩膜切断
ACT = rects("act")
fins = [(27 * NM, (a[1] + a[3]) / 2, 135 * NM, a[1] < CH / 2) for a in rects("fin") if any(b[1] < (a[1] + a[3]) / 2 < b[3] for b in ACT)]     # 有源区以外的鳍切掉


def cell(col, row):
    """一个单元里的全部长方体：{材料: [...]}。单数行上下翻过来，和邻行共用电源线，和真的版图一样。"""
    def put(r, lo, hi):
        x0, y0, x1, y1 = r
        if row % 2:
            y0, y1 = CH - y1, CH - y0
        return (col * CW + x0, row * CH + y0, lo, col * CW + x1, row * CH + y1, hi)
    out = {k: [] for k in MAT}
    for x0, y, x1, n in fins:
        out["nfin" if n else "pfin"].append(put((x0, y - THICK / 2, x1, y + THICK / 2), 0, FIN))
    out["gate"] = [put(r, 0, GATE) for r in GATES]
    for r in rects("sdt"):
        out["nsd" if r[1] < CH / 2 else "psd"].append(put((r[0] + 4 * NM, r[1], r[2] - 4 * NM, r[3]), 0, SDT[0]))
        out["sdt"].append(put(r, *SDT))
    out["lisd"] = [put(r, *LISD) for r in rects("lisd")] + [put(r, GATE, LISD[1]) for r in rects("lig")]
    out["v0"] = [put(r, *V0) for r in rects("v0")]
    out["m1"] = [put(r, *M1) for r in rects("m1")]
    return out


MAT = {"nfin": "ndiff", "pfin": "pdiff", "gate": "poly", "nsd": "ndiff", "psd": "pdiff", "sdt": "licon", "lisd": "li1", "v0": "mcon", "m1": "met1"}
GROUP = {"fin": ("ASAP7 的鳍", 0), "sd": ("ASAP7 的源极和漏极", 0), "agate": ("ASAP7 的栅极", 0.12), "mol": ("ASAP7 的接触", 0.24), "am1": ("ASAP7 的第 1 层金属", 0.36)}
PART = {"nfin": "fin", "pfin": "fin", "gate": "agate", "nsd": "sd", "psd": "sd", "sdt": "mol", "lisd": "mol", "v0": "am1", "m1": "am1"}


def show(cells, parts, *, bevel=0.0, until=None):
    for p in parts:
        title, lift = GROUP[PART[p]]
        with s.group(PART[p], title, lift=lift):
            s.boxes(MAT[p], [b for c in cells for b in cell(*c)[p]], bevel=bevel, until=until)


s.step("同一把尺子", "右边是 SKY130 的反相器，左边角上那一小粒是 ASAP7 的，两个画的是同一个比例")
sky.silicon(s, sh, F, base=BASE)
sky.gate(s, sh, F, lift=0.5)
sky.metal(s, sh, "li1", F, lift=0.5)
sky.metal(s, sh, "met1", F, lift=0.5)
with s.group("sub", "硅片"):
    s.boxes("psub", [(a, b, -BASE, c, d, -sky.STI) for a, b, c, d in sky.minus([SLAB], [F])], bevel=0)
with s.group("sti", "隔离沟"):
    s.boxes("sti", [(a, b, -sky.STI, c, d, 0) for a, b, c, d in sky.minus([SLAB], [F])], bevel=0)
show([(0, 0)], MAT, until=2)
s.label("SKY130 的反相器", (DX + 1.38, 0.05, 1.25), side="R", sub="1.38 × 2.72 µm", steps=(1, 2))
s.label("ASAP7 的反相器", (0.03, 0.13, 0.17), side="L", sub="0.162 × 0.27 µm", steps=(1, 1))
s.step("同样大的地方", "SKY130 放一个反相器的地方，ASAP7 整整齐齐放得下 80 个")
show([(c, r) for r in range(ROWS) for c in range(COLS) if c or r], MAT, until=2)
s.label("ASAP7 的反相器", (0.03, 1.5, 0.17), side="L", sub="8 列 10 行，80 个", steps=(2, 2))

NEAR = ((-0.004, -0.012, 0.0), (CW + 0.004, CH + 0.012, 0.185))
B = 0.0007
s.step("凑近看：先有鳍", "放大了十来倍。六片鳍立在隔离沟上，每片厚 6.5 nm、高 32 nm：前面三片做 N 管，后面三片做 P 管", near=NEAR)
show([(0, 0)], ["nfin", "pfin"], bevel=B)
s.label("N 管的三片鳍", (50 * NM, 40.5 * NM, FIN), side="L", sub="每隔 27 nm 一片", steps=(3, 3))
s.label("P 管的三片鳍", (120 * NM, 229.5 * NM, FIN), side="R", steps=(3, 3))
s.step("栅极骑在鳍上", "从左、右、上三面贴住鳍。中间一条是真的，两旁是假栅极，只用来和邻居隔开", near=NEAR)
show([(0, 0)], ["gate"], bevel=B)
s.label("栅极", (81 * NM, 40 * NM, GATE), side="B", sub="长 21 nm，N 和 P 共用", steps=(4, 4))
s.label("假栅极", (27 * NM, 60 * NM, GATE), side="L", sub="中间切断", steps=(4, 4))
s.label("假栅极", (135 * NM, 200 * NM, GATE), side="R", steps=(4, 4))
s.step("源极、漏极和接触", "鳍露出来的几段长粗、连成一片，再压上两层金属的接触", near=NEAR)
show([(0, 0)], ["nsd", "psd", "sdt", "lisd"], bevel=B)
s.label("P 管的源极", (54 * NM, 162 * NM, 22 * NM), side="L", steps=(5, 5))
s.label("N 管的漏极", (108 * NM, 27 * NM, 22 * NM), side="B", steps=(5, 5))
s.label("接触", (108 * NM, 200 * NM, 108 * NM), side="R", sub="一整条，盖住三片鳍", steps=(5, 5))
s.label("接栅极", (72 * NM, 134 * NM, 108 * NM), side="L", steps=(5, 5))
s.step("第 1 层金属", "线宽 18 nm。前后两条是地和电源，中间两块是输入和输出", near=NEAR)
show([(0, 0)], ["v0"], bevel=B)
with s.group("am1", GROUP["am1"][0], lift=GROUP["am1"][1]):
    for pts, holes in sky.outline(rects("m1")):             # 描出外圈整片拉高，拐角处没有拼缝
        s.prism("met1", pts, *M1, holes=holes, bevel=B)
s.label("输入 A", (27 * NM, 150 * NM, 180 * NM), side="L", steps=(6, 6))
s.label("输出 Y", (135 * NM, 120 * NM, 180 * NM), side="R", steps=(6, 6))
s.label("地 VSS", (20 * NM, -9 * NM, 162 * NM), side="L", steps=(6, 6))
s.label("电源 VDD", (150 * NM, 270 * NM, 180 * NM), side="R", steps=(6, 6))
s.done()
