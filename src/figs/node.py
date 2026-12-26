"""node 一章的手绘图。角色和全书一致：栅极 ctl，源极、漏极 seq，走线 data，电源线 gold，绝缘层和衬底 io。"""
from figlib import Fig
from reg import fig


def span(f, x1, x2, y, s, role="mem", below=False, size=12.5):
    """横向的尺寸线，文字在上面或者下面。"""
    f.wire((x1, y), "h", x2, role=role, both=True, width=1.4)
    f.text((x1 + x2) / 2, y + (15 if below else -12), s, size, f"t-{role}", weight=700)


def rise(f, x, y1, y2, s, role="mem", right=True, size=12.5):
    """竖向的尺寸线，文字在右边或者左边。"""
    f.wire((x, y1), "v", y2, role=role, both=True, width=1.4)
    f.text(x + (9 if right else -9), (y1 + y2) / 2, s, size, f"t-{role}", anchor="start" if right else "end", weight=700)


# ───────────────────────── 1 量哪里 ─────────────────────────
@fig("node_gxm")
def gxm():
    f = Fig(860, 344)
    k, ox, oy, high = 0.92, 150, 44, 270 * 0.92                          # 每纳米 0.92 像素；4 个栅距宽、270 nm 高
    f.rect(ox, oy, 216 * k, high, "f-paper", 3, 'stroke-width="1.6" stroke-dasharray="6 4"')
    for i in range(10):                                                  # 十个鳍的位置，间隔 27 nm；上下两端和正中间空着
        used = i in (1, 2, 3, 6, 7, 8)
        f.raw(f'<rect x="{ox - 6}" y="{oy + (13.5 + 27 * i - 3.25) * k:.1f}" width="{216 * k + 12:.1f}" height="{6.5 * k:.1f}" class="{"b-seq" if used else "b-io"}" opacity="{0.8 if used else 0.2}"/>')
    for i in range(5):
        f.rect(ox + (54 * i - 10.5) * k, oy - 10, 21 * k, high + 20, "f-ctl", 2, 'stroke-width="1.2"')
    for c, wide in [(0, 36), *((45 + 36 * i, 18) for i in range(6)), (270, 36)]:     # 六条走线，上下各一条加粗的电源线
        f.rect(ox - 22, oy + (c - wide / 2) * k, 216 * k + 44, wide * k, "f-gold" if wide > 18 else "f-data", 2, 'stroke-width="1" fill-opacity=".66"')
    f.text(ox - 30, oy, "电源", 12, "t-gold", anchor="end", weight=700)
    f.text(ox - 30, oy + high, "地", 12, "t-gold", anchor="end", weight=700)
    f.text(ox - 30, oy + 45 * k, "走线", 12, "t-data", anchor="end", weight=700)
    f.text(ox - 30, oy + 94.5 * k, "鳍", 12, "t-seq", anchor="end", weight=700)
    f.wire((ox - 27, oy + 94.5 * k), "h", ox - 8, role="seq", width=1.2, arrow=False)
    span(f, ox + 54 * k, ox + 108 * k, oy + high + 26, "栅距 G", "ctl", below=True)
    x = ox + 216 * k + 34
    rise(f, x, oy + 81 * k, oy + 117 * k, "金属间距 M", "data")
    rise(f, x + 104, oy, oy + high, "单元高", "gold")
    f.text(ox + 108 * k, 14, "从上往下看", 13.5, "f-ink", weight=700)
    rows = [("栅距 G", "相邻两条栅极，中心到中心", "ctl"), ("金属间距 M", "最密的一层走线，中心到中心", "data"), ("单元高", "七条半走线，摞起来那么高", "gold")]
    for i, (a, b, role) in enumerate(rows):
        f.box(566, 50 + i * 66, 280, 52, a, b, role=role, size=14)
    f.box(566, 262, 280, 52, "G54M36", "ASAP7 照尺寸写的名字", role="io", size=17, mono=True)
    return f


