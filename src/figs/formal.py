"""形式验证（formal）一章的手绘图。"""
from figlib import Fig
from reg import fig


def _circle(f, x, y, r, cls, extra=""):
    f.raw(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" class="{cls}" {extra}/>')


def _path(f, d, cls, extra=""):
    f.raw(f'<path d="{d}" class="{cls}" {extra}/>')


@fig("formal_idea")
def idea():
    f = Fig(840, 318)
    deep, dy = 4, 48

    def tree(x0, w, y0, node, edge):
        """node(层, 编号)、edge(层, 编号) 返回角色；边的编号是它下面那个节点的编号"""
        def at(lv, i):
            return x0 + w * (i + 0.5) / 2 ** lv, y0 + lv * dy
        for lv in range(1, deep + 1):
            for i in range(2 ** lv):
                (x1, y1), (x2, y2) = at(lv - 1, i // 2), at(lv, i)
                role = edge(lv, i)
                f.line(x1, y1, x2, y2, role=role, width=2.8 if role else 1.1, cls="" if role else "s-dim")
        for lv in range(deep + 1):
            for i in range(2 ** lv):
                x, y = at(lv, i)
                role = node(lv, i)
                _circle(f, x, y, 6.5 if lv < 4 else 6, f"f-{role}", 'stroke-width="1.6"')
        return at
    bug = 11
    bugway = {(lv, bug >> (deep - lv)) for lv in range(deep + 1)}
    walks = [2, 6, 13]
    seen = {(lv, w >> (deep - lv)) for w in walks for lv in range(deep + 1)}
    for x, head, sub in ((14, "随机仿真", "一次运行走一条路，走过的才算查过"), (434, "形式验证", "一层一层，所有的路一起查")):
        f.rect(x, 6, 392, 304, "f-paper", 12)
        f.text(x + 196, 28, head, 14.5, "f-ink", weight=700)
        f.text(x + 196, 49, sub, 12.3, "f-ink2")
    a = tree(28, 364, 76, lambda lv, i: "hot" if (lv, i) == (4, bug) else "data" if (lv, i) in seen else "io", lambda lv, i: "data" if (lv, i) in seen else None)
    b = tree(448, 364, 76, lambda lv, i: "hot" if (lv, i) in bugway else "mem", lambda lv, i: "hot" if (lv, i) in bugway else "mem")
    for at, x in ((a, 28), (b, 448)):
        bx, by = at(4, bug)
        f.text(bx, by + 22, "错误在这里", 12, "t-hot", weight=700)
    f.text(196, 74, "复位", 12, "f-ink2", anchor="end", weight=650)
    f.text(616, 74, "复位", 12, "f-ink2", anchor="end", weight=650)
    f.text(120, 296, "三次随机都没有碰到", 12.3, "t-data", weight=650)
    f.text(560, 296, "找到就给出最短的那条路", 12.3, "t-hot", weight=650)
    return f


@fig("formal_unroll")
def unroll():
    f = Fig(840, 262)
    xs = [14, 236, 458, 680]
    for k, x in enumerate(xs):
        role = "seq"
        f.box(x, 92, 74, 58, f"s{k}", "复位之后" if k == 0 else f"第 {k} 步", role=role, mono=True, size=16)
        if k < 3:
            f.wire((x + 74, 121), "h", x + 102)
            f.box(x + 104, 84, 90, 74, "电路", f"第 {k + 1} 份", role="comb")
            f.wire((x + 194, 121), "h", xs[k + 1] - 2)
            f.box(x + 104, 12, 90, 38, f"输入 i{k}", role="gold", dash=True, size=13)
            f.wire((x + 149, 50), "v", 82, role="gold", width=1.8)
        if k:
            f.wire((x + 37, 150), "v", 176, role="mem", width=1.8)
            f.box(x - 8, 178, 90, 34, "断言成立？", role="mem", size=12.5)
    f.text(798, 121, "……", 14, "f-ink2")
    f.text(420, 240, "求解器只回答一个问题：有没有一组 i0、i1、i2，能让三个断言里的某一个不成立？", 13.5, "f-ink", weight=700)
    return f


@fig("formal_flow")
def flow():
    f = Fig(840, 214)
    f.box(14, 30, 128, 44, "设计", "fifo.sv", role="comb", size=13.5)
    f.box(14, 86, 128, 44, "断言和假设", "fifo_fv.sv", role="mem", size=13.5)
    f.box(214, 48, 126, 64, "Yosys", "把电路变成式子", role="io", size=15)
    f.box(412, 48, 126, 64, "求解器", "yices、abc ……", role="ctl", size=15)
    f.wire((142, 52), "h", 180, "v", 72, "h", 212)
    f.wire((142, 108), "h", 180, "v", 88, "h", 212)
    f.wire((340, 80), "h", 410)
    f.box(622, 14, 204, 58, "找到了一组输入", "FAIL，附上反例的波形", role="hot", size=13.5)
    f.box(622, 90, 204, 58, "一组也没有", "PASS", role="mem", size=13.5)
    f.wire((538, 72), "h", 580, "v", 43, "h", 620, role="hot", width=2)
    f.wire((538, 90), "h", 580, "v", 119, "h", 620, role="mem", width=2)
    f.group(196, 26, 360, 104, "", role="io")
    f.text(376, 152, "sby 指挥这一段：读 .sby 文件，依次运行，收集结论", 12.5, "f-ink2")
    f.wire((826, 43), "h", 834, "v", 200, "h", 78, "v", 133, role="hot", width=1.6, dash=True)
    f.text(456, 186, "照着反例去改：是设计错了，还是断言、假设写错了？", 12.5, "t-hot", weight=650)
    return f


@fig("formal_space")
def space():
    f = Fig(840, 372)
    for x, head in ((8, "有界检查：从复位出发，走 k 步"), (430, "归纳：从任何一个守规矩的状态出发，走一步")):
        f.text(x + 201, 16, head, 13.5, "f-ink", weight=700)
        f.rect(x, 34, 402, 286, "f-io", 14, 'stroke-width="1.4"')
        f.text(x + 14, 306, "编码得出来的全部状态", 12, "f-ink2", anchor="start")
        _path(f, f"M{x + 40},180 C{x + 34},84 {x + 122},50 {x + 206},56 C{x + 312},62 {x + 368},112 {x + 364},186 C{x + 360},262 {x + 270},290 {x + 178},284 C{x + 96},280 {x + 44},252 {x + 40},180 Z",
              "f-mem", 'stroke-width="1.8"')
        f.text(x + 206, 268, "断言成立的状态", 12.5, "t-mem", weight=700)
        _path(f, f"M{x + 66},168 C{x + 66},112 {x + 122},92 {x + 168},98 C{x + 222},104 {x + 246},138 {x + 240},176 C{x + 234},222 {x + 178},238 {x + 132},230 C{x + 88},222 {x + 66},204 {x + 66},168 Z",
              "f-comb", 'stroke-width="1.8"')
        f.text(x + 152, 214, "从复位到得了的", 12.5, "t-comb", weight=700)
    # 左：一圈一圈往外
    cx, cy = 150, 158
    for r, w in ((16, 1.6), (32, 1.6), (48, 1.6)):
        _circle(f, cx, cy, r, "b-none s-comb", f'stroke-width="{w}" stroke-dasharray="4 3"')
    f.dot(cx, cy, "seq", 6)
    f.text(104, 84, "复位", 12, "t-seq", weight=700)
    f.wire((110, 94), "to", cx - 5, cy - 7, role="seq", width=1.5, radius=0)
    f.text(cx + 72, cy, "k 步", 12, "t-comb", weight=700)
    f.text(209, 338, "圈外的蓝色区域没有查过：第 k + 1 步才出的错，它看不到", 12.3, "f-ink2")
    # 右：求解器从绿区里的一个到不了的状态起步
    x = 430
    f.dot(x + 150, 158, "seq", 6)
    for (x1, y1), (x2, y2) in (((x + 150, 158), (x + 190, 136)), ((x + 190, 136), (x + 212, 170))):
        f.wire((x1, y1), "to", x2 - 3, y2, role="comb", width=1.7, radius=0)
        f.dot(x2, y2, "comb", 4.5)
    pts = [(x + 292, 196), (x + 318, 164), (x + 338, 128), (x + 384, 96)]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        f.wire((x1, y1), "to", x2 - 4, y2 + 5, role="hot", width=2.1, radius=0)
    for px, py in pts[:-1]:
        f.dot(px, py, "gold", 6)
    f.dot(*pts[-1], "hot", 7)
    f.text(x + 300, 222, "求解器选的起点", 12, "t-gold", weight=700)
    f.text(x + 372, 74, "违反", 12.5, "t-hot", weight=700)
    f.text(x + 201, 338, "绿色里、蓝色外的状态，真实的电路永远到不了，可是求解器不知道", 12.3, "f-ink2")
    f.text(420, 362, "不变式的作用：把绿色收紧，直到从里面怎么走都走不出去", 13, "f-ink", weight=700)
    return f


@fig("formal_induct")
def induct():
    f = Fig(840, 226)

    def ok(x, y, s, role="mem"):
        _circle(f, x, y, 19, f"f-{role}", 'stroke-width="1.8"')
        f.text(x, y, s, 15, f"t-{role}", weight=700)
    f.text(14, 52, "起步", 15, "f-ink", anchor="start", weight=700)
    f.text(14, 74, "就是有界检查", 12, "f-ink2", anchor="start")
    f.pill(150, 60, "复位", role="seq")
    f.wire((172, 60), "h", 200)
    for i in range(4):
        ok(222 + i * 62, 60, "✓")
        if i < 3:
            f.wire((242 + i * 62, 60), "h", 262 + i * 62)
    f.text(478, 60, "前 k 步都没有违反", 13, "f-ink", anchor="start", weight=600)
    f.line(14, 108, 676, 108, cls="s-dim", width=1)
    f.text(14, 152, "递推", 15, "f-ink", anchor="start", weight=700)
    f.text(14, 174, "从哪里来的都行", 12, "f-ink2", anchor="start")
    f.pill(150, 160, "任意", role="gold")
    f.wire((172, 160), "h", 200, role="gold")
    for i in range(4):
        ok(222 + i * 62, 160, "✓")
        f.wire((242 + i * 62, 160), "h", 262 + i * 62)
    ok(470, 160, "？", "hot")
    f.brace(204, 427, 190, "连着 k 步都没有违反", up=False, role="mem", size=12)
    f.text(504, 160, "下一步一定也没有违反吗？", 13, "f-ink", anchor="start", weight=600)
    f.box(700, 30, 126, 160, "", role="mem")
    f.text(763, 76, "两件事都成立", 13, "f-ink", weight=700)
    f.text(763, 106, "→", 18, "t-mem", weight=700)
    f.text(763, 136, "永远成立", 15, "t-mem", weight=700)
    return f


@fig("formal_track")
def track():
    f = Fig(840, 272)
    snaps = [("写进来的那一刻，求解器说：盯住它", [("a", "io"), ("b", "io"), ("c", "gold"), ("", None)], 2, "ahead = 2", "picked = c"),
             ("队首走了一个，后面又来了一个", [("b", "io"), ("c", "gold"), ("d", "io"), ("", None)], 1, "ahead = 1", "数字减一"),
             ("前面的都走了，轮到它", [("c", "gold"), ("d", "io"), ("", None), ("", None)], 0, "ahead = 0", "这时必须 out_data == picked")]
    for k, (head, cells, pos, l1, l2) in enumerate(snaps):
        x = 14 + k * 278
        f.rect(x, 8, 262, 222, "f-paper", 12)
        f.text(x + 131, 28, head, 12.6, "f-ink", weight=700)
        for i, (c, role) in enumerate(cells):
            cx = x + 57 + i * 38
            f.rect(cx, 88, 36, 40, f"f-{role}" if role else "f-paper", 5, 'stroke-width="1.5"' + ('' if role else ' stroke-dasharray="4 3"'))
            f.text(cx + 18, 108, c, 16, "f-ink", weight=700, mono=True)
        f.text(x + 30, 108, "出", 12, "f-ink2", weight=650)
        f.wire((x + 55, 108), "h", x + 40, width=1.6)
        f.text(x + 234, 108, "进", 12, "f-ink2", weight=650)
        f.wire((x + 224, 108), "h", x + 211, width=1.6)
        tx = x + 57 + pos * 38 + 18
        f.wire((tx, 66), "v", 85, role="gold", width=2)
        f.text(tx, 57, "盯着的", 11.5, "t-gold", weight=700)
        if pos:
            f.brace(x + 58, x + 58 + pos * 38 - 4, 132, "它前面的", up=False, role="io", size=11.5)
        f.text(x + 131, 182, l1, 14.5, "t-gold", weight=700, mono=True)
        f.text(x + 131, 208, l2, 12.5, "t-hot" if k == 2 else "f-ink2", weight=700 if k == 2 else None)
    f.text(420, 252, "盯哪一个由求解器挑。它挑哪个都对，就是每一个都对", 13.5, "f-ink", weight=700)
    return f


@fig("formal_over")
def over():
    f = Fig(840, 292)
    for x, head, sub, tight in ((10, "合适的假设", "排除的只是不可能发生的输入", False), (430, "过度约束", "把会发生的也排除了，错误藏在外面", True)):
        f.text(x + 200, 16, head, 14, "f-ink", weight=700)
        f.text(x + 200, 37, sub, 12.3, "f-ink2")
        f.rect(x, 54, 400, 200, "f-io", 14, 'stroke-width="1.4"')
        f.text(x + 14, 240, "全部输入", 12, "f-ink2", anchor="start")
        _path(f, f"M{x + 60},152 C{x + 60},92 {x + 130},72 {x + 214},76 C{x + 306},80 {x + 352},112 {x + 348},156 C{x + 344},206 {x + 280},230 {x + 200},228 C{x + 116},226 {x + 60},206 {x + 60},152 Z",
              "f-data", 'stroke-width="1.8"')
        f.text(x + 206, 213, "环境真的会给的", 12.3, "t-data", weight=700)
        if tight:
            _path(f, f"M{x + 84},150 C{x + 84},112 {x + 126},98 {x + 164},102 C{x + 204},106 {x + 220},132 {x + 214},156 C{x + 208},186 {x + 166},196 {x + 134},192 C{x + 104},188 {x + 84},176 {x + 84},150 Z",
                  "b-none s-gold", 'stroke-width="2.4" stroke-dasharray="7 5"')
            f.text(x + 150, 148, "假设允许的", 12.3, "t-gold", weight=700)
        else:
            _path(f, f"M{x + 42},152 C{x + 42},80 {x + 122},60 {x + 214},64 C{x + 322},68 {x + 370},104 {x + 366},156 C{x + 362},218 {x + 288},242 {x + 200},240 C{x + 104},238 {x + 42},216 {x + 42},152 Z",
                  "b-none s-gold", 'stroke-width="2.4" stroke-dasharray="7 5"')
            f.text(x + 150, 130, "假设允许的", 12.3, "t-gold", weight=700)
        f.dot(x + 282, 134, "hot", 8)
        f.text(x + 282, 114, "出错的输入", 12, "t-hot", weight=700)
    f.text(210, 276, "查得到：FAIL", 13.5, "t-mem", weight=700)
    f.text(630, 276, "查不到：PASS，可是设计是错的", 13.5, "t-hot", weight=700)
    return f


@fig("formal_miter")
def miter():
    f = Fig(840, 214)
    f.box(14, 78, 118, 58, "同一组输入", "由求解器任选", role="gold", dash=True, size=13)
    f.wire((132, 107), "h", 186, "v", 54, "h", 238, role="data", width=2)
    f.wire((132, 107), "h", 186, "v", 160, "h", 238, role="data", width=2)
    f.dot(186, 107, "data", 4)
    f.box(240, 22, 208, 64, "gold：改写之前", "已经信得过的那一份", role="mem", size=14.5)
    f.box(240, 128, 208, 64, "gate：改写之后", "想证明的那一份", role="comb", size=14.5)
    f.box(536, 74, 84, 66, "相等？", role="ctl", size=14.5)
    f.wire((448, 54), "h", 490, "v", 94, "h", 534, role="data", width=2)
    f.wire((448, 160), "h", 490, "v", 120, "h", 534, role="data", width=2)
    f.wire((620, 107), "h", 668)
    f.text(676, 92, "有一组输入让它们不等：", 12.5, "t-hot", anchor="start", weight=700)
    f.text(676, 113, "反例", 12.5, "f-ink", anchor="start")
    f.text(676, 140, "一组都没有：", 12.5, "t-mem", anchor="start", weight=700)
    f.text(676, 161, "两份电路等价", 12.5, "f-ink", anchor="start")
    return f
