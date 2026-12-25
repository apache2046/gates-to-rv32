"""从晶体管到逻辑门：手绘图。"""
import math

from figlib import Fig, tw
from reg import fig

GRAY = {1: [0, 1], 2: [0, 1, 3, 2]}


# ───────────────────────── 几个共用的零件 ─────────────────────────
def rails(f, x1, x2, y_hi, y_lo, names=True):
    """上下两条电源线。"""
    f.line(x1, y_hi, x2, y_hi, role="data", width=2.8)
    f.line(x1, y_lo, x2, y_lo, role="io", width=2.8)
    if names:
        f.text(x1 - 8, y_hi, "电源 1", 11.5, "t-data", anchor="end", weight=700)
        f.text(x1 - 8, y_lo, "地 0", 11.5, "t-io", anchor="end", weight=700)


def glabel(f, t, s, size=13, role=None):
    """晶体管栅极旁边的信号名。"""
    f.text(t["g"][0] - 5, t["g"][1], s, size, f"t-{role}" if role else "f-ink", anchor="end", mono=True, weight=700)


def kmap(f, x, y, names, vals, groups=(), cw=40, ch=34, idx=False, size=15, titles=True):
    """卡诺图。names 从高位到低位；vals 按行号给出 '0' '1' 'x'；groups 是 (mask, val, 角色)。返回 {行号: 格子中心}。"""
    n = len(names)
    rb, cb = n // 2, n - n // 2
    rows, cols = GRAY[rb], GRAY[cb]
    if titles:
        f.text(x + len(cols) * cw / 2, y - 27, " ".join(names[rb:]), 12.5, "f-ink2", mono=True, weight=700)
        f.text(x - 25, y - 12, " ".join(names[:rb]), 12.5, "f-ink2", mono=True, weight=700)
        for j, c in enumerate(cols):
            f.text(x + (j + .5) * cw, y - 10, f"{c:0{cb}b}", 11.5, "f-dim", mono=True, weight=600)
        for i, r in enumerate(rows):
            f.text(x - 8, y + (i + .5) * ch, f"{r:0{rb}b}", 11.5, "f-dim", anchor="end", mono=True, weight=600)
    at = {}
    for i, r in enumerate(rows):
        for j, c in enumerate(cols):
            k = r << cb | c
            f.rect(x + j * cw, y + i * ch, cw, ch, "f-paper", 0, 'stroke-width="1"')
            v = vals[k]
            cls = {"1": "f-ink", "0": "f-dim", "x": "t-gold"}[v]
            f.text(x + (j + .5) * cw, y + (i + .5) * ch, v, size, cls, mono=True, weight=700 if v != "0" else 500)
            at[k] = (x + (j + .5) * cw, y + (i + .5) * ch)

    def runs(order, mask, val):
        on = [(g & mask) == val for g in order]
        segs, a = [], None
        for i in range(len(order) + 1):
            if i < len(order) and on[i]:
                a = i if a is None else a
            elif a is not None:
                segs.append([a, i - 1, False, False])
                a = None
        if len(segs) == 2:                            # 首尾相连：断成两段，断口朝外
            segs[0][2] = segs[1][3] = True
        return segs
    for gi, (mask, val, role) in enumerate(groups):
        ins = 3.5 + 3.2 * (gi % 4)
        for a, b, oa, ob in runs(rows, mask >> cb, val >> cb):
            for c, d, oc, od in runs(cols, mask & (1 << cb) - 1, val & (1 << cb) - 1):
                x1, x2 = x + c * cw + (-9 if oc else ins), x + (d + 1) * cw - (-9 if od else ins)
                y1, y2 = y + a * ch + (-9 if oa else ins), y + (b + 1) * ch - (-9 if ob else ins)
                q, p = 9, ""
                top, bot, lef, rig = not oa, not ob, not oc, not od
                xa, xb = x1 + q if lef else x1, x2 - q if rig else x2
                ya, yb = y1 + q if top else y1, y2 - q if bot else y2
                p += f"M{xa:g},{y1:g} H{xb:g} " if top else ""
                p += f"M{xa:g},{y2:g} H{xb:g} " if bot else ""
                p += f"M{x1:g},{ya:g} V{yb:g} " if lef else ""
                p += f"M{x2:g},{ya:g} V{yb:g} " if rig else ""
                for ok, cx, cy, sx, sy in ((top and lef, x1, y1, 1, 1), (top and rig, x2, y1, -1, 1), (bot and lef, x1, y2, 1, -1), (bot and rig, x2, y2, -1, -1)):
                    if ok:
                        p += f"M{cx:g},{cy + sy * q:g} Q{cx:g},{cy:g} {cx + sx * q:g},{cy:g} "
                f.raw(f'<rect x="{x1:g}" y="{y1:g}" width="{x2 - x1:g}" height="{y2 - y1:g}" rx="9" class="b-{role}" opacity=".11"/>')
                f.raw(f'<path d="{p}" class="b-none s-{role}" stroke-width="2.3" stroke-linecap="round"/>')
    if idx:
        for k, (cx, cy) in at.items():
            f.text(cx - cw / 2 + 5, cy - ch / 2 + 9, str(k), 9.5, "f-dim", anchor="start", mono=True, over=True,
                   extra='style="paint-order:stroke;stroke:var(--fig-bg);stroke-width:3px;stroke-linejoin:round"')
    return at


def pieces(f, x, y, parts, size=13.5):
    """一行式子，分段上色：[(文字, 角色或 None), …]，从 x 开始往右排。"""
    for t, role in parts:
        f.text(x, y, t, size, f"t-{role}" if role else "f-ink", anchor="start", mono=True, weight=700, extra='xml:space="preserve"', over=True)
        x += tw(t, size, True)


