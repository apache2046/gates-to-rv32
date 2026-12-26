"""电路板一章的手绘图。颜色：铜 seq（橙），阻焊 mem（绿），金和锡 gold，板材 io（灰）。"""
from figlib import Fig
from reg import fig


def poly(f, pts, cls, extra=""):
    f.raw('<polygon points="' + " ".join(f"{x:g},{y:g}" for x, y in pts) + f'" class="{cls}" {extra}/>')


# ───────────────────────── 1 从想法到一块板 ─────────────────────────
@fig("pcb_where")
def where():
    f = Fig(860, 150)
    steps = [("原理图", "谁和谁连着", "io"), ("布局布线", "铜画在哪里", "io"), ("生产文件", "一个压缩包", "data"), ("工厂", "十几道工序", "hot"), ("空板", "只有铜，没有零件", "mem"), ("焊接、通电", "变成一台机器", "io")]
    w, gap = 122, 25
    for k, (a, b, role) in enumerate(steps):
        x = 2 + k * (w + gap)
        f.box(x, 14, w, 64, a, b, role=role, size=15)
        if k:
            f.wire((x - gap + 1, 46), "h", x - 1, role="io")
    f.brace(2 + 2 * (w + gap), 2 + 4 * (w + gap) + w, 92, "这一章：读懂文件，看它怎样变成一块板", up=False, role="hot", size=13)
    return f


# ───────────────────────── 2 Gerber 的三种动作 ─────────────────────────
@fig("pcb_three")
def three():
    f = Fig(860, 262)
    names = [("盖章", "选好印章，走到一个地方按一下", ["D11*", "X8000000Y4000000D03*"]), ("画线", "抬笔走到起点，落笔拖到终点", ["X2000000Y2000000D02*", "X4000000Y4000000D01*"]), ("填满", "描一圈边，圈里全部涂满", ["G36*", "……一圈 D01……", "G37*"])]
    for k, (a, b, code) in enumerate(names):
        x = 6 + k * 288
        f.rect(x, 4, 272, 254, "f-paper", 10)
        f.text(x + 14, 24, a, 16, anchor="start", weight=700)
        f.text(x + 52, 25, b, 12, "f-ink2", anchor="start")
        for i, t in enumerate(code):
            f.text(x + 14, 50 + i * 17, t, 12, "t-data", anchor="start", mono=t.isascii())
    y = 176
    # 盖章
    f.rect(6 + 92, y - 34, 88, 68, "f-seq", 0, 'stroke-width="1.5"')
    f.dot(6 + 136, y, "ink", 3)
    f.text(6 + 136, y + 50, "(8, 4)，边长 2 mm 的方章", 12, "f-ink2")
    # 画线：一支圆头的笔
    x0, x1 = 294 + 78, 294 + 190
    f.raw(f'<line x1="{x0}" y1="{y + 24}" x2="{x1}" y2="{y - 30}" class="s-seq" stroke-width="26" stroke-linecap="round" opacity=".35"/>')
    f.raw(f'<circle cx="{x0}" cy="{y + 24}" r="13" class="b-none s-seq" stroke-width="1.6"/><circle cx="{x1}" cy="{y - 30}" r="13" class="b-none s-seq" stroke-width="1.6"/>')
    f.wire((x0, y + 24), "to", x1 - 4, y - 28, role="seq", width=1.8)
    f.text(x0 - 20, y + 24, "D02", 12, "t-seq", anchor="end", mono=True)
    f.text(x1 + 19, y - 30, "D01", 12, "t-seq", anchor="start", mono=True)
    f.text(294 + 136, y + 64, "笔有多粗，线就有多宽", 12, "f-ink2")
    # 填满
    pts = [(640, y + 34), (640, y - 6), (672, y - 34), (790, y - 34), (790, y + 6), (752, y + 6), (752, y + 34)]
    poly(f, pts, "f-seq", 'stroke-width="2"')
    for a, b in zip(pts, pts[1:] + pts[:1]):
        f.wire(a, "to", *b, role="seq", width=1.8)
    f.text(582 + 136, y + 64, "整片的铺铜就是这样画的", 12, "f-ink2")
    return f


