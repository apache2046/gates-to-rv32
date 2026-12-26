"""一摞存储器的一个角，切开看：16 层，左边用微凸点，右边用混合键合。单位 µm，横竖同一个比例。尺寸的出处：
逻辑裸片 100、每层 30、微凸点的缝 13、混合键合的连接层 1.3、上限 775：asic/advpkg/data/inputs.csv（来源写在那里；逻辑裸片的厚度是假设）。真的 16 层产品每层更薄，这里照输入表画，所以左边超高 13 µm。
硅通孔直径 5、间距 40：直径取 Semiconductor Engineering 给的 2 – 5 µm 的上端，间距按微凸点常见的 40 µm；通孔只画了切开的那一面和旁边一排。微凸点直径 20 是假设。
# data: asic/advpkg/data/inputs.csv
"""
from kit import Scene

s = Scene(azim=-30, elev=20, size=(1300, 1180), margin=0.05)
BASE, DIE, BUMP, HYB, LIMIT, N = 100.0, 30.0, 13.0, 1.3, 775.0, 16
W, D, PITCH = 300.0, 200.0, 40.0                        # 画出来的一角：宽、深
GAP = 130.0


def tower(gid, x0, joint, first, title):
    """一摞：逻辑裸片在底下，一层一层往上。切开的那一面是 y = 0，刚好从一排通孔的正中间切过去。"""
    xs = [x0 + 30 + PITCH * k for k in range(7)]
    with s.group(gid + "_base", "逻辑裸片"):
        s.box("die", (x0, 0, 0), (x0 + W, D, BASE), bevel=0, tint="#6a5f8f")
    z = BASE
    dies, vias, bumps, glue = [], [], [], []
    for k in range(N):
        lo = z + joint
        top = lo + DIE if k < N - 1 or lo + DIE > LIMIT else LIMIT                 # 最上面那颗补满高度
        dies.append((x0, 0, lo, x0 + W, D, top))
        glue.append((x0, 0.6, z, x0 + W, D - 0.6, lo))
        if k < N - 1:
            vias += [(x - 2.5, -0.5, lo, x + 2.5, 2.5, top) for x in xs]
        if joint > 5:
            bumps += [(x, z, lo) for x in xs]
        else:
            vias += [(x - 2.5, -0.5, z, x + 2.5, 2.5, lo) for x in xs]
        z = top
    vias += [(x - 2.5, -0.5, 0, x + 2.5, 2.5, BASE) for x in xs]
    with s.group(gid + "_dram", title):
        s.boxes("die", dies, bevel=0, tint="#5b6b80")
        s.boxes("copper", vias, bevel=0)
    with s.group(gid + "_joint", "连接层"):
        s.boxes("underfill" if joint > 5 else "oxide", glue, bevel=0, alpha=1.0, tint="#c9d2dc" if joint > 5 else "#e8f1f8")
        for x, a, b in bumps:
            s.cyl("solder", (x, 0.0), 10, a, b, segments=14, bevel=0)
    return z


s.step("用微凸点：超高了", "16 层，每层 30 µm，层间 13 µm，加上底下的逻辑裸片一共 788 µm")
a = tower("bump", 0, BUMP, 1, "存储裸片，微凸点")
with s.group("limit", "高度上限"):
    s.box("heat", (-40, -40, LIMIT - 0.7), (W + 40, D + 40, LIMIT + 0.7), bevel=0, alpha=0.32, until=1)
s.label("上限 775 µm", (W + 40, D / 2, LIMIT), side="R", steps=(1, 1))
s.label("超出 13 µm", (0, 100, a), side="L", steps=(1, 1))
s.label("第 16 层", (0, 60, a - 15), side="L", steps=(1, 1))
s.label("微凸点和填充胶", (W, 100, BASE + 10 * 43 + 6), side="R", sub="每层 13 µm", steps=(1, 1))
s.label("硅通孔", (30 + PITCH, -0.5, BASE + 5 * 43 + 28), side="L", sub="直径 5 µm 的铜", steps=(1, 1))
s.label("逻辑裸片", (0, 60, 50), side="L", sub="和外面通信的一颗", steps=(1, 1))
s.dim("788 µm", (W, 0, 0), (W, 0, a), off=18, steps=(1, 1))
s.step("用混合键合：还有富余", "右边这一摞，连接层只有 1.3 µm。同样 16 层只要 601 µm，最上面那颗不用磨薄，正好补满 775")
b = tower("hyb", W + GAP, HYB, 2, "存储裸片，混合键合")
with s.group("limit", "高度上限"):
    s.box("heat", (-40, -40, LIMIT - 0.7), (2 * W + GAP + 40, D + 40, LIMIT + 0.7), bevel=0, alpha=0.32)
x1 = W + GAP
s.label("上限 775 µm", (x1 + W + 40, D / 2, LIMIT), side="R", steps=(2, 2))
s.label("补厚的一颗", (x1 + W, 100, 690), side="R", sub="多出 174 µm 的硅", steps=(2, 2))
s.label("混合键合", (x1 + W, 100, BASE + 12 * 31.3 + 0.6), side="R", sub="每层 1.3 µm", steps=(2, 2))
s.dim("788", (0, 0, 0), (0, 0, a), off=-16, steps=(2, 2))
s.dim("601", (x1 + W, 0, 0), (x1 + W, 0, BASE + N * (DIE + HYB)), off=16, steps=(2, 2))
s.step("凑近看两种连接", "放大四倍。左边是一颗颗焊料，中间填着胶；右边铜接铜、氧化物接氧化物，几乎看不出缝", near=((W - 75, 0, BASE + 85), (x1 + 75, 20, BASE + 175)))
s.label("微凸点", (30 + PITCH * 6 + 9, 0, BASE + 3 * 43 + 6), side="L", sub="直径 20 µm", steps=(3, 3))
s.label("填充胶", (W - 14, 0.6, BASE + 2 * 43 + 6), side="L", steps=(3, 3))
s.label("通孔直接相连", (x1 + 30 + 2, -0.5, BASE + 4 * 31.3 + 1), side="R", steps=(3, 3))
s.done()