def bubble(f, x, y, role="comb", r=3.7):
    f.raw(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" class="f-{role}" stroke-width="1.6"/>')


# ───────────────────────── 1 电压 ─────────────────────────
@fig("gates_ladder")
def ladder():
    f = Fig(840, 182)
    steps = [("电压", "高或低", "io", 100), ("晶体管", "受控制的开关", "io", 118), ("逻辑门", "与、或、非", "comb", 118), ("触发器", "记住一位", "seq", 104),
             ("RTL", "寄存器 + 组合逻辑", "ctl", 150), ("处理器", "执行指令", "mem", 104)]
    gap = (840 - 16 - sum(s[3] for s in steps)) / 5
    x, bs = 8.0, []
    for name, sub, role, w in steps:
        bs.append(f.box(x, 62, w, 58, name, sub, role=role, size=15))
        x += w + gap
    for a, b in zip(bs, bs[1:]):
        f.wire(a.r, "h", b.x)
    f.brace(bs[0].x, bs[2].x2, 52, "这一章", up=True, role="comb", size=13)
    f.brace(bs[3].x, bs[3].x2, 52, "下一章", up=True, role="seq", size=13)
    f.brace(bs[4].x, bs[5].x2, 52, "以后写代码，一直站在这一层", up=True, role="ctl", size=13)
    f.text(420, 156, "每往上一层，就把下面那层的细节藏起来。写 RTL 时不用想晶体管，但知道下面是什么，很多规矩就不必死记。", 12.5, "f-ink2")
    return f


def _noise(t):
    return 12 * math.sin(t * .23 + .6) + 8 * math.sin(t * .57 + 2) + 6 * math.sin(t * 1.13 + 4.2)


@fig("gates_noise")
def noise():
    f = Fig(840, 306)
    top, bot = 50, 240
    # 左：十档
    x0, x1 = 62, 396
    f.text((x0 + x1) / 2, 20, "把电压分成 10 档，一根线送一个 0 – 9", 14, "f-ink", weight=700)
    h = (bot - top) / 10
    for k in range(10):
        y = bot - (k + 1) * h
        f.rect(x0, y, x1 - x0, h, "f-gold" if k == 6 else "f-paper", 0, 'stroke-width=".8"')
        f.text(x0 - 9, y + h / 2, str(k), 11.5, "t-gold" if k == 6 else "f-dim", anchor="end", mono=True, weight=700 if k == 6 else 500)
    yc = bot - 6.5 * h
    pts = " ".join(f"{x0 + i * 2:g},{yc + _noise(i * 2 * .35):.1f}" for i in range(int((x1 - x0) / 2) + 1))
    f.line(x0, yc, x1, yc, role="io", dash=True, width=1.4)
    f.raw(f'<polyline points="{pts}" class="b-none s-hot" stroke-width="2" stroke-linejoin="round"/>')
    f.text((x0 + x1) / 2, 264, "发出去的是 6（虚线），叠上噪声之后，", 12.5, "f-ink2")
    f.text((x0 + x1) / 2, 284, "收到的一会儿像 5，一会儿像 7", 12.5, "t-hot", weight=650)
    # 右：两档
    x0, x1 = 474, 814
    f.text((x0 + x1) / 2, 20, "只分两档，一根线送一个 0 或 1", 14, "f-ink", weight=700)
    f.rect(x0, top, x1 - x0, 62, "f-data", 0, 'stroke="none"')
    f.rect(x0, bot - 62, x1 - x0, 62, "f-io", 0, 'stroke="none"')
    f.rect(x0, top, x1 - x0, bot - top, "f-plain", 0)
    f.text(x0 - 8, top + 31, "认作 1", 11.5, "t-data", anchor="end", weight=700)
    f.text(x0 - 8, bot - 31, "认作 0", 11.5, "t-io", anchor="end", weight=700)
    f.text(x0 - 8, (top + bot) / 2, "隔离带", 11.5, "f-dim", anchor="end")
    bits, w = "10110", (x1 - x0) / 5
    hi, lo = top + 29, bot - 29
    clean, dirty = [], []
    for i in range(int((x1 - x0) / 2) + 1):
        px = i * 2
        k = min(int(px / w), 4)
        lev = hi if bits[k] == "1" else lo
        into = px - k * w
        if k and bits[k] != bits[k - 1] and into < 10:             # 翻转要花一点时间
            prev = hi if bits[k - 1] == "1" else lo
            lev = prev + (lev - prev) * into / 10
        clean.append(f"{x0 + px:g},{lev:.1f}")
        dirty.append(f"{x0 + px:g},{lev + _noise(px * .35):.1f}")
    f.raw(f'<polyline points="{" ".join(clean)}" class="b-none s-io" stroke-width="1.4" stroke-dasharray="5 4"/>')
    f.raw(f'<polyline points="{" ".join(dirty)}" class="b-none s-hot" stroke-width="2" stroke-linejoin="round"/>')
    for k, b in enumerate(bits):
        f.text(x0 + (k + .5) * w, 264, b, 16, "t-data" if b == "1" else "t-io", mono=True, weight=700)
    f.text((x0 + x1) / 2, 288, "同样大的噪声，读出来一个也没错", 12.5, "t-mem", weight=650)
    return f


# ───────────────────────── 2 晶体管 ─────────────────────────
@fig("gates_fet")
def fet():
    f = Fig(840, 236)
    f.text(212, 20, "N 管：栅极为 1 时导通", 15, "f-ink", weight=700)
    f.text(628, 20, "P 管：栅极为 0 时导通（栅极上有个小圆圈）", 15, "f-ink", weight=700)
    f.line(420, 12, 420, 224, role="line", width=1.2)
    for i, (kind, g) in enumerate([("n", 0), ("n", 1), ("p", 0), ("p", 1)]):
        x0 = 12 + i * 208
        on = (g == 1) == (kind == "n")
        f.rect(x0, 42, 192, 146, "f-paper", 10, 'stroke-width="1"')
        t = f.fet(kind, x0 + 92, 116, s=1.25, on=on)
        f.text(t["g"][0] - 6, 116, str(g), 18, "t-data" if g else "t-io", anchor="end", mono=True, weight=700)
        if i == 0:
            f.text(x0 + 34, 92, "栅极", 11.5, "f-ink2")
        # 等效的开关
        sx, r = x0 + 152, "mem" if on else "io"
        f.line(sx, 66, sx, 96, role=r, width=2.4 if on else 1.8)
        f.line(sx, 136, sx, 166, role=r, width=2.4 if on else 1.8)
        f.line(sx, 136, sx if on else sx + 20, 96 if on else 102, role=r, width=2.8)
        f.dot(sx, 136, r, 3.6)
        f.dot(sx, 96, r, 3.6)
        f.text(x0 + 122, 116, "=", 16, "f-dim")
        f.text(x0 + 96, 210, f"栅极 = {g}：" + ("导通" if on else "断开"), 13.5, "t-mem" if on else "f-ink2", weight=700)
    return f


# ───────────────────────── 3 反相器、与非、或非 ─────────────────────────
@fig("gates_inv")
def inv():
    f = Fig(840, 300)
    for k, a in enumerate((0, 1)):
        x = 200 + k * 300
        rails(f, x - 78, x + 62, 48, 256, names=k == 0)
        p, n = f.fet("p", x, 100, on=a == 0), f.fet("n", x, 204, on=a == 1)
        y = 1 - a
        hot = {True: ("data", 3.2), False: ("io", 2)}
        f.line(x, 48, *p["t"], role="data", width=3.2 if a == 0 else 2)
        f.line(*n["b"], x, 256, role="io", width=3.2 if a == 1 else 2)
        f.line(*p["b"], *n["t"], role=hot[y == 1][0], width=3.2)
        f.dot(x, 152, "data" if y else "io", 4)
        f.wire((x, 152), "h", x + 62, role="data" if y else "io", width=3)
        f.text(x + 70, 152, f"y = {y}", 15, "t-data" if y else "t-io", anchor="start", mono=True, weight=700)
        f.wire(p["g"], "h", x - 52, "v", n["g"][1], "h", n["g"][0], role="data" if a else "io", width=2, arrow=False, radius=0)
        f.wire((x - 78, 152), "h", x - 52, role="data" if a else "io", width=2, arrow=False)
        f.text(x - 84, 152, f"a = {a}", 15, "t-data" if a else "t-io", anchor="end", mono=True, weight=700)
        f.text(x + 14, 100, "P 通" if a == 0 else "P 断", 12, "t-mem" if a == 0 else "f-dim", anchor="start", weight=700)
        f.text(x + 14, 204, "N 通" if a == 1 else "N 断", 12, "t-mem" if a == 1 else "f-dim", anchor="start", weight=700)
        f.text(x - 6, 282, "上面通：y 接电源" if a == 0 else "下面通：y 接地", 13, "f-ink2", weight=650)
    g = f.gate("not", 706, 62, s=1.25)
    f.line(686, g["a"][1], *g["a"])
    f.line(*g["o"], 784, g["o"][1])
    f.text(678, g["a"][1], "a", 14, "f-ink", anchor="end", mono=True, weight=700)
    f.text(791, g["o"][1], "y", 14, "f-ink", anchor="start", mono=True, weight=700)
    f.text(735, 128, "画原理图时的符号", 12, "f-ink2")
    f.grid(691, 160, [["a", "y"], ["0", "1"], ["1", "0"]], [44, 44], rh=26, size=14, mono=True)
    return f


@fig("gates_nandnor")
def nandnor():
    f = Fig(840, 352)
    for k, (kind, title, expr) in enumerate((("nand", "与非门 NAND", "~(a & b)"), ("nor", "或非门 NOR", "~(a | b)"))):
        ox = k * 424
        f.text(ox + 206, 18, title, 15, "f-ink", weight=700)
        f.text(ox + 206, 40, "y = " + expr, 13, "t-comb", mono=True, weight=650)
        rails(f, ox + 62, ox + 262, 66, 314)
        par, ser = ("p", "n") if kind == "nand" else ("n", "p")
        xc, xa, xb = ox + 172, ox + 128, ox + 216
        up_ser, up_par = kind == "nor", kind == "nand"
        yy = 194 if up_ser else 160                                    # 输出点的高度
        if up_par:
            ta, tb = f.fet("p", xa, 108), f.fet("p", xb, 108)
            for t in (ta, tb):
                f.line(t["t"][0], 66, *t["t"])
            f.wire(ta["b"], "v", yy - 14, "h", xb, "v", tb["b"][1], arrow=False, radius=0)
            f.line(xc, yy - 14, xc, yy)
            na, nb = f.fet("n", xc, 206), f.fet("n", xc, 262)
            f.line(*na["b"], *nb["t"])
            f.line(xc, yy, *na["t"])
            f.line(*nb["b"], xc, 314)
            ser_t, par_t = (na, nb), (ta, tb)
        else:
            pa, pb = f.fet("p", xc, 100), f.fet("p", xc, 156)
            f.line(xc, 66, *pa["t"])
            f.line(*pa["b"], *pb["t"])
            f.line(*pb["b"], xc, yy)
            ta, tb = f.fet("n", xa, 258), f.fet("n", xb, 258)
            f.line(xc, yy, xc, 214)
            f.wire(ta["t"], "v", 214, "h", xb, "v", tb["t"][1], arrow=False, radius=0)
            for t in (ta, tb):
                f.line(*t["b"], t["b"][0], 314)
            ser_t, par_t = (pa, pb), (ta, tb)
        for t, s in zip(ser_t + par_t, "abab"):
            glabel(f, t, s)
        f.dot(xc, yy)
        f.wire((xc, yy), "h", ox + 276)
        f.text(ox + 284, yy, "y", 14, "f-ink", anchor="start", mono=True, weight=700)
        f.text(ox + 262, 108 if up_par else 262, "并联", 12.5, "t-ctl", anchor="start", weight=700)
        f.text(ox + 206, 234 if up_par else 128, "串联", 12.5, "t-ctl", anchor="start", weight=700)
        rows = [["a", "b", "y"]] + [[str(a), str(b), (str(1 - (a & b if kind == "nand" else a | b)), "gold" if (a & b == 1 if kind == "nand" else a | b == 0) else "paper")]
                                    for a in (0, 1) for b in (0, 1)]
        f.grid(ox + 314, 122 if up_par else 98, rows, [28, 28, 30], rh=24, size=13, mono=True)
        f.text(ox + 206, 338, "两个 N 管都通，才拉到 0" if kind == "nand" else "两个 P 管都通，才拉到 1", 12.5, "f-ink2", weight=650)
    f.line(420, 12, 420, 340, role="line", width=1.2)
    return f


@fig("gates_aoi")
def aoi():
    f = Fig(840, 404)
    f.badge(26, 28, "1", role="ctl")
    f.text(46, 28, "把式子写成 ~(…) 的样子", 14, "f-ink", anchor="start", weight=700)
    f.text(46, 54, "y = ~( (a & b) | c )", 15, "t-comb", anchor="start", mono=True, weight=700)
    f.badge(26, 98, "2", role="ctl")
    f.text(46, 98, "下半边用 N 管，照着括号里搭", 14, "f-ink", anchor="start", weight=700)
    f.text(46, 122, "& 是串联：两个都通才算通", 13, "f-ink2", anchor="start")
    f.text(46, 144, "| 是并联：有一个通就算通", 13, "f-ink2", anchor="start")
    f.text(46, 166, "a、b 串起来，再和 c 并排", 13, "t-ctl", anchor="start", weight=650)
    f.badge(26, 210, "3", role="ctl")
    f.text(46, 210, "上半边用 P 管，串联和并联对调", 14, "f-ink", anchor="start", weight=700)
    f.text(46, 234, "a、b 并排，再和 c 串起来", 13, "t-ctl", anchor="start", weight=650)
    f.badge(26, 278, "4", role="ctl")
    f.text(46, 278, "数一数：每个字母出现一次，就是", 14, "f-ink", anchor="start", weight=700)
    f.text(46, 302, "一个 N 管加一个 P 管。3 个字母，6 个晶体管", 13, "f-ink2", anchor="start")
    f.note(170, 358, "这个电路在工艺库里叫 AOI21：\nAnd-Or-Invert，2 个输入相与，1 个直接相或", role="gold", size=12.5)
    # 电路
    ox = 470
    rails(f, ox, ox + 270, 34, 372)
    xl, xr, xm = ox + 86, ox + 176, ox + 131
    pc = f.fet("p", xm, 74)
    pa, pb = f.fet("p", xl, 142), f.fet("p", xr, 142)
    f.line(xm, 34, *pc["t"])
    f.line(*pc["b"], xm, 108)
    f.wire(pa["t"], "v", 108, "h", xr, "v", pb["t"][1], arrow=False, radius=0)
    f.wire(pa["b"], "v", 178, "h", xr, "v", pb["b"][1], arrow=False, radius=0)
    f.line(xm, 178, xm, 214)
    na, nb, nc = f.fet("n", xl, 258), f.fet("n", xl, 316), f.fet("n", xr, 287)
    f.wire(na["t"], "v", 214, "h", xr, "v", nc["t"][1], arrow=False, radius=0)
    f.line(*na["b"], *nb["t"])
    f.line(*nb["b"], xl, 372)
    f.line(*nc["b"], xr, 372)
    for t, s in ((pa, "a"), (pb, "b"), (pc, "c"), (na, "a"), (nb, "b"), (nc, "c")):
        glabel(f, t, s)
    f.dot(xm, 196)
    f.wire((xm, 196), "h", ox + 278)
    f.text(ox + 287, 196, "y", 15, "f-ink", anchor="start", mono=True, weight=700)
    f.group(ox + 28, 116, 176, 54, role="ctl")
    f.text(ox + 212, 142, "a、b 并联", 12.5, "t-ctl", anchor="start", weight=700)
    f.text(xm + 14, 74, "再和 c 串联", 12.5, "t-ctl", anchor="start", weight=700)
    f.group(ox + 28, 228, 82, 118, role="ctl")
    f.text(xl - 8, 359, "a、b 串联", 12.5, "t-ctl", anchor="end", weight=700)
    f.text(xr + 14, 287, "再和 c 并联", 12.5, "t-ctl", anchor="start", weight=700)
    return f


@fig("gates_tg")
def tg():
    f = Fig(840, 266)
    f.text(180, 18, "传输门：P 管和 N 管并肩站", 14.5, "f-ink", weight=700)

    def one(x, y, top, bot, gp, gn, up=True):
        """一个传输门：左 P 右 N，上下两端各连在一起。gp / gn 是两个栅极的名字。"""
        p, n = f.fet("p", x - 32, y), f.fet("n", x + 52, y)
        f.wire(p["t"], "v", y - 34, "h", x + 52, "v", n["t"][1], arrow=False, radius=0)
        f.wire(p["b"], "v", y + 34, "h", x + 52, "v", n["b"][1], arrow=False, radius=0)
        glabel(f, p, gp, 12.5)
        glabel(f, n, gn, 12.5)
        f.line(x + 10, y - 34, x + 10, y - 58)
        f.line(x + 10, y + 34, x + 10, y + 58)
        if top:
            f.text(x + 10, y - 68, top, 14, "f-ink", mono=True, weight=700)
        if bot:
            f.text(x + 10, y + 70, bot, 14, "f-ink", mono=True, weight=700)
    one(130, 128, "a", "y", "~en", "en")
    f.text(222, 108, "en = 1：两个都通，", 13, "f-ink", anchor="start", weight=650)
    f.text(222, 130, "y 就是 a，0 和 1 都送得过去", 13, "f-ink2", anchor="start")
    f.text(222, 158, "en = 0：两个都断，", 13, "f-ink", anchor="start", weight=650)
    f.text(222, 180, "y 和 a 之间没有连接", 13, "f-ink2", anchor="start")
    f.line(452, 14, 452, 250, role="line", width=1.2)
    f.text(648, 18, "两个传输门就是一个二选一", 14.5, "f-ink", weight=700)
    one(556, 112, "a", None, "sel", "~sel")
    one(738, 112, "b", None, "~sel", "sel")
    f.wire((566, 170), "v", 192, "h", 748, "v", 170, arrow=False, radius=0)
    f.wire((657, 192), "v", 222)
    f.dot(657, 192)
    f.text(657, 236, "y", 14, "f-ink", mono=True, weight=700)
    f.text(566, 214, "sel = 0 时左边通", 12, "f-ink2")
    f.text(748, 214, "sel = 1 时右边通", 12, "f-ink2")
    return f


# ───────────────────────── 4 六种门 ─────────────────────────
@fig("gates_six")
def six():
    f = Fig(840, 256)
    fn = {"not": lambda a, b: 1 - a, "and": lambda a, b: a & b, "or": lambda a, b: a | b, "nand": lambda a, b: 1 - (a & b), "nor": lambda a, b: 1 - (a | b),
          "xor": lambda a, b: a ^ b}
    items = [("not", "非 NOT", "~a", "反过来"), ("and", "与 AND", "a & b", "全是 1 才是 1"), ("or", "或 OR", "a | b", "有 1 就是 1"),
             ("nand", "与非 NAND", "~(a & b)", "全是 1 才是 0"), ("nor", "或非 NOR", "~(a | b)", "有 1 就是 0"), ("xor", "异或 XOR", "a ^ b", "不一样才是 1")]
    for k, (kind, name, expr, say) in enumerate(items):
        cx = 70 + 140 * k
        g = f.gate(kind, cx - 26, 16, s=1.13)
        for p in g["i"]:
            f.line(p[0] - 16, p[1], *p)
        f.line(*g["o"], g["o"][0] + 16, g["o"][1])
        f.text(cx, 76, name, 14, "f-ink", weight=700)
        f.text(cx, 98, expr, 13, "t-comb", mono=True, weight=650)
        if kind == "not":
            rows, cw = [["a", "y"], ["0", "1"], ["1", "0"]], [30, 34]
        else:
            vals = [(a, b, fn[kind](a, b)) for a in (0, 1) for b in (0, 1)]
            odd = 1 if sum(v for *_, v in vals) < 2 else 0                # 只出现一次的那个输出值标出来
            rows = [["a", "b", "y"]] + [[str(a), str(b), (str(v), "gold") if kind != "xor" and v == odd or kind == "xor" and v else str(v)] for a, b, v in vals]
            cw = [28, 28, 32]
        f.grid(cx - sum(cw) / 2, 116, rows, cw, rh=21, size=12.5, mono=True)
        f.text(cx, 239, say, 12.5, "f-ink2", weight=650)
    return f


# ───────────────────────── 5 德摩根、只用与非 ─────────────────────────
@fig("gates_demorgan")
def demorgan():
    f = Fig(840, 250)
    rows = [("nand", "or", "~(a & b)", "~a | ~b", "不是“两个都是 1”", "至少有一个是 0"), ("nor", "and", "~(a | b)", "~a & ~b", "不是“有一个是 1”", "两个都是 0")]
    for k, (g1, g2, e1, e2, s1, s2) in enumerate(rows):
        y = 30 + k * 116
        a = f.gate(g1, 96, y, s=1.45)
        b = f.gate(g2, 440, y, s=1.45)
        for g, x in ((a, 60), (b, 398)):
            for p, nm in zip(g["i"], "ab"):
                f.line(x, p[1], *p)
                f.text(x - 7, p[1], nm, 13.5, "f-ink", anchor="end", mono=True, weight=700)
        for p in b["i"]:
            bubble(f, p[0] - 5, p[1], "hot", 5)
        bubble(f, 96 + 46 * 1.45 - 5.6, y + 34 * 1.45 / 2, "hot", 5.2)
        f.line(*a["o"], a["o"][0] + 28, a["o"][1])
        f.line(*b["o"], b["o"][0] + 28, b["o"][1])
        f.text(300, y + 14, "=", 24, "f-ink", weight=700)
        f.text(300, y + 40, "圆圈推过去", 12, "t-hot", weight=650)
        f.text(128, y + 72, e1, 14.5, "t-comb", mono=True, weight=700)
        f.text(473, y + 72, e2, 14.5, "t-comb", mono=True, weight=700)
        f.text(570, y + 12, s1, 13.5, "f-ink", anchor="start", weight=650)
        f.text(570, y + 36, "就是", 12.5, "f-ink2", anchor="start")
        f.text(604, y + 36, s2, 13.5, "f-ink", anchor="start", weight=650)
    f.line(20, 128, 820, 128, role="line", width=1)
    return f


@fig("gates_nandonly")
def nandonly():
    f = Fig(840, 366)
    f.text(420, 16, "三种基本门，都能用与非门凑出来", 14.5, "f-ink", weight=700)
    for i, (t, w) in enumerate((("非：两个输入接在一起", 232), ("与：后面再接一个“非”", 280), ("或：两个输入先取反", 280))):
        x0 = [14, 262, 558][i]
        w = [232, 280, 268][i]
        f.rect(x0, 34, w, 128, "f-paper", 10, 'stroke-width="1"')
        f.text(x0 + w / 2, 146, t, 12.8, "f-ink2", weight=650)
        if i == 0:
            g = f.gate("nand", x0 + 102, 64, s=1.1)
            f.wire((x0 + 44, g["o"][1]), "h", x0 + 74, "v", g["a"][1], "h", g["a"][0], arrow=False)
            f.wire((x0 + 74, g["o"][1]), "v", g["b"][1], "h", g["b"][0], arrow=False)
            f.dot(x0 + 74, g["o"][1])
            f.text(x0 + 36, g["o"][1], "a", 13.5, "f-ink", anchor="end", mono=True, weight=700)
            f.line(*g["o"], x0 + 180, g["o"][1])
            f.text(x0 + 187, g["o"][1], "~a", 13.5, "f-ink", anchor="start", mono=True, weight=700)
        elif i == 1:
            g = f.gate("nand", x0 + 48, 64, s=1.1)
            g2 = f.gate("nand", x0 + 142, 64, s=1.1)
            for p, nm in zip(g["i"], "ab"):
                f.line(x0 + 30, p[1], *p)
                f.text(x0 + 24, p[1], nm, 13.5, "f-ink", anchor="end", mono=True, weight=700)
            f.wire(g["o"], "h", x0 + 122, "v", g2["a"][1], "h", g2["a"][0], arrow=False)
            f.wire((x0 + 122, g["o"][1]), "v", g2["b"][1], "h", g2["b"][0], arrow=False)
            f.dot(x0 + 122, g["o"][1])
            f.line(*g2["o"], x0 + 212, g2["o"][1])
            f.text(x0 + 219, g2["o"][1], "a & b", 13, "f-ink", anchor="start", mono=True, weight=700)
        else:
            ga, gb = f.gate("nand", x0 + 58, 44, s=.86), f.gate("nand", x0 + 58, 92, s=.86)
            g = f.gate("nand", x0 + 146, 64, s=1.1)
            for q, nm, tgt in ((ga, "a", g["a"]), (gb, "b", g["b"])):
                yy = q["o"][1]
                f.wire((x0 + 28, yy), "h", x0 + 42, "v", q["a"][1], "h", q["a"][0], arrow=False, radius=3)
                f.wire((x0 + 42, yy), "v", q["b"][1], "h", q["b"][0], arrow=False, radius=3)
                f.dot(x0 + 42, yy, r=2.8)
                f.text(x0 + 22, yy, nm, 13.5, "f-ink", anchor="end", mono=True, weight=700)
                f.wire(q["o"], "h", x0 + 124, "v", tgt[1], "h", tgt[0], arrow=False)
            f.line(*g["o"], x0 + 212, g["o"][1])
            f.text(x0 + 218, g["o"][1], "a | b", 12.5, "f-ink", anchor="start", mono=True, weight=700)
    # 与或式 → 与非 – 与非
    f.text(420, 196, "“先与后或”的两层电路，换成与非门连接线都不用改", 14.5, "f-ink", weight=700)
    for i, (k1, k2, cap) in enumerate((("and", "or", "原来：两个与门，一个或门"), ("and", "or", "在中间的线上成对地加圆圈，功能不变"), ("nand", "nand", "圆圈各归各的门：三个与非门"))):
        x0 = 14 + i * 278
        f.rect(x0, 214, 256, 142, "f-paper", 10, 'stroke-width="1"')
        g1, g2, g3 = f.gate(k1, x0 + 52, 228, s=1.1), f.gate(k1, x0 + 52, 286, s=1.1), f.gate(k2, x0 + 158, 257, s=1.1)
        for g, nm in ((g1, "ab"), (g2, "cd")):
            for p, c in zip(g["i"], nm):
                f.line(x0 + 34, p[1], *p)
                f.text(x0 + 28, p[1], c, 12.5, "f-ink", anchor="end", mono=True, weight=700)
        d = 8 if i == 1 else 0
        f.wire((g1["o"][0] + d, g1["o"][1]), "h", x0 + 130, "v", g3["a"][1], "h", g3["a"][0] - d, arrow=False)
        f.wire((g2["o"][0] + d, g2["o"][1]), "h", x0 + 130, "v", g3["b"][1], "h", g3["b"][0] - d, arrow=False)
        if i == 1:
            for g in (g1, g2):
                bubble(f, g["o"][0] + 4, g["o"][1], "hot", 4)
            for p in g3["i"]:
                bubble(f, p[0] - 4, p[1], "hot", 4)
        f.line(*g3["o"], x0 + 232, g3["o"][1])
        f.text(x0 + 238, g3["o"][1], "y", 13, "f-ink", anchor="start", mono=True, weight=700)
        f.text(x0 + 128, 342, cap, 12.3, "f-ink2", weight=650)
        if i < 2:
            f.wire((x0 + 258, 285), "h", x0 + 276, role="gold", width=2.4)
    return f


# ───────────────────────── 6 真值表 → 与或式 ─────────────────────────
@fig("gates_sop")
def sop():
    f = Fig(840, 312)
    f.badge(26, 20, "1", role="ctl")
    f.text(44, 20, "列真值表", 13.5, "f-ink", anchor="start", weight=700)
    f.badge(252, 20, "2", role="ctl")
    f.text(270, 20, "抄下 y = 1 的行", 13.5, "f-ink", anchor="start", weight=700)
    f.badge(500, 20, "3", role="ctl")
    f.text(518, 20, "每一项是一个与门，最后全部“或”起来", 13.5, "f-ink", anchor="start", weight=700)
    rows = [["a", "b", "c", "y"]]
    for k in range(8):
        a, b, c = k >> 2 & 1, k >> 1 & 1, k & 1
        y = int(a + b + c >= 2)
        r = [str(a), str(b), str(c), str(y)]
        rows.append([(t, "gold") for t in r] if y else r)
    x0, y0, rh = 40, 44, 29
    f.grid(x0, y0, rows, [36, 36, 36, 42], rh=rh, size=14, mono=True)
    terms = {3: ["~a", "b", "c"], 5: ["a", "~b", "c"], 6: ["a", "b", "~c"], 7: ["a", "b", "c"]}
    gy = [48, 112, 176, 240]
    outs = []
    for (k, t), y in zip(terms.items(), gy):
        ry = y0 + rh * (k + 1.5)
        f.wire((x0 + 154, ry), "h", {3: 203, 5: 211, 6: 219, 7: 227}[k], "v", y + 22, "h", 244, role="gold", width=1.8, radius=5)
        f.text(316, y + 22, " & ".join(t), 14.5, "t-comb", mono=True, weight=700)
        g = f.gate("and", 548, y, s=1.3)
        for j, nm in enumerate(t):
            yy = y + 8 + j * 14.2
            f.line(530, yy, 548, yy)
            f.text(524, yy, nm, 11.5, "t-hot" if nm[0] == "~" else "f-ink", anchor="end", mono=True, weight=700)
        f.wire((404, y + 22), "h", 494, role="comb", width=1.3, dash=True)
        outs.append((548 + 46 * 1.3, y + 22.1))
    o = f.gate("or", 706, 130, s=1.6)
    for (ox, oy), ty in zip(outs, (139, 150, 164, 175)):
        f.wire((ox, oy), "h", 672 if 100 < oy < 220 else 688, "v", ty, "h", 713, arrow=False, radius=4)
    f.wire(o["o"], "h", 806)
    f.text(814, o["o"][1], "y", 15, "f-ink", anchor="start", mono=True, weight=700)
    f.text(252, 300, "输入是 0 的，前面加 ~；是 1 的，原样写", 12.5, "f-ink2", anchor="start")
    return f


# ───────────────────────── 7 卡诺图 ─────────────────────────
MAJ = "00010111"


@fig("gates_kmap3")
def kmap3():
    f = Fig(840, 296)
    f.text(196, 18, "只差一个字母的两项，可以合并", 14.5, "f-ink", weight=700)
    f.text(196, 62, "(a & b & ~c)  |  (a & b & c)", 15, "f-ink", mono=True, weight=650)
    f.brace(74, 176, 78, "", up=False, role="comb")
    f.brace(218, 312, 78, "", up=False, role="comb")
    f.text(196, 112, "a、b 都是 1 时，c 是 0 算 1，c 是 1 也算 1", 13, "f-ink2")
    f.text(196, 134, "所以 c 说了不算，可以划掉", 13, "f-ink2")
    f.wire((196, 150), "v", 176, role="gold", width=2.2)
    f.text(196, 194, "a & b", 18, "t-comb", mono=True, weight=700)
    f.note(196, 252, "卡诺图把真值表的 8 行重新摆放，\n让“只差一个字母”的行正好挨在一起", role="gold", size=12.5)
    f.line(404, 12, 404, 284, role="line", width=1.2)
    at = kmap(f, 500, 106, ["a", "b", "c"], MAJ, [(0b110, 0b110, "comb"), (0b101, 0b101, "seq"), (0b011, 0b011, "mem")], cw=72, ch=48, idx=True, size=17)
    for j, (s, who) in enumerate((("c 变", "c"), ("b 变", "b"), ("c 变", "c"))):
        x = 500 + 72 * (j + 1)
        f.raw(f'<path d="M{x - 22:g},52 Q{x:g},36 {x + 22:g},52" class="b-none s-ctl" stroke-width="1.6"/>')
        f.text(x, 33, s, 11, "t-ctl", weight=650)
    pieces(f, 506, 232, [("y = ", None), ("(a & b)", "comb"), (" | ", None), ("(a & c)", "seq"), (" | ", None), ("(b & c)", "mem")], 14)
    f.text(636, 266, "列的次序是 00 01 11 10：挨着的两列只变一位，首尾两列也是", 12, "f-ink2")
    return f


@fig("gates_kmaprule")
def kmaprule():
    f = Fig(840, 236)

    def m(ones):
        return "".join("1" if k in ones else "0" for k in range(16))
    good = [("2 格", "少 1 个字母", {5, 13}, [(0b0111, 0b0101, "comb")]), ("4 格", "少 2 个字母", {5, 7, 13, 15}, [(0b0101, 0b0101, "comb")]),
            ("8 格", "少 3 个字母", {1, 3, 5, 7, 9, 11, 13, 15}, [(0b0001, 0b0001, "comb")]), ("四个角", "上下、左右都首尾相连", {0, 2, 8, 10}, [(0b0101, 0b0000, "comb")])]
    f.text(285, 16, "可以这样圈：格数是 1、2、4、8，围成方块", 14, "t-mem", weight=700)
    f.text(706, 16, "不可以", 14, "t-hot", weight=700)
    f.line(568, 8, 568, 226, role="line", width=1.2)
    for i, (t, s, ones, g) in enumerate(good):
        x = 22 + i * 138
        kmap(f, x, 50, list("abcd"), m(ones), g, cw=26, ch=26, size=13, titles=False)
        f.text(x + 52, 180, t, 13.5, "f-ink", weight=700)
        f.text(x + 52, 202, s, 12, "f-ink2")
    for i, (t, s, ones) in enumerate((("3 格", "分成两个 2 格的圈", {5, 7, 13}), ("斜着", "对角的两格差两个字母", {5, 15}))):
        x = 590 + i * 134
        kmap(f, x, 50, list("abcd"), m(ones), [], cw=26, ch=26, size=13, titles=False)
        if i == 0:
            f.raw(f'<path d="M{x + 30},{80} H{x + 74} V{100} H{x + 50} V{124} H{x + 30} Z" class="b-none s-hot" stroke-width="2.2" stroke-dasharray="5 4" stroke-linejoin="round"/>')
        else:
            f.raw(f'<ellipse cx="{x + 52}" cy="102" rx="34" ry="16" transform="rotate(45 {x + 52} 102)" class="b-none s-hot" stroke-width="2.2" stroke-dasharray="5 4"/>')
        f.text(x + 52, 180, t, 13.5, "t-hot", weight=700)
        f.text(x + 52, 202, s, 11.5, "f-ink2")
    return f


SEG = {0: "abcdef", 1: "bc", 2: "abdeg", 3: "abcdg", 4: "bcfg", 5: "acdfg", 6: "acdefg", 7: "abc", 8: "abcdefg", 9: "abcdfg"}


def digit(f, x, y, d, w=30, h=26, mark="e"):
    """七段数码管上的一个数字；mark 那一段用强调色。"""
    t = 5
    geo = {"a": (x + t / 2, y, w - t, 0), "g": (x + t / 2, y + h, w - t, 0), "d": (x + t / 2, y + 2 * h, w - t, 0),
           "f": (x, y + t / 2, 0, h - t), "b": (x + w, y + t / 2, 0, h - t), "e": (x, y + h + t / 2, 0, h - t), "c": (x + w, y + h + t / 2, 0, h - t)}
    for s, (px, py, dx, dy) in geo.items():
        on = s in SEG[d]
        cls = "s-hot" if on and s == mark else "s-io" if on else "s-line"
        f.raw(f'<path d="M{px:g},{py:g} l{dx:g},{dy:g}" class="b-none {cls}" stroke-width="{t if on else 3}" stroke-linecap="round"/>')


@fig("gates_sege")
def sege():
    f = Fig(840, 470)
    f.text(420, 16, "左下角那一竖叫 e 段：显示 0、2、6、8 时亮，其余数字灭", 14.5, "f-ink", weight=700)
    for d in range(10):
        x = 74 + d * 74
        digit(f, x, 42, d)
        on = "e" in SEG[d]
        f.text(x + 15, 118, f"{d}", 13, "f-ink2", mono=True, weight=700)
        f.text(x + 15, 138, f"{d:04b}", 11.5, "f-dim", mono=True)
        f.pill(x + 15, 160, "e = 1" if on else "e = 0", role="hot" if on else "io", size=11.5, mono=True)
    names = ["d3", "d2", "d1", "d0"]
    v0 = "".join("1" if k in (0, 2, 6, 8) else "0" for k in range(16))
    vx = "".join("1" if k in (0, 2, 6, 8) else "0" if k < 10 else "x" for k in range(16))
    f.line(420, 190, 420, 456, role="line", width=1.2)
    f.text(216, 200, "把 10 – 15 当成 0：圈只能画到 2 格", 13.5, "f-ink", weight=700)
    kmap(f, 130, 260, names, v0, [(0b0111, 0b0000, "comb"), (0b1011, 0b0010, "mem")], cw=46, ch=36, idx=True)
    pieces(f, 38, 428, [("(~d2 & ~d1 & ~d0)", "comb"), (" | ", None), ("(~d3 & d1 & ~d0)", "mem")], 14)
    f.text(216, 450, "2 项，6 个字母", 13, "f-ink2", weight=650)
    f.text(632, 200, "10 – 15 不会出现，写 x，可以圈进来：4 格", 13.5, "f-ink", weight=700)
    kmap(f, 552, 260, names, vx, [(0b0101, 0b0000, "comb"), (0b0011, 0b0010, "mem")], cw=46, ch=36, idx=True)
    pieces(f, 530, 428, [("(~d2 & ~d0)", "comb"), (" | ", None), ("(d1 & ~d0)", "mem")], 14)
    f.text(632, 450, "2 项，4 个字母", 13, "f-ink2", weight=650)
    return f


@fig("gates_segb")
def segb():
    f = Fig(840, 250)
    for i, d in enumerate((5, 6)):
        x = 76 + i * 78
        digit(f, x, 66, d, mark="b")
        f.text(x + 15, 146, f"{d}", 13, "f-ink2", mono=True, weight=700)
    for i, d in enumerate((0, 9)):
        x = 232 + i * 78
        digit(f, x, 66, d, mark="b")
        f.text(x + 15, 146, f"{d}", 13, "f-ink2", mono=True, weight=700)
    f.text(130, 176, "b 段灭", 13, "f-ink2", weight=650)
    f.text(286, 176, "b 段亮", 13, "t-hot", weight=650)
    v = "".join("x" if k > 9 else "0" if k in (5, 6) else "1" for k in range(16))
    kmap(f, 470, 56, ["d3", "d2", "d1", "d0"], v, [(0b0100, 0b0000, "comb"), (0b0011, 0b0000, "seq"), (0b0011, 0b0011, "mem")], cw=50, ch=36, idx=True)
    for k, (t, r) in enumerate((("~d2", "comb"), ("~d1 & ~d0", "seq"), ("d1 & d0", "mem"))):
        f.text(706, 80 + k * 34, t, 14.5, f"t-{r}", anchor="start", mono=True, weight=700)
    pieces(f, 446, 234, [("y = ", None), ("~d2", "comb"), (" | ", None), ("(~d1 & ~d0)", "seq"), (" | ", None), ("(d1 & d0)", "mem")], 14)
    return f


@fig("gates_xornand")
def xornand():
    f = Fig(840, 236)
    g1, g2 = f.gate("nand", 176, 92, s=1.2), f.gate("nand", 316, 32, s=1.2)
    g3, g4 = f.gate("nand", 316, 152, s=1.2), f.gate("nand", 456, 92, s=1.2)
    ya, yb = g2["a"][1], g3["b"][1]                          # a、b 直直地走到上下两个门，不和 m 的线挨着
    f.text(52, ya, "a", 14.5, "f-ink", anchor="end", mono=True, weight=700)
    f.text(52, yb, "b", 14.5, "f-ink", anchor="end", mono=True, weight=700)
    f.line(60, ya, *g2["a"])
    f.line(60, yb, *g3["b"])
    f.wire((112, ya), "v", g1["a"][1], "h", g1["a"][0], arrow=False)
    f.wire((112, yb), "v", g1["b"][1], "h", g1["b"][0], arrow=False)
    f.dot(112, ya)
    f.dot(112, yb)
    f.wire(g1["o"], "h", 280, "v", g2["b"][1], "h", g2["b"][0], role="ctl", width=2, arrow=False)
    f.wire((280, g1["o"][1]), "v", g3["a"][1], "h", g3["a"][0], role="ctl", width=2, arrow=False)
    f.dot(280, g1["o"][1], "ctl")
    f.text(254, g1["o"][1] - 12, "m", 13.5, "t-ctl", mono=True, weight=700)
    f.wire(g2["o"], "h", 432, "v", g4["a"][1], "h", g4["a"][0], arrow=False)
    f.wire(g3["o"], "h", 432, "v", g4["b"][1], "h", g4["b"][0], arrow=False)
    f.text(396, g2["o"][1] - 12, "p", 13.5, "f-ink", mono=True, weight=700)
    f.text(396, g3["o"][1] + 13, "q", 13.5, "f-ink", mono=True, weight=700)
    f.wire(g4["o"], "h", 566)
    f.text(574, g4["o"][1], "y", 14.5, "f-ink", anchor="start", mono=True, weight=700)
    rows = [["a", "b", "m", "p", "q", "y"]]
    for a in (0, 1):
        for b in (0, 1):
            m = 1 - (a & b)
            p, q = 1 - (a & m), 1 - (b & m)
            y = 1 - (p & q)
            rows.append([str(a), str(b), str(m), str(p), str(q), (str(y), "gold") if y else str(y)])
    f.grid(624, 50, rows, [32] * 6, rh=27, size=13.5, mono=True)
    return f


# ───────────────────────── 8 延迟、负载、毛刺 ─────────────────────────
@fig("gates_load")
def load():
    f = Fig(840, 304)

    def bucket(x, y):
        """一个门的输入，看成一个要充满的小水桶（电容）。"""
        f.raw(f'<path d="M{x - 8:g},{y:g} H{x + 8:g} M{x - 8:g},{y + 5:g} H{x + 8:g}" class="b-none s-seq" stroke-width="2.4"/>')
        f.line(x, y + 5, x, y + 13, role="seq", width=1.6)
        f.line(x - 6, y + 13, x + 6, y + 13, role="seq", width=1.8)
    f.text(212, 18, "输出带的门越多，要充的电越多", 14.5, "f-ink", weight=700)
    g = f.gate("nand", 50, 54, s=1.2)
    for p in g["i"]:
        f.line(30, p[1], *p)
    f.line(*g["o"], 250, g["o"][1])
    f.gate("not", 250, g["o"][1] - 13.6, s=.8)
    f.line(222, g["o"][1], 222, g["o"][1] + 14, role="seq")
    f.dot(222, g["o"][1], "seq")
    bucket(222, g["o"][1] + 14)
    f.text(330, g["o"][1], "带 1 个", 13, "f-ink2", anchor="start", weight=650)
    g = f.gate("nand", 50, 190, s=1.2)
    for p in g["i"]:
        f.line(30, p[1], *p)
    yy = g["o"][1]
    f.line(*g["o"], 160, yy)
    f.dot(160, yy)
    ys = [138, 176, 214, 252]
    f.line(160, ys[0], 160, ys[-1])
    for y in ys:
        f.line(160, y, 250, y)
        f.gate("not", 250, y - 11.9, s=.7)
        f.line(212, y, 212, y + 9, role="seq")
        f.dot(212, y, "seq", 2.8)
        bucket(212, y + 9)
    f.text(330, 196, "带 4 个", 13, "f-ink2", anchor="start", weight=650)
    f.text(196, 290, "橙色的符号是电容：每个门的输入都像一只小水桶", 12, "t-seq", weight=600)
    # 右：电压随时间
    x0, y0, w, h = 470, 246, 330, 190
    f.text(640, 18, "桶越多，电压爬得越慢", 14.5, "f-ink", weight=700)
    f.wire((x0, y0), "h", x0 + w + 8, width=1.6)
    f.wire((x0, y0), "v", y0 - h - 8, width=1.6)
    f.text(x0 + w, y0 + 18, "时间", 12, "f-ink2", anchor="end")
    f.text(x0 - 8, y0 - h, "电压", 12, "f-ink2", anchor="end")
    th = y0 - h * .5
    f.line(x0, th, x0 + w, th, role="gold", dash=True, width=1.5)
    f.text(x0 + w, th - 10, "到这里，后面的门才认作 1", 12, "t-gold", anchor="end", weight=650)
    for tau, role, lab in ((30, "data", "带 1 个"), (112, "hot", "带 4 个")):
        pts = " ".join(f"{x0 + t:g},{y0 - h * .94 * (1 - math.exp(-t / tau)):.1f}" for t in range(0, w, 3))
        f.raw(f'<polyline points="{pts}" class="b-none s-{role}" stroke-width="2.6"/>')
        tc = -tau * math.log(1 - .5 / .94)
        f.line(x0 + tc, th, x0 + tc, y0, role=role, dash=True, width=1.4)
        f.dot(x0 + tc, th, role, 4)
        f.text(x0 + tc + 5, y0 - 10, "延迟短" if role == "data" else "延迟长", 12, f"t-{role}", anchor="start", weight=700)
    f.text(x0 + 150, y0 - h * .94 - 13, "带 1 个", 12.5, "t-data", anchor="start", weight=700)
    f.text(x0 + 236, y0 - h * .72, "带 4 个", 12.5, "t-hot", anchor="start", weight=700)
    f.text(640, 290, "示意图，不是实测。真实的数在工艺库和 SPICE 两章里量", 12, "f-dim")
    return f


@fig("gates_paths")
def paths():
    f = Fig(840, 232)
    y0 = 36
    inv = f.gate("not", 236, y0 + 22, s=1.05)
    g2, g3, g4 = f.gate("and", 420, y0 + 2, s=1.35), f.gate("and", 420, y0 + 112, s=1.35), f.gate("or", 606, y0 + 57, s=1.35)
    f.text(92, g2["a"][1], "a = 1", 14, "t-data", anchor="end", mono=True, weight=700)
    f.text(92, g3["b"][1], "b = 1", 14, "t-data", anchor="end", mono=True, weight=700)
    f.text(92, y0 + 88, "sel", 14, "t-hot", anchor="end", mono=True, weight=700)
    f.text(92, y0 + 106, "1 → 0", 11.5, "t-hot", anchor="end", mono=True)
    f.line(100, g2["a"][1], *g2["a"])
    f.line(100, g3["b"][1], *g3["b"])
    f.wire((100, y0 + 88), "h", 176, "v", inv["a"][1], "h", inv["a"][0], role="hot", width=2.4, arrow=False)
    f.wire((176, y0 + 88), "v", g3["a"][1], "h", g3["a"][0], role="hot", width=2.4, arrow=False)
    f.dot(176, y0 + 88, "hot", 4)
    f.wire(inv["o"], "h", 380, "v", g2["b"][1], "h", g2["b"][0], role="hot", width=2.4, arrow=False)
    f.wire(g2["o"], "h", 560, "v", g4["a"][1], "h", g4["a"][0], role="hot", width=2.4, arrow=False)
    f.wire(g3["o"], "h", 560, "v", g4["b"][1], "h", g4["b"][0], role="hot", width=2.4, arrow=False)
    f.wire(g4["o"], "h", 740, width=2)
    f.text(748, g4["o"][1], "y", 15, "f-ink", anchor="start", mono=True, weight=700)
    f.text(338, inv["o"][1] + 14, "nsel", 11.5, "f-ink2", mono=True)
    f.text(520, g2["o"][1] - 12, "pa", 12, "f-ink2", mono=True, weight=650)
    f.text(520, g3["o"][1] + 13, "pb", 12, "f-ink2", mono=True, weight=650)
    for gx, gy in ((258, y0 - 6), (450, y0 - 12), (450, y0 + 172), (636, y0 + 116)):
        f.text(gx, gy, "1 ns", 12, "t-seq", mono=True, weight=700)
    return f


@fig("gates_cover")
def cover():
    f = Fig(840, 250)
    vals = "00110101"                                     # y = sel ? b : a，行号是 {sel, a, b}
    names = ["sel", "a", "b"]
    f.text(206, 18, "原来的两个圈挨着，但没有重叠", 14.5, "f-ink", weight=700)
    at = kmap(f, 92, 76, names, vals, [(0b110, 0b010, "comb"), (0b101, 0b101, "seq")], cw=62, ch=50, size=17)
    x, y1 = at[0b011]
    _, y2 = at[0b111]
    f.wire((x + 15, y2 - 8), "v", y1 + 10, role="hot", width=2.6)
    f.text(206, 204, "sel 从 1 变 0：从橙圈跳到蓝圈，中间会踩空", 13, "t-hot", weight=650)
    f.text(206, 230, "(~sel & a) | (sel & b)", 13.5, "f-ink", mono=True, weight=700)
    f.line(420, 12, 420, 240, role="line", width=1.2)
    f.text(630, 18, "再加一个圈，跨在两个圈的接缝上", 14.5, "f-ink", weight=700)
    at = kmap(f, 516, 76, names, vals, [(0b110, 0b010, "comb"), (0b101, 0b101, "seq"), (0b011, 0b011, "mem")], cw=62, ch=50, size=17)
    x, y1 = at[0b011]
    _, y2 = at[0b111]
    f.wire((x + 15, y2 - 8), "v", y1 + 10, role="mem", width=2.6)
    f.text(630, 204, "跳的时候一直在绿圈里，y 有人撑着", 13, "t-mem", weight=650)
    pieces(f, 502, 230, [("(~sel & a) | (sel & b) ", None), ("| (a & b)", "mem")])
    return f
