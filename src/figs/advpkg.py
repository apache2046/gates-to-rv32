"""“封装（下）：倒装、2.5D 与 3D”的手绘图。

剖面图里一种颜色只表示一样东西：蓝 = 逻辑裸片，绿 = 存储裸片，青 = 硅做的中介层和桥，紫 = 塑封料和塑料做的布线层，灰 = 基板，金 = 铜和焊料，红 = 要小心的地方。
"""
import math

from figlib import Fig
from reg import fig


def dots(f, x0, x1, y, r, step, cls="b-gold"):
    """一排焊点，在 x0 到 x1 之间居中排开。"""
    n = max(1, int((x1 - x0) // step))
    a = (x0 + x1) / 2 - (n - 1) * step / 2
    f.raw("".join(f'<circle cx="{a + step * k:.1f}" cy="{y:g}" r="{r:g}" class="{cls}"/>' for k in range(n)))


def slab(f, x, y, w, h, cls, label="", size=12, rx=2, weight=600, tcls="f-ink"):
    f.raw(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}" class="{cls}" stroke-width="1.2"/>')
    if label:
        f.text(x + w / 2, y + h / 2, label, size, tcls, weight=weight)


def path(f, d, cls="b-none s-gold", width=2.2, extra=""):
    f.raw(f'<path d="{d}" class="{cls}" stroke-width="{width:g}" stroke-linecap="round" stroke-linejoin="round" {extra}/>')


@fig("advpkg_ladder")
def ladder():
    """间距的尺子：对数刻度，从 200 µm 到 0.1 µm。"""
    f = Fig(860, 316)
    hi, lo, y = math.log10(200), math.log10(0.1), 172
    X = lambda p: 34 + (hi - math.log10(p)) / (hi - lo) * 792                                       # noqa: E731
    f.line(34, y, 826, y, width=1.6)
    for p in (100, 10, 1, 0.1):
        f.line(X(p), y - 6, X(p), y + 6, width=1.4)
        f.text(X(p), y + 17, f"{p:g} µm", 11.5, "f-dim")
    for a, b, role in ((130, 80, "gold"), (40, 20, "comb"), (9, 6, "mem"), (4.5, 3, "mem"), (1, 0.2, "io")):
        f.raw(f'<rect x="{X(a):.1f}" y="{y - 9}" width="{X(b) - X(a):.1f}" height="18" rx="5" class="f-{role}" stroke-width="1.4"' + (' stroke-dasharray="4 3"' if a in (4.5, 1) else "") + "/>")
    for a, b, bx, w, name, sub, role, top in ((130, 80, 14, 156, "键合线、焊球、铜柱", "间距 130 – 80 µm", "gold", 88), (40, 20, 178, 128, "微凸点", "40 – 20 µm", "comb", 28), (9, 6, 314, 132, "混合键合，产品", "9 – 6 µm", "mem", 88),
                                              (4.5, 3, 414, 148, "混合键合，路线图", "4.5 – 3 µm", "mem", 28), (1, 0.2, 600, 178, "混合键合，实验室", "1 – 0.2 µm", "io", 88)):
        f.box(bx, top, w, 44, name, sub, role=role, size=13)
        m = (X(a) + X(b)) / 2
        f.line(m, top + 45, m, y - 11, role=role, width=1.3)
    for p, name, dx in ((70, "一根头发丝", 0), (4, "我们芯片顶层布线的线距", 20), (0.34, "我们芯片最底层布线的线距", -6)):
        f.raw(f'<path d="M{X(p):.1f},{y + 34} l-5,9 h10 z" class="b-ink"/>')
        f.text(X(p) + dx, y + 54, name, 12, "f-ink", weight=600)
        f.text(X(p) + dx, y + 71, f"{p:g} µm", 11.5, "f-dim")
    f.raw('<path d="M34,268 H812 l-9,-6 m9,6 l-9,6" class="f-wire s-ink" fill="none"/>')
    f.text(430, 288, "越往右：连接越多，每位越省电，叠起来越矮；要求也越高，表面要更平，空气要更干净", 13, "f-ink", weight=600)
    return f


@fig("advpkg_flip")
def flip():
    """倒装四步：长焊点、翻过来、回流、灌胶。"""
    f = Fig(860, 250)
    w = 206
    for k, (name, sub) in enumerate((("① 晶圆上先长好焊点", "正面朝上，一整片一起做"), ("② 切开，翻过来对准", "焊点对着基板上的铜"), ("③ 过炉子，焊料化开", "几百几千个点一次焊好"), ("④ 灌填充胶，装散热器", "背面朝上，热从背面走"))):
        x = 6 + k * (w + 8)
        f.rect(x, 6, w, 238, "f-paper", 10, 'stroke-width="1"')
        f.text(x + w / 2, 28, name, 13.5, "f-ink", weight=700)
        f.text(x + w / 2, 226, sub, 12, "f-ink2")
    # ①
    x = 6
    slab(f, x + 33, 128, 140, 40, "f-comb", "裸片", 12.5)
    slab(f, x + 33, 122, 140, 6, "b-comb")
    dots(f, x + 26, x + 180, 115, 7, 22)
    f.text(x + w / 2, 92, "晶体管和布线在这一面", 11.5, "t-comb", weight=600)
    # ②
    x += w + 8
    slab(f, x + 33, 72, 140, 40, "f-comb", "裸片", 12.5)
    slab(f, x + 33, 112, 140, 6, "b-comb")
    dots(f, x + 26, x + 180, 125, 7, 22)
    slab(f, x + 13, 168, 180, 30, "f-io", "基板", 12.5)
    f.raw("".join(f'<rect x="{x + 103 - 66 + 22 * i - 7:g}" y="164" width="14" height="5" class="b-gold"/>' for i in range(7)))
    f.wire((x + 103, 136), "v", 160, role="hot", width=2)
    # ③
    x += w + 8
    slab(f, x + 33, 104, 140, 40, "f-comb", "裸片", 12.5)
    slab(f, x + 33, 144, 140, 6, "b-comb")
    f.raw("".join(f'<ellipse cx="{x + 103 - 66 + 22 * i:g}" cy="157" rx="8.4" ry="7" class="b-gold"/>' for i in range(7)))
    slab(f, x + 13, 164, 180, 30, "f-io", "基板", 12.5)
    for i in range(3):
        path(f, f"M{x + 63 + 40 * i:g},92 q-6,-8 0,-15 q6,-7 0,-15", "b-none s-hot", 1.8)
    f.text(x + w / 2, 52, "加热", 12, "t-hot", weight=600)
    # ④
    x += w + 8
    slab(f, x + 23, 62, 160, 26, "f-io", "散热器", 12)
    slab(f, x + 33, 88, 140, 40, "f-comb", "裸片", 12.5)
    slab(f, x + 33, 128, 140, 6, "b-comb")
    f.raw(f'<path d="M{x + 25:g},148 L{x + 33:g},126 H{x + 173:g} L{x + 181:g},148 Z" class="f-hot" stroke-width="1"/>')
    f.raw("".join(f'<ellipse cx="{x + 103 - 66 + 22 * i:g}" cy="141" rx="8.4" ry="7" class="b-gold"/>' for i in range(7)))
    slab(f, x + 13, 148, 180, 30, "f-io", "基板", 12.5)
    dots(f, x + 13, x + 193, 187, 8, 30)
    f.wire((x + 183, 141), "h", x + 192, "v", 205, role="hot", width=1.2, arrow=False)
    f.text(x + 188, 210, "填充胶", 11.5, "t-hot", weight=600, anchor="end")
    return f


@fig("advpkg_bump")
def bump():
    """一个铜柱怎样长出来：六步剖面。"""
    f = Fig(860, 232)
    w, h = 134, 178
    names = ("溅射一层底金属", "涂光刻胶，开孔", "电镀铜，再镀锡银", "去掉光刻胶", "腐蚀露出的底金属", "加热，锡帽变圆")
    subs = ("钛粘得住，铜导电", "孔就是柱子的模子", "电流经底金属流进来", "柱子站出来了", "不腐蚀就全短路了", "铜柱不化")
    for k, (n, s) in enumerate(zip(names, subs)):
        x = 4 + k * (w + 9.6)
        f.rect(x, 4, w, h + 46, "f-paper", 9, 'stroke-width="1"')
        f.badge(x + 16, 22, str(k + 1), role="io", r=10)
        f.text(x + 31, 22, n, 11.8, "f-ink", anchor="start", weight=700)
        f.text(x + w / 2, 212, s, 11.5, "f-ink2")
        cx, y0 = x + w / 2, 168
        slab(f, x + 10, y0, w - 20, 26, "f-comb", "裸片", 11)
        slab(f, cx - 22, y0 - 5, 44, 5, "b-comb")                                                   # 焊盘
        f.raw(f'<path d="M{x + 10:g},{y0} v-9 h{w / 2 - 26:g} v9 z M{x + w - 10:g},{y0} v-9 h{-(w / 2 - 26):g} v9 z" class="f-io" stroke-width="1"/>')
        ub = f"M{x + 10:g},{y0 - 11} H{cx - 18:g} V{y0 - 7} H{cx + 18:g} V{y0 - 11} H{x + w - 10:g}"
        if k < 4:
            path(f, ub, "b-none s-ctl", 3)
        else:
            path(f, f"M{cx - 20:g},{y0 - 11} h2 V{y0 - 7} h36 V{y0 - 11} h2", "b-none s-ctl", 3)
        if k in (1, 2):
            f.raw(f'<rect x="{x + 10:g}" y="{y0 - 88}" width="{w / 2 - 30:g}" height="76" class="f-gold" stroke-width="1"/><rect x="{cx + 20:g}" y="{y0 - 88}" width="{w / 2 - 30:g}" height="76" class="f-gold" stroke-width="1"/>')
            if k == 1:
                f.text(x + 10 + (w / 2 - 30) / 2, y0 - 50, "胶", 12, "f-ink2")
        if k >= 2:
            f.raw(f'<rect x="{cx - 19:g}" y="{y0 - 56}" width="38" height="48" class="b-gold"/>')
            if k < 5:
                f.raw(f'<rect x="{cx - 19:g}" y="{y0 - 80}" width="38" height="24" class="b-io"/>')
            else:
                f.raw(f'<path d="M{cx - 19:g},{y0 - 56} C{cx - 19:g},{y0 - 94} {cx + 19:g},{y0 - 94} {cx + 19:g},{y0 - 56} Z" class="b-io"/>')
            if k == 3:
                f.text(cx + 24, y0 - 68, "锡银", 11, "f-ink2", anchor="start")
                f.text(cx + 24, y0 - 34, "铜", 11, "f-ink2", anchor="start")
    return f


@fig("advpkg_fanout")
def fanout():
    """扇出：把裸片摆开，重新做成一片“晶圆”，再往外布线。"""
    f = Fig(860, 262)
    w = 164
    names = ("① 切开，挑好的", "② 摆开，朝下粘住", "③ 浇上塑封料", "④ 揭掉载板，布线", "⑤ 长焊球，切开")
    subs = ("坏的不要", "隔开的距离自己定", "又成了一整片", "线能伸到裸片外面", "一次做完一整片")
    for k, (n, s) in enumerate(zip(names, subs)):
        x = 4 + k * (w + 8)
        f.rect(x, 4, w, 252, "f-paper", 9, 'stroke-width="1"')
        f.text(x + w / 2, 24, n, 13, "f-ink", weight=700)
        f.text(x + w / 2, 238, s, 12, "f-ink2")
        if k == 0:
            for i in range(5):
                bad = i == 2
                slab(f, x + 10 + 30 * i, 120, 25, 18, "f-hot" if bad else "f-comb")
                slab(f, x + 10 + 30 * i, 138, 25, 4, "b-hot" if bad else "b-comb")
            f.text(x + 10 + 60 + 12, 104, "坏的", 11.5, "t-hot", weight=600)
            continue
        A, B = x + 26, x + 96
        if k in (1, 2):
            slab(f, x + 6, 158, w - 12, 16, "f-io", "载板", 11)
            if k == 2:
                slab(f, x + 6, 112, w - 12, 46, "f-ctl")
                f.text(x + w / 2, 122, "塑封料", 11.5, "f-ink2")
            for c in (A, B):
                slab(f, c, 134, 42, 20, "f-comb", "好" if k == 1 else "", 11.5)
                slab(f, c, 154, 42, 4, "b-comb")
            if k == 1:
                f.text(x + w / 2, 112, "中间空着", 11.5, "f-ink2")
        else:
            top = 118
            slab(f, x + 6, top, w - 12, 46, "f-ctl")
            for c in (A, B):
                slab(f, c, top + 22, 42, 20, "f-comb")
                slab(f, c, top + 42, 42, 4, "b-comb")
            slab(f, x + 6, top + 46, w - 12, 20, "f-io")
            for c in (A, B):
                for i, dx in enumerate((-13, -4, 4, 13)):
                    px = c + 21 + dx
                    path(f, f"M{px:g},{top + 47} v6 H{c + 21 + dx * 2.3:g} v12", width=1.7)
            if k == 3:
                f.text(x + w / 2, top + 80, "布线层，铜线和塑料", 11.5, "f-ink2")
            if k == 4:
                for c in (A, B):
                    dots(f, c - 14, c + 56, top + 73, 6.5, 19.6)
                f.raw(f'<path d="M{x + w / 2:g},{top - 12} V{top + 88}" class="b-none s-hot" stroke-width="2" stroke-dasharray="5 4"/>')
                f.text(x + w / 2, 96, "从这里锯开", 11.5, "t-hot", weight=600)
    return f


@fig("advpkg_side")
def side():
    """四种并排的办法，同一个剖面：S、R、L、硅桥。"""
    f = Fig(860, 404)
    W, H = 420, 192
    spec = (("CoWoS-S：一整块硅", "线最细最密；整块硅最大做到 3.3 个光罩", "S"), ("CoWoS-R：塑料布线层", "没有硅，软一点，替焊点挡掉拉扯；线粗一些", "R"),
            ("CoWoS-L：布线层里埋小块硅", "只在两颗之间用硅，别处是布线层，还能做得更大", "L"), ("EMIB：硅桥埋在基板里", "不要整块的中介层，桥放进基板的坑里", "E"))
    for k, (name, sub, kind) in enumerate(spec):
        x, y = 6 + (k % 2) * (W + 8), 6 + (k // 2) * (H + 8)
        f.rect(x, y, W, H, "f-paper", 10, 'stroke-width="1"')
        f.text(x + 14, y + 20, name, 14, "f-ink", anchor="start", weight=700)
        f.text(x + 14, y + H - 14, sub, 12, "f-ink2", anchor="start")
        top = y + 40
        slab(f, x + 74, top, 146, 32, "f-comb", "计算裸片", 12)
        for i in range(4):
            slab(f, x + 238, top + 7 * i, 96, 7, "f-mem", rx=0)
        slab(f, x + 238, top + 28, 96, 5, "b-mem", rx=0)
        f.text(x + 340, top + 16, "存储器", 12, "t-mem", anchor="start", weight=600)
        ym = top + 37
        dots(f, x + 74, x + 220, ym, 2.6, 8)
        dots(f, x + 238, x + 334, ym, 2.6, 8)
        sub_y = y + 124
        if kind == "E":
            sub_y = ym + 4
            slab(f, x + 30, sub_y, 340, 62, "f-io")
            slab(f, x + 196, sub_y + 1, 66, 14, "f-data")
            path(f, f"M{x + 208:g},{sub_y} v5 H{x + 250:g} v-5", width=1.8)
            path(f, f"M{x + 202:g},{sub_y} v9 H{x + 256:g} v-9", width=1.8)
            f.text(x + 270, sub_y + 10, "硅桥", 12, "t-data", anchor="start", weight=600)
            f.text(x + 120, sub_y + 40, "有机基板", 12, "f-ink2")
        else:
            cls = "f-data" if kind == "S" else "f-ctl"
            slab(f, x + 60, ym + 4, 290, 24, cls)
            if kind == "S":
                f.raw("".join(f'<rect x="{x + 72 + 24 * i:g}" y="{ym + 10}" width="3" height="18" class="b-gold"/>' for i in range(12)))
                f.text(x + 356, ym + 16, "硅", 12, "t-data", anchor="start", weight=600)
            else:
                f.text(x + 356, ym + 16, "塑料加铜", 11.5, "f-ink2", anchor="start")
                f.raw("".join(f'<path d="M{x + 80 + 40 * i:g},{ym + 5} v9 h{12 if i % 2 else -12} v13" class="b-none s-gold" stroke-width="2"/>' for i in range(7) if i not in (3, 4)))
            if kind == "L":
                slab(f, x + 192, ym + 5, 74, 20, "f-data")
            for j in range(3 if kind != "R" else 2):
                a = 4 + 5 * j if kind != "R" else 5 + 8 * j
                path(f, f"M{x + 214 - 6 * j:g},{ym + 4} v{a} H{x + 244 + 6 * j:g} v{-a}", width=1.4 if kind != "R" else 2.4)
            dots(f, x + 60, x + 350, ym + 34, 5, 22)
            slab(f, x + 30, ym + 41, 340, 30, "f-io", "有机基板", 12, tcls="f-ink2")
    return f


@fig("advpkg_tsv")
def tsv():
    """硅通孔：挖孔、衬一层绝缘、填铜、从背面磨到露出来。"""
    f = Fig(860, 224)
    w = 164
    names = ("① 晶体管旁边挖深孔", "② 孔壁镀一层绝缘", "③ 电镀填满铜", "④ 做上面的布线", "⑤ 磨背面，露出铜")
    subs = ("宽 2 – 5，深 30 – 60 µm", "不然铜和硅就短路了", "不能留空洞", "孔口接到布线上", "只剩 30 – 50 µm 厚")
    for k, (n, s) in enumerate(zip(names, subs)):
        x = 4 + k * (w + 8)
        f.rect(x, 4, w, 214, "f-paper", 9, 'stroke-width="1"')
        f.text(x + w / 2, 24, n, 13, "f-ink", weight=700)
        f.text(x + w / 2, 200, s, 12, "f-ink2")
        top, thick = 76, 104 if k < 4 else 62
        slab(f, x + 12, top, w - 24, thick, "f-io")
        slab(f, x + 12, top, w - 24, 9, "f-comb")
        if k == 4:
            f.raw(f'<path d="M{x + 12:g},{top + 62} v42 h{w - 24:g} v-42" class="b-none s-io" stroke-width="1.2" stroke-dasharray="4 4"/>')
            f.text(x + w / 2, top + 84, "磨掉的硅", 11.5, "f-dim")
        for c in (x + 48, x + w - 48):
            if k == 0:
                f.raw(f'<rect x="{c - 7:g}" y="{top - 1}" width="14" height="66" class="b-paper"/><path d="M{c - 7:g},{top} v65 h14 v-65" class="b-none s-io" stroke-width="1.2"/>')
            else:
                f.raw(f'<rect x="{c - 7:g}" y="{top - 1}" width="14" height="{66 if k < 4 else 63}" class="{"b-paper" if k == 1 else "b-gold"}"/>')
                f.raw(f'<path d="M{c - 7:g},{top} v{65 if k < 4 else 62} {"h14" if k < 4 else "m14,0"} v{-65 if k < 4 else -62}" class="b-none s-data" stroke-width="2.6"/>')
        if k >= 3:
            slab(f, x + 12, top - 20, w - 24, 20, "f-comb")
            f.text(x + w / 2, top - 10, "布线", 11.5, "f-ink", weight=600)
        if k == 0:
            f.text(x + w / 2, top - 12, "蓝：做好的晶体管", 11.5, "t-comb", weight=600)
    return f