# ───────────────────────── 2 两次续命 ─────────────────────────
@fig("node_rescue")
def rescue():
    f = Fig(860, 300)
    # 左：应变
    f.text(206, 14, "从两头挤硅：空穴跑得更快", 13.5, "f-ink", weight=700)
    f.rect(16, 126, 380, 128, "f-io", 6, 'stroke-width="1.3"')
    for x in (40, 262):
        f.raw(f'<path d="M{x},126 h110 v62 l-14,16 h-82 l-14,-16 z" class="f-seq" stroke-width="1.5"/>')
        f.text(x + 55, 158, "锗硅", 14, "t-seq", weight=700)
        f.text(x + 55, 178, "原子大一圈", 11.5, "f-ink2")
    f.rect(166, 66, 80, 52, "f-ctl", 4, 'stroke-width="1.5"')
    f.text(206, 92, "栅极", 13.5, "t-ctl", weight=700)
    f.rect(158, 118, 96, 8, "f-gold", 1, 'stroke-width="1"')
    f.wire((152, 142), "h", 190, role="hot", width=2.6)
    f.wire((260, 142), "h", 222, role="hot", width=2.6)
    f.text(206, 164, "沟道被压紧", 12, "t-hot", weight=700)
    f.text(206, 236, "N 型硅", 12.5, "f-ink2")
    f.text(206, 278, "P 管的源极、漏极挖掉，换成锗硅长回来", 12, "f-ink2")
    f.line(428, 24, 428, 286, role="io", width=1, dash=True)
    # 右：高介电常数
    f.text(646, 14, "绝缘层换一种材料：更厚，却一样管用", 13.5, "f-ink", weight=700)

    def pile(x, thick, rows, name, sub, leak, role):
        base = 236
        f.rect(x, base, 150, 40, "f-io", 3, 'stroke-width="1.3"')
        f.text(x + 75, base + 26, "硅", 13, "f-ink2")
        f.rect(x, base - thick, 150, thick, f"f-{role}", 0, 'stroke-width="1.3"')
        r = min(thick / rows / 2 - 0.5, 9)
        for j in range(rows):
            for i in range(int(146 / (2 * r + 1.6))):
                f.raw(f'<circle cx="{x + 6 + r + i * (2 * r + 1.6):.1f}" cy="{base - thick + (j + 0.5) * thick / rows:.1f}" r="{r:.1f}" class="b-{role}" opacity=".4"/>')
        f.rect(x, base - thick - 40, 150, 40, "f-ctl", 3, 'stroke-width="1.5"')
        f.text(x + 75, base - thick - 25, "栅极", 13, "t-ctl", weight=700)
        f.text(x + 75, 46, name, 13, f"t-{role}", weight=700)
        f.text(x + 75, 64, sub, 11.5, "f-ink2")
        for i in (0, 1, 2):
            f.wire((x + 40 + i * 35, base - thick - 8), "v", base + 12 if leak else base - thick + 20, role="hot", width=1.8)
    pile(466, 25, 5, "二氧化硅", "1.2 nm，五层原子", True, "io")
    pile(664, 124, 9, "氧化铪", "6 nm，折合 1 nm 二氧化硅", False, "gold")
    f.text(624, 200, "电子\n漏过去", 11.5, "t-hot", anchor="start", weight=700)
    f.text(824, 146, "穿不\n过去", 11.5, "t-hot", anchor="start", weight=700)
    return f


# ───────────────────────── 3 自对准多重图形 ─────────────────────────
@fig("node_sadp")
def sadp():
    f = Fig(860, 236)
    k, w, base = 0.96, 156, 142                                          # 每纳米 0.96 像素
    heads = ["① 印出芯轴", "② 铺一层膜", "③ 从上往下刻", "④ 去掉芯轴", "⑤ 当芯轴再来一次"]
    notes = ["周期 80 nm", "每一面都是 10 nm 厚", "只剩贴着侧面的", "周期 40 nm", "周期 20 nm"]

    def bars(x0, xs, wide, high, role):
        for c in xs:
            f.rect(x0 + (c - wide / 2) * k, base - high, wide * k, high, f"f-{role}", 1, 'stroke-width="1.2"')
    core, side, film = (41, 121), (21, 61, 101, 141), 10                 # 芯轴宽 30，膜厚 10：线宽就是膜厚
    for i in range(5):
        x0 = 12 + i * 170
        f.rect(x0, base, w, 26, "f-io", 3, 'stroke-width="1.2"')
        f.text(x0 + w / 2, 18, heads[i], 13, "f-ink", weight=700)
        f.text(x0 + w / 2, base + 46, notes[i], 12.5, "t-mem" if "周期" in notes[i] else "f-ink2", weight=700 if "周期" in notes[i] else None)
        if i == 1:
            t, step = film * k, []
            for c in core:
                step.append(f"V{base - t:.1f} H{x0 + (c - 25) * k:.1f} V{base - 60 - t:.1f} H{x0 + (c + 25) * k:.1f} V{base - t:.1f}")
            f.raw(f'<path d="M{x0},{base} {" ".join(step)} H{x0 + w} V{base} Z" class="f-data" stroke-width="1.2"/>')
        if i in (0, 1, 2):
            bars(x0, core, 30, 60, "hot")
        if i in (2, 3):
            bars(x0, side, film, 58, "data")
        if i == 4:
            bars(x0, [c + d for c in side for d in (-10, 10)], film, 50, "gold")
        if i < 4:
            f.wire((x0 + w + 1, base + 13), "h", x0 + 169, role="io", width=1.8)
    f.text(430, 222, "红：光印出来、再刻成的芯轴　绿：沉积上去的膜，膜多厚线就多宽　黄：第二轮留下的线", 12, "f-ink2")
    return f