# ───────────────────────── 3 侧蚀 ─────────────────────────
@fig("pcb_undercut")
def undercut():
    f = Fig(860, 232)
    base, um = 170, 1.9                                                # 板面的 y；每微米几个像素
    for k, (title, note, down, side_top, side_bot) in enumerate((("还没有吃透", "露着的铜还剩一层，全板短路", 20, 6.7, None), ("刚好吃透", "上边缩进去 12 µm，下边正好", 35, 11.7, 0.0), ("又泡了一倍的时间", "上下都瘦了，线比图纸细", 70, 23.3, 11.7))):
        cx = 146 + k * 284
        half, top = 50 * um, base - 35 * um
        f.rect(cx - 132, base, 264, 26, "f-io", 0, 'stroke-width="1"')
        if side_bot is None:
            rest = base - (35 - down) * um
            poly(f, [(cx - 132, base), (cx - 132, rest), (cx - half - 2, rest), (cx - half + side_top * um, top), (cx + half - side_top * um, top), (cx + half + 2, rest), (cx + 132, rest), (cx + 132, base)], "f-seq", 'stroke-width="1.5"')
        else:
            poly(f, [(cx - half + side_bot * um, base), (cx - half + side_top * um, top), (cx + half - side_top * um, top), (cx + half - side_bot * um, base)], "f-seq", 'stroke-width="1.5"')
        f.rect(cx - half, top - 11, 2 * half, 11, "f-gold", 2, 'stroke-width="1.5"')
        f.text(cx, 20, title, 14, weight=700)
        f.text(cx, 40, note, 12, "f-ink2")
        f.text(cx, base - 17 * um, "铜", 13, "t-seq", weight=700)
        for x in (cx - 118, cx + 118) if k != 1 else (cx - 118,):
            f.wire((x, 66), "v", 90, role="hot", width=1.8)
    f.text(146, top - 24, "锡", 12.5, "t-gold", weight=700)
    f.text(146, base + 13, "板材", 12)
    f.text(28, 56, "药水", 12, "t-hot", weight=700)
    x = 146 + 284 + 50 * um
    f.line(x, top - 14, x, base + 40, "ink", 1, dash=True)
    f.line(x - 11.7 * um, top + 1, x - 11.7 * um, top - 34, "hot", 1.4)
    f.line(x, top - 34, x, top - 14, "hot", 1.4)
    f.text(x + 6, top - 27, "12 µm", 12, "t-hot", anchor="start", weight=700)
    f.text(x + 6, base + 36, "图纸上的边", 12, "f-ink2", anchor="start")
    return f


# ───────────────────────── 4 两种表面 ─────────────────────────
@fig("pcb_finish")
def finish():
    f = Fig(860, 226)
    for k, (title, sub, flat) in enumerate((("喷锡：浸一下，再用热风刮", "1 – 40 µm，鼓的，有高有低", False), ("沉金：药水里长一层镍，再盖一层金", "镍 3 – 6 µm，金不到 0.1 µm，平的", True))):
        x0 = 10 + k * 434
        f.text(x0 + 203, 16, title, 14.5, weight=700)
        f.rect(x0, 172, 406, 30, "f-io", 0, 'stroke-width="1"')
        tall = [10, 26, 15, 30, 8]
        highest = 7 if flat else max(tall)
        for i in range(5):
            x, w = x0 + 34 + i * 74, 44
            f.rect(x, 152, w, 20, "f-seq", 0, 'stroke-width="1.3"')
            if flat:
                f.rect(x, 145, w, 7, "f-gold", 0, 'stroke-width="1.3"')
            else:
                f.raw(f'<path d="M{x},152 Q{x + w / 2},{152 - 2 * tall[i]:g} {x + w},152 Z" class="f-gold" stroke-width="1.3"/>')
            f.rect(x + 4, 152 - highest - 11, w - 8, 9, "b-io", 1)      # 芯片的脚
        top = 152 - highest - 11
        f.rect(x0 + 24, top - 40, 358, 40, "f-box", 5, 'stroke-width="1.4"')
        f.text(x0 + 203, top - 20, "芯片", 13, "f-ink2")
        f.text(x0 + 203, 216, sub, 12.5, "f-ink2")
    f.text(214, 187, "板材", 12)
    f.wire((362, 121), "v", 144, role="hot", width=1.8, both=True)
    f.text(362, 187, "悬空了", 12.5, "t-hot", weight=700)
    return f


