"""silicon 一章的手绘图。约定：电子、N 型用蓝（comb），空穴、P 型用橙（seq），栅极用金（gold），氧化层用灰（io）。
圆点是能动的载流子，方块是钉死在晶格里的杂质离子。"""
from figlib import Fig
from reg import fig


def electron(f, x, y, r=6.5):
    f.raw(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" class="b-comb"/>')
    f.raw(f'<rect x="{x - r * 0.5:g}" y="{y - 0.8:g}" width="{r:g}" height="1.6" class="b-paper"/>')


def hole(f, x, y, r=6.5):
    f.raw(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" class="b-paper s-seq" stroke-width="2.2"/>')


def ion(f, x, y, sign, s=13):
    """钉住的离子：+ 是给出了一个电子的施主，− 是多拿了一个电子的受主。"""
    role = "comb" if sign == "+" else "seq"
    f.rect(x - s / 2, y - s / 2, s, s, f"f-{role}", 2, 'stroke-width="1.2"')
    f.line(x - s * 0.28, y, x + s * 0.28, y, role=role, width=1.5)
    if sign == "+":
        f.line(x, y - s * 0.28, x, y + s * 0.28, role=role, width=1.5)


# ───────────────────────── 1 共价键：纯硅、掺磷、掺硼 ─────────────────────────
def lattice(f, x0, y0, middle="Si", role="io", broken=None):
    """4 x 3 个原子，每两个邻居之间一根键，键上两个电子。broken：(列, 行, 'h' 或 'v')，这根键上缺一个。"""
    dx, dy = 62, 58
    for r in range(3):
        for c in range(4):
            x, y = x0 + c * dx, y0 + r * dy
            for kind, xb, yb in (("h", x + dx, y), ("v", x, y + dy)):
                if (kind == "h" and c == 3) or (kind == "v" and r == 2):
                    continue
                f.line(x, y, xb, yb, role="io", width=1.2)
                mx, my = (x + xb) / 2, (y + yb) / 2
                ox, oy = (5, 0) if kind == "h" else (0, 5)
                f.raw(f'<circle cx="{mx - ox:g}" cy="{my - oy:g}" r="3" class="b-io"/>')
                if (c, r, kind) != broken:
                    f.raw(f'<circle cx="{mx + ox:g}" cy="{my + oy:g}" r="3" class="b-io"/>')
                else:
                    hole(f, mx + ox, my + oy, 5)
    for r in range(3):
        for c in range(4):
            x, y, mid = x0 + c * dx, y0 + r * dy, (c, r) == (1, 1)
            f.raw(f'<circle cx="{x:g}" cy="{y:g}" r="14" class="f-{role if mid else "io"}" stroke-width="1.5"/>')
            odd = mid and middle != "Si"
            f.text(x, y, middle if odd else "Si", 12, f"t-{role}" if odd else "f-ink2", weight=700 if odd else None)
    return x0 + dx, y0 + dy


@fig("silicon_bond")
def bond():
    f = Fig(860, 252)
    for x, title, sub in ((42, "纯硅", "偶尔有一个电子挣脱，留下一个空位"), (334, "掺一个磷", "五个价电子，多出来的那个没有键可以进"), (626, "掺一个硼", "三个价电子，有一根键缺一个")):
        f.text(x + 93, 18, title, 14, "f-ink", weight=700)
        f.text(x + 93, 236, sub, 12, "f-ink2")
    lattice(f, 42, 62, broken=(1, 0, "h"))
    f.wire((146, 56), "to", 176, 36, role="comb", dash=True, width=1.5)
    electron(f, 184, 32)
    f.text(196, 32, "电子", 12, "t-comb", anchor="start", weight=700)
    f.text(126, 40, "空穴", 12, "t-seq", anchor="end", weight=700)
    x, y = lattice(f, 334, 62, "P", "comb")
    f.wire((x + 12, y + 10), "to", x + 27, y + 24, role="comb", width=1.5)
    electron(f, x + 34, y + 30)
    f.text(x + 34, y + 86, "磷原子留在原地，带正电", 12, "t-comb", weight=650)
    x, y = lattice(f, 626, 62, "B", "seq", broken=(1, 1, "h"))
    f.text(x + 34, y + 86, "空位被补上以后，硼带负电", 12, "t-seq", weight=650)
    return f


# ───────────────────────── 2 空穴怎样走 ─────────────────────────
@fig("silicon_hole")
def moving_hole():
    f = Fig(860, 196)
    x0, y0, dx = 190, 34, 84
    for r, gap in enumerate((1, 2, 3)):
        y = y0 + r * 50
        f.text(20, y, ("开始", "右边的电子填进来", "再来一次")[r], 12.5, "f-ink2", anchor="start")
        for c in range(7):
            x = x0 + c * dx
            f.rect(x - 24, y - 15, 48, 30, "f-io", 6, 'stroke-width="1.1"')
            if c == gap:
                hole(f, x, y, 8)
            else:
                electron(f, x, y, 7)
        if r < 2:
            a, b = x0 + (gap + 1) * dx, x0 + gap * dx
            f.wire((a - 6, y + 17), "to", b + 10, y + 32, role="comb", width=1.7)
    f.wire((x0 + dx, 176), "h", x0 + 3 * dx, role="seq", width=2)
    f.text(x0 + 3 * dx + 12, 176, "空位往右走了两格；电场下看，它就像一个带正电的粒子", 12.5, "t-seq", anchor="start", weight=650)
    return f


# ───────────────────────── 3 两层楼：能带 ─────────────────────────
@fig("silicon_bands")
def bands():
    f = Fig(860, 344)
    base, scale = 246, 62                         # 下层的天花板在 y = base，1 eV 画 62 像素
    f.text(20, 20, "能量往上越高", 12, "f-ink2", anchor="start")
    cols = (("金属", None, "一层楼没坐满"), ("锗", 0.66, "缝 0.66 eV"), ("硅", 1.12, "缝 1.12 eV"), ("二氧化硅", 9.0, "缝约 9 eV"))
    for k, (name, gap, sub) in enumerate(cols):
        x = 30 + k * 128
        w = 96
        if gap is None:
            f.rect(x, base - 150, w, 206, "f-io", 4, 'stroke-width="1.3"')
            f.rect(x, base - 70, w, 126, "f-comb", 4, 'stroke-width="1.3"')
            f.text(x + w / 2, base - 110, "空位", 12, "f-ink2")
            f.text(x + w / 2, base - 8, "坐满的", 12, "t-comb", weight=650)
        else:
            top = base - min(gap * scale, 176)
            f.rect(x, base, w, 56, "f-comb", 4, 'stroke-width="1.3"')
            f.text(x + w / 2, base + 28, "楼下，坐满", 12, "t-comb", weight=650)
            f.rect(x, top - 34, w, 34, "f-io", 4, 'stroke-width="1.3"')
            f.text(x + w / 2, top - 17, "楼上，空着", 12, "f-ink2")
            if gap < 5:
                f.wire((x + 14, base - 3), "v", top + 3, role="hot", both=True, width=1.5)
            else:                                 # 9 eV 画不下，中间断开
                f.line(x + 14, base - 4, x + 14, top + 74, role="hot", width=1.5)
                f.line(x + 14, top + 62, x + 14, top + 4, role="hot", width=1.5)
                f.line(x + 6, top + 77, x + 22, top + 71, role="hot", width=1.4)
                f.line(x + 6, top + 65, x + 22, top + 59, role="hot", width=1.4)
        f.text(x + w / 2, 322, name, 13.5, "f-ink", weight=700)
        f.text(x + w / 2 + (10 if gap else 0), 284 + 22 if gap is None else base - (gap * scale / 2 if gap < 5 else 24), sub if gap else "", 12, "t-hot", weight=650)
    # 右：硅的两层楼放大，杂质的位置
    x, w, y1, y2 = 590, 236, 96, 246
    f.rect(x, y2, w, 56, "f-comb", 4, 'stroke-width="1.3"')
    f.rect(x, y1 - 48, w, 48, "f-io", 4, 'stroke-width="1.3"')
    f.text(x + w / 2, y2 + 32, "价带", 12.5, "t-comb", weight=700)
    f.text(x + w / 2, y1 - 28, "导带", 12.5, "f-ink2", weight=700)
    f.line(x + 14, y1 + 14, x + 92, y1 + 14, role="comb", width=2.4)
    electron(f, x + 34, y1 + 14, 6)
    f.wire((x + 34, y1 + 5), "v", y1 - 9, role="comb", width=1.6)
    f.text(x + 100, y1 + 16, "磷：只差 0.044 eV", 12, "t-comb", anchor="start", weight=650)
    f.line(x + 14, y2 - 14, x + 92, y2 - 14, role="seq", width=2.4)
    f.wire((x + 60, y2 + 10), "v", y2 - 9, role="comb", width=1.6)
    hole(f, x + 60, y2 + 16, 6)
    f.text(x + 100, y2 - 16, "硼：只差 0.045 eV", 12, "t-seq", anchor="start", weight=650)
    f.wire((x + w - 16, y2 - 3), "v", y1 + 3, role="hot", both=True, width=1.5)
    f.text(x + w - 24, (y1 + y2) / 2, "1.12 eV", 12, "t-hot", anchor="end", weight=650)
    f.text(x + w / 2, 322, "硅里的杂质（靠边的两条短线）", 13, "f-ink", weight=700)
    f.line(562, 30, 562, 330, role="io", width=1, dash=True)
    return f


# ───────────────────────── 4 一格的账 ─────────────────────────
@fig("silicon_cell")
def cell():
    f = Fig(860, 262)
    xs, y = (150, 400, 650), 92
    f.rect(275, 40, 250, 104, "f-gold", 6, 'stroke-width="1.3" stroke-dasharray="6 4"')
    f.text(400, 24, "第 i 个点管的这一段", 12.5, "t-gold", weight=700)
    f.line(40, y, 820, y, role="io", width=1.4)
    for k, x in enumerate(xs):
        f.dot(x, y, "ink", 5)
        f.text(x, y + 24, ("点 i−1", "点 i", "点 i+1")[k], 12.5, "f-ink", weight=650)
    for x, s in ((275, "左边进来"), (525, "右边出去")):
        f.wire((x - 34, y - 26), "h", x + 34, role="data", width=2)
        f.wire((x - 34, y - 10), "h", x + 34, role="comb", width=2)
    f.text(212, y - 26, "电场线", 12, "t-data", anchor="end", weight=650)
    f.text(212, y - 10, "电子", 12, "t-comb", anchor="end", weight=650)
    f.text(588, y - 26, "电场线", 12, "t-data", anchor="start", weight=650)
    f.text(588, y - 10, "电子", 12, "t-comb", anchor="start", weight=650)
    f.box(40, 172, 370, 72, "电势的账", "进来的电场线 − 出去的 + 这一段里的电荷 = 0", role="data", size=14)
    f.box(450, 172, 370, 72, "电子的账（空穴一样）", "进来的 − 出去的 − 和空穴碰面消失的 = 0", role="comb", size=14)
    return f


# ───────────────────────── 5 MOS 电容的四种状态 ─────────────────────────
@fig("silicon_states")
def states():
    f = Fig(860, 316)
    data = (("堆积", "栅压 −1.8 V", "空穴被吸到表面"), ("平带", "栅压 −1.0 V", "处处和掺杂一样"), ("耗尽", "栅压 0 V", "空穴被推走，剩下负离子"), ("反型", "栅压 1 V", "表面攒起一层电子"))
    for k, (name, volt, sub) in enumerate(data):
        x, w = 12 + k * 214, 194
        f.text(x + w / 2, 16, name, 14, "f-ink", weight=700)
        f.text(x + w / 2, 36, volt, 12, "f-ink2")
        f.rect(x, 52, w, 34, "f-gold", 4, 'stroke-width="1.4"')
        f.rect(x, 86, w, 12, "f-io", 0, 'stroke-width="1.1"')
        f.rect(x, 98, w, 176, "f-seq", 4, 'stroke-width="1.2" fill-opacity=".45"')
        f.text(x + w / 2, 294, sub, 12, "f-ink2")
        clear = (0, 0, 74, 107)[k]                # 耗尽层画多深
        if clear:
            f.line(x + 4, 98 + clear, x + w - 4, 98 + clear, role="io", dash=True, width=1.4)
        for r in range(5):
            for c in range(6):
                px, py = x + 17 + c * 31, 122 + r * 33
                ion(f, px, py, "−", 12)
                if py > 98 + clear:
                    hole(f, px + 14, py + 13 if r < 4 else py + 11, 4.8)
        if k == 0:
            for c in range(9):
                hole(f, x + 18 + c * 20, 104, 4.6)
        if k == 3:
            for c in range(12):
                electron(f, x + 14 + c * 15.2, 104, 4.8)
        n = (5, 0, 4, 9)[k]                       # 栅极上的电荷和硅里的一样多，符号相反
        for c in range(n):
            px = x + w / 2 + (c - (n - 1) / 2) * 20
            f.line(px - 4.5, 74, px + 4.5, 74, role="gold", width=2)
            if k > 1:
                f.line(px, 69.5, px, 78.5, role="gold", width=2)
    return f


# ───────────────────────── 6 两头多掺的一点 ─────────────────────────
@fig("silicon_halo")
def halo():
    f = Fig(860, 232)

    def device(x, w, name, sub):
        y, lead = 92, 66
        f.rect(x - lead - 10, y, w + 2 * lead + 20, 104, "f-seq", 4, 'stroke-width="1.2" fill-opacity=".35"')
        for s, cx in ((1, x), (-1, x + w)):       # 掺浓的两小块，贴着源极和漏极
            f.raw(f'<ellipse cx="{cx + s * 8:g}" cy="{y + 32:g}" rx="34" ry="34" class="f-hot" stroke-width="1.2"/>')
        f.rect(x - lead, y, lead, 46, "f-comb", 6, 'stroke-width="1.4"')
        f.rect(x + w, y, lead, 46, "f-comb", 6, 'stroke-width="1.4"')
        f.text(x - lead / 2, y + 24, "源极", 12, "t-comb", weight=700)
        f.text(x + w + lead / 2, y + 24, "漏极", 12, "t-comb", weight=700)
        f.rect(x, y - 7, w, 7, "f-io", 0, 'stroke-width="1"')
        f.rect(x, y - 37, w, 30, "f-gold", 3, 'stroke-width="1.4"')
        f.text(x + w / 2, y - 22, "栅极", 12, "t-gold", weight=700)
        f.text(x + w / 2, 20, name, 13.5, "f-ink", weight=700)
        f.text(x + w / 2, 214, sub, 12, "f-ink2")

    device(100, 380, "长沟道", "浓的两小块只占一点点，阈值由中间的大片决定")
    device(666, 84, "短沟道", "两小块快要碰到一起，整条沟道都算浓的")
    f.text(290, 122, "中间：掺得少", 12, "t-seq", weight=650)
    return f