# ───────────────────────── 悬空的片是怎样做出来的 ─────────────────────────
@fig("node_release")
def release():
    f = Fig(860, 226)
    w, base = 156, 150
    heads = ["① 轮流铺两种膜", "② 刻断，压上假栅极", "③ 两头长出源极、漏极", "④ 把锗硅掏空", "⑤ 每条缝都填进栅极"]
    notes = ["锗硅、硅，各三层", "假栅极先占住位置", "把三层硅片拉住", "硅片悬在半空", "电流从左往右走"]
    for i in range(5):
        x0, a, b = 12 + i * 170, 40, 116                                 # a、b：刻断以后，片的左右两端
        f.rect(x0, base, w, 24, "f-io", 3, 'stroke-width="1.2"')
        f.text(x0 + w / 2, 18, heads[i], 13, "f-ink", weight=700)
        f.text(x0 + w / 2, base + 42, notes[i], 12.5, "f-ink2")
        l, r = (0, w) if i == 0 else (a, b)
        if i in (1, 2):
            f.rect(x0 + 61, base - 100, 34, 40, "f-io", 2, 'stroke-width="1.2" stroke-dasharray="4 3"')
        if i == 4:
            f.rect(x0 + 57, base - 96, 42, 36, "f-ctl", 2, 'stroke-width="1.2"')
        for k in range(3):
            y = base - 20 * k
            if i < 3:
                f.rect(x0 + l, y - 10, r - l, 10, "f-hot", 0, 'stroke-width="1"')
            elif i == 4:
                f.rect(x0 + a, y - 10, b - a, 10, "f-ctl", 0, 'stroke-width="1"')
            f.rect(x0 + l, y - 20, r - l, 10, "f-data", 0, 'stroke-width="1"')
            if i == 4:
                for yy in (y - 20, y - 10):
                    f.line(x0 + a, yy, x0 + b, yy, role="gold", width=2)
        if i >= 2:
            f.rect(x0 + 8, base - 66, a - 8, 66, "f-seq", 3, 'stroke-width="1.3"')
            f.rect(x0 + b, base - 66, w - 8 - b, 66, "f-seq", 3, 'stroke-width="1.3"')
        if i < 4:
            f.wire((x0 + w + 1, base + 12), "h", x0 + 169, role="io", width=1.8)
    f.text(430, 216, "绿：硅，做成沟道　红：锗硅，用完就掏掉　橙：源极、漏极　紫：栅极　黄线：栅介质", 12, "f-ink2")
    return f