# ───────────────────────── 5 拼板 ─────────────────────────
@fig("pcb_panel")
def panel():
    f = Fig(860, 282)
    # 左：六块 count4 拼成一块，V 割
    x0, y0, s = 20, 34, 3.0
    f.text(x0 + 126, 14, "六块拼一块：84 × 84 mm", 14, weight=700)
    for j in range(3):
        for i in range(2):
            f.rect(x0 + i * 42 * s, y0 + j * 28 * s, 42 * s, 28 * s, "f-mem", 0, 'stroke-width="0"')
            f.text(x0 + (i + .5) * 42 * s, y0 + (j + .5) * 28 * s, "count4", 13, "f-ink2", mono=True)
    for i in range(1, 2):
        f.line(x0 + i * 42 * s, y0 - 8, x0 + i * 42 * s, y0 + 84 * s - 8 + 8, "hot", 2, dash=True)
    for j in range(1, 3):
        f.line(x0 - 8, y0 + j * 28 * s, x0 + 84 * s + 8, y0 + j * 28 * s, "hot", 2, dash=True)
    # 中：V 割的截面
    cx, y = 430, 96
    f.text(cx, 14, "V 割：上下各划一刀，留一点不断", 14, weight=700)
    h, web = 86, 26
    d = (h - web) / 2
    half = d * 0.222 * 1.6                                             # 角画大了 1.6 倍，不然看不清
    poly(f, [(cx - 122, y), (cx - half, y), (cx, y + d), (cx + half, y), (cx + 122, y), (cx + 122, y + h), (cx + half, y + h), (cx, y + h - d), (cx - half, y + h), (cx - 122, y + h)], "f-mem", 'stroke-width="1.5"')
    f.text(cx - 66, y + h / 2, "这一块", 13)
    f.text(cx + 66, y + h / 2, "那一块", 13)
    f.text(cx, y - 22, "25°", 12.5, "t-hot", weight=700)
    f.wire((cx, y + h + 34), "v", y + h - d + 3, role="hot", width=1.6)
    f.text(cx, y + h + 46, "留下的连着，用手一掰就断", 12.5, "t-hot")
    # 右：邮票孔
    x1 = 620
    f.text(x1 + 112, 14, "邮票孔：外形弯曲的板用它", 14, weight=700)
    f.rect(x1, 40, 224, 62, "f-mem", 0, 'stroke-width="1.5"')
    f.rect(x1, 142, 224, 62, "f-mem", 0, 'stroke-width="1.5"')
    f.rect(x1 + 72, 101, 80, 42, "f-mem", 0, 'stroke-width="0"')
    for yy in (104, 140):
        for i in range(6):
            f.raw(f'<circle cx="{x1 + 79 + i * 13.2:g}" cy="{yy}" r="4" class="b-paper"/>')
    f.text(x1 + 36, 122, "铣空", 12.5, "f-ink2")
    f.text(x1 + 188, 122, "铣空", 12.5, "f-ink2")
    f.text(x1 + 112, 122, "桥", 12.5)
    f.text(x1 + 112, 70, "这一块", 13)
    f.text(x1 + 112, 174, "那一块", 13)
    f.text(x1 + 112, 226, "桥上钻一排小孔，像邮票的边，掰得断", 12.5, "t-hot")
    return f