# ───────────────────────── 4 不缩尺寸也能变密 ─────────────────────────
@fig("node_dtco")
def dtco():
    f = Fig(860, 330)

    def cell(x, base, high, gates="oxo", fins=3, contact="mid", rail=True, wide=16):
        """一排栅极，底边在 base：x 是真的栅极，o 是假栅极。返回它的宽。"""
        w, y = len(gates) * wide, base - high
        f.rect(x, y, w, high, "f-paper", 2, 'stroke-width="1.4"')
        if rail:
            for yy in (y - 4, base - 4):
                f.rect(x - 4, yy, w + 8, 8, "f-gold", 2, 'stroke-width="1"')
        for n in range(fins):
            for yy in (y + 15 + n * 11, base - 19 - n * 11):
                f.raw(f'<rect x="{x}" y="{yy:.1f}" width="{w}" height="4" class="b-seq" opacity=".8"/>')
        for g, kind in enumerate(gates):
            f.rect(x + (g + 0.5) * wide - 3.5, y + 5, 7, high - 10, "f-ctl" if kind == "x" else "f-io", 1, 'stroke-width="1.1"')
            if kind == "x":
                cy = y + high / 2 if contact == "mid" else y + 17
                f.raw(f'<rect x="{x + (g + 0.5) * wide - 5:.1f}" y="{cy - 5:.1f}" width="10" height="10" rx="2" class="b-hot"/>')
        return w

    cols = [("少一片鳍", "每只管子三片减成两片，\n单元矮下来，力气也小了"), ("接触搬到管子上面", "栅极的接触原来占着\n中间的空地"),
            ("两条假栅极并成一条", "邻居之间少隔一个栅距，\n单元变窄"), ("电源线搬到背面", "粗线让出来，单元可以更矮，\n或者走线可以更松")]
    base = 236
    for i, (title, note) in enumerate(cols):
        x0 = 14 + i * 214
        f.rect(x0, 36, 200, 286, "f-plain", 10)
        f.text(x0 + 100, 56, title, 13.5, "f-ink", weight=700)
        f.text(x0 + 100, 292, note, 12, "f-ink2")
        if i == 0:
            cell(x0 + 22, base, 135)
            cell(x0 + 130, base, 108, fins=2)
        elif i == 1:
            cell(x0 + 22, base, 108, fins=2)
            cell(x0 + 130, base, 94, fins=2, contact="fin")
        elif i == 2:
            cell(x0 + 16, base, 94, "xoox", 2, "fin")
            cell(x0 + 136, base, 94, "xox", 2, "fin")
        else:
            cell(x0 + 22, base, 94, fins=2, contact="fin")
            cell(x0 + 130, base, 80, fins=2, contact="fin", rail=False)
        f.wire((x0 + (92 if i == 2 else 84), 186), "h", x0 + (124 if i == 2 else 118), role="io", width=2)
    for x, role, s in ((190, "gold", "电源线"), (290, "seq", "鳍"), (360, "ctl", "栅极"), (444, "io", "假栅极"), (540, "hot", "栅极的接触")):
        f.raw(f'<rect x="{x}" y="9" width="14" height="14" rx="3" class="f-{role}" stroke-width="1.3"/>')
        f.text(x + 20, 16, s, 12, "f-ink2", anchor="start")
    return f


# ───────────────────────── 5 线的截面 ─────────────────────────
@fig("node_wirecut")
def wirecut():
    f = Fig(860, 262)
    base = 226
    f.line(20, base, 840, base, role="io", width=1.4)
    # SKY130 的 met1，每纳米 0.5 像素
    f.rect(84, base - 180, 70, 180, "f-data", 2, 'stroke-width="1.4"')
    f.text(119, base - 90, "SKY130\nmet1", 12.5, "t-data", weight=700)
    span(f, 84, 154, base - 192, "140 nm")
    rise(f, 68, base - 180, base, "360 nm", right=False)
    # 同一把尺子的细线
    for i in range(3):
        f.rect(222 + i * 12, base - 12, 6, 12, "f-hot", 0, 'stroke-width="1"')
    f.text(256, base - 34, "间距 24 nm 的线", 12.5, "t-hot", anchor="end", weight=700)
    f.text(172, base + 20, "这两组用同一把尺子", 12, "f-ink2")
    # 放大十六倍
    x, w, h, b = 420, 96, 192, 8
    f.wire((254, base - 14), "to", x - 6, base - h, role="io", dash=True, width=1.2, arrow=False)
    f.rect(x, base - h, w, h, "f-io", 1, 'stroke-width="1.4"')
    f.rect(x + b, base - h, w - 2 * b, h - b, "f-hot", 1, 'stroke-width="1.2"')
    f.text(x + w / 2, base - 46, "铜", 15, "t-hot", weight=700)
    span(f, x, x + w, base - h - 10, "12 nm")
    f.text(x + w / 2, base + 20, "放大 16 倍", 12, "f-ink2")
    f.wire((x + b / 2, base - 66), "h", x - 20, role="io", arrow=False, width=1.2)
    f.text(x - 26, base - 66, "阻挡层 1 nm", 12, "f-ink2", anchor="end")
    # 电子两次碰撞之间走多远：39 nm，放大同样的 16 倍就是 312 像素
    y = 112
    f.wire((x + w / 2, y), "h", x + w / 2 + 312, role="ctl", width=2.2, both=True)
    f.text(x + w + 26, y - 40, "电子在整块铜里，\n两次碰撞之间平均走 39 nm", 12.5, "t-ctl", anchor="start", weight=700)
    f.text(x + w + 26, y + 40, "线只有 12 nm 宽，\n它总是先撞到墙", 12.5, "f-ink2", anchor="start")
    return f
