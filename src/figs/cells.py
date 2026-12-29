"""cells 一章的手绘图。晶体管的画法和 gates、spice 两章一致：P 管在上，N 管在下，栅极在左。电路照 asic/cellib/data/cells.txt 画。"""
from figlib import Fig
from reg import fig


def rail(f, x1, x2, y, name, role):
    f.line(x1, y, x2, y, role=role, width=2.8)
    f.text(x1 - 8, y, name, 11.5, f"t-{role}", anchor="end", weight=700)


def mos(f, kind, x, y, name, s=0.7, role="comb"):
    """一只管子，栅极左边写名字。"""
    t = f.fet(kind, x, y, s=s, role=role)
    f.text(t["g"][0] - 4, y, name, 12.5, "f-ink" if role == "comb" else f"t-{role}", anchor="end", mono=True, weight=700)
    return t


def link(f, *pts, role="comb"):
    for (a, b), (c, d) in zip(pts, pts[1:]):
        f.line(a, b, c, d, role=role, width=2)


# ───────────────────────── 1 一级和三级 ─────────────────────────
@fig("cells_onestage")
def onestage():
    f = Fig(860, 336)
    f.text(170, 16, "a21oi_1：一级，6 只管子，4 格", 13.5, "f-ink", weight=700)
    rail(f, 90, 300, 44, "VPWR", "data")
    rail(f, 90, 300, 302, "VGND", "io")
    a, b, c = mos(f, "p", 140, 76, "A1"), mos(f, "p", 230, 76, "A2"), mos(f, "p", 185, 134, "B1")
    for t in (a, b):
        link(f, (t["t"][0], 44), t["t"])
        link(f, t["b"], (t["b"][0], 104))
    link(f, (140, 104), (230, 104))
    link(f, (185, 104), c["t"])
    link(f, c["b"], (185, 172))
    n1, n2, m = mos(f, "n", 140, 212, "A1"), mos(f, "n", 140, 264, "A2"), mos(f, "n", 230, 238, "B1")
    link(f, (140, 172), (230, 172))
    link(f, (140, 172), n1["t"])
    link(f, n1["b"], n2["t"])
    link(f, n2["b"], (140, 302))
    link(f, (230, 172), m["t"])
    link(f, m["b"], (230, 302))
    f.wire((230, 172), "h", 300, role="comb", width=2)
    f.text(308, 172, "Y", 14, "f-ink", anchor="start", mono=True, weight=700)
    f.line(400, 10, 400, 326, role="line", width=1.2)
    f.text(630, 16, "同样的功能，用三个单元：三级，10 只管子，9 格", 13.5, "f-ink", weight=700)
    g1, g2, g3 = f.gate("nand", 470, 110, s=1.25), f.gate("not", 578, 110, s=1.25), f.gate("nor", 690, 124, s=1.25)
    f.wire(g1["o"], "h", g2["i"][0][0], role="comb", arrow=False)
    f.wire(g2["o"], "h", 672, "v", g3["a"][1], "h", g3["a"][0], role="comb", arrow=False)
    for (x, y), n in ((g1["a"], "A1"), (g1["b"], "A2")):
        f.line(446, y, x, y, role="comb")
        f.text(440, y, n, 12.5, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((446, 206), "h", 672, "v", g3["b"][1], "h", g3["b"][0], role="comb", arrow=False)
    f.text(440, 206, "B1", 12.5, "f-ink", anchor="end", mono=True, weight=700)
    f.wire(g3["o"], "h", 790, role="comb")
    f.text(798, g3["o"][1], "Y", 14, "f-ink", anchor="start", mono=True, weight=700)
    for g, n, s in ((g1, "nand2_1", "4 只"), (g2, "inv_1", "2 只"), (g3, "nor2_1", "4 只")):
        f.text(g["box"].cx, 88, n, 12, "t-comb", mono=True, weight=700)
        f.text(g["box"].cx, 176 if g is not g3 else 182, s, 12, "f-ink2")
    f.note(630, 270, "下面一张网：什么时候把 Y 拉到地，照着 A1·A2 + B1 搭\n上面一张网：串联换并联，并联换串联", role="gold", size=12.5)
    return f


# ───────────────────────── 2 一行的尺寸 ─────────────────────────
@fig("cells_pitch")
def pitch():
    f = Fig(860, 306)
    u = 170.0                                             # 每微米几个像素

    def strip(x0, sites, gates, cut, title, names):
        w = sites * 0.46 * u
        f.rect(x0, 40, w, 190, "f-io", 2, 'stroke-width="1.2" stroke-dasharray="5 4"')
        x, xs = x0 + 0.40 * u, []
        for k in range(gates):
            xs.append(x)
            x += (0.42 + (0.50 if cut == k else 0)) * u
        parts = [[xs[0]]]
        for k, g in enumerate(xs[1:]):
            if cut == k:
                parts.append([g])
            else:
                parts[-1].append(g)
        for y, h in ((60, 62), (158, 46)):
            for p in parts:
                f.rect(p[0] - 0.24 * u, y, p[-1] - p[0] + (0.48 + 0.15) * u, h, "f-seq", 2, 'stroke-width="1.4"')
        for g, n in zip(xs, names):
            f.rect(g, 50, 0.15 * u, 166, "f-ctl", 2, 'stroke-width="1.3"')
            f.text(g + 0.075 * u, 139, n, 12.5, "t-ctl", mono=True, weight=700)
        f.text(x0 + w / 2, 18, title, 13.5, "f-ink", weight=700)
        return xs, x0 + w
    y = 250
    xs, xe = strip(40, 3, 2, None, "nand2_1：3 格", "BA")
    f.wire((40, y), "h", xs[0], role="mem", both=True, width=1.4)
    f.text((40 + xs[0]) / 2, y + 18, "0.40", 12, "t-mem", weight=700)
    f.wire((xs[0], y), "h", xs[1], role="mem", both=True, width=1.4)
    f.text((xs[0] + xs[1]) / 2, y + 18, "0.42", 12, "t-mem", weight=700)
    f.wire((xs[1] + 0.15 * u, y), "h", xe, role="mem", both=True, width=1.4)
    f.text((xs[1] + 0.15 * u + xe) / 2, y + 18, "0.40", 12, "t-mem", weight=700)
    f.text((40 + xe) / 2, 290, "需要 1.37 µm，3 格是 1.38 µm", 12.5, "f-ink")
    xs, xe = strip(350, 6, 4, 1, "四列栅极，中间断开一次：6 格", "ABCD")
    f.wire((xs[1], y), "h", xs[2], role="hot", both=True, width=1.6)
    f.text((xs[1] + xs[2]) / 2, y + 18, "0.92，多出 0.50", 12, "t-hot", weight=700)
    f.text((350 + xe) / 2, 290, "需要 2.71 µm；不断开只要 2.21 µm，5 格", 12.5, "f-ink")
    return f


# ───────────────────────── 3 镜像加法器 ─────────────────────────
@fig("cells_mirror")
def mirror():
    f = Fig(860, 420)
    s, mid = 0.62, 196
    vdd, gnd = 44, 348
    f.text(170, 16, "第一级：进位的反相（10 只）", 13.5, "f-ink", weight=700)
    f.text(506, 16, "第二级：和的反相（14 只）", 13.5, "f-ink", weight=700)
    rail(f, 62, 672, vdd, "VPWR", "data")
    rail(f, 62, 672, gnd, "VGND", "io")

    def y(k, up):                                         # 离电源（或地）第几排
        return vdd + 28 + 48 * k if up else gnd - 28 - 48 * k
    for up in (True, False):
        kind, r = ("p", vdd) if up else ("n", gnd)
        near, far = ("t", "b") if up else ("b", "t")
        # 进位：A、B 并联，再串 CIN；旁边 B、A 串联
        a, b = mos(f, kind, 100, y(0, up), "A", s), mos(f, kind, 172, y(0, up), "B", s)
        c = mos(f, kind, 136, y(1, up), "CIN", s)
        join = (a[far][1] + c[near][1]) / 2
        for t in (a, b):
            link(f, (t[near][0], r), t[near])
            link(f, t[far], (t[far][0], join))
        link(f, (100, join), (172, join))
        link(f, (136, join), c[near])
        link(f, c[far], (136, mid))
        p, q = mos(f, kind, 262, y(0, up), "A", s), mos(f, kind, 262, y(1, up), "B", s)
        link(f, (262, r), p[near])
        link(f, p[far], q[near])
        link(f, q[far], (262, mid))
        # 和：A、B、CIN 并联，再串进位的反相；旁边三只串联
        ts = [mos(f, kind, x, y(0, up), n, s) for x, n in ((400, "A"), (470, "B"), (550, "CIN"))]
        h = f.fet(kind, 470, y(1, up), s=s, role="hot")
        for t in ts:
            link(f, (t[near][0], r), t[near])
            link(f, t[far], (t[far][0], join))
        link(f, (400, join), (550, join))
        link(f, (470, join), h[near])
        link(f, h[far], (470, mid))
        f.line(336, h["g"][1], h["g"][0], h["g"][1], role="hot", width=2)
        last = None
        for k, n in enumerate(("A", "B", "CIN")):
            yy = vdd + 24 + 40 * k if up else gnd - 24 - 40 * k
            t = mos(f, kind, 640, yy, n, s)
            link(f, last or (640, r), t[near])
            last = t[far]
        link(f, last, (640, mid))
    link(f, (470, mid), (640, mid))
    f.line(136, mid, 336, mid, role="hot", width=2.2)
    f.line(336, 120, 336, 272, role="hot", width=2.2)
    f.dot(336, mid, "hot", 4)
    f.dot(262, mid, "hot", 4)
    f.text(299, mid - 13, "co_n", 13, "t-hot", mono=True, weight=700)
    # 输出反相器
    g = f.gate("not", 716, mid - 17, s=1.0)
    f.wire((640, mid), "h", g["i"][0][0], role="comb", arrow=False)
    f.wire(g["o"], "h", 796, role="comb")
    f.text(802, mid, "SUM", 13, "f-ink", anchor="start", mono=True, weight=700)
    g = f.gate("not", 716, 371, s=1.0, role="hot")
    f.line(336, 272, 336, 388, role="hot", width=2.2)
    f.line(336, 388, g["i"][0][0], 388, role="hot", width=2.2)
    f.wire(g["o"], "h", 796, role="hot")
    f.text(802, 388, "COUT", 13, "f-ink", anchor="start", mono=True, weight=700)
    f.text(180, 390, "上下两半一模一样，只是 P 换成 N", 12, "f-ink2")
    return f


# ───────────────────────── 4 触发器 ─────────────────────────
def tgate(f, x, y, top, bot, role="ctl"):
    """传输门：一只 P、一只 N 并在一起。(x, y) 是左端，宽 44。"""
    f.rect(x, y - 15, 44, 30, f"f-{role}", 6, 'stroke-width="1.5"')
    f.text(x + 22, y, "传输门", 11.5, f"t-{role}", weight=700)
    f.line(x + 22, y - 15, x + 22, y - 28, role=role)
    f.line(x + 22, y + 15, x + 22, y + 28, role=role)
    f.text(x + 22, y - 37, top, 11.5, f"t-{role}", mono=True, weight=700)
    f.text(x + 22, y + 37, bot, 11.5, f"t-{role}", mono=True, weight=700)
    return (x, y), (x + 44, y)


@fig("cells_dff")
def dff():
    f = Fig(860, 330)
    y = 118
    f.group(196, 48, 246, 196, "主锁存器：CLK = 0 时通", role="seq")
    f.group(462, 48, 232, 196, "从锁存器：CLK = 1 时通", role="mem")
    f.text(22, y, "D", 14, "f-ink", mono=True, weight=700)
    a = f.gate("not", 72, y - 17)
    f.line(34, y, a["i"][0][0], y, role="data")
    t1 = tgate(f, 212, y, "ck", "ckn")
    f.line(a["o"][0], y, t1[0][0], y, role="data")
    b = f.gate("not", 330, y - 17)
    f.line(t1[1][0], y, b["i"][0][0], y, role="data")
    t2 = tgate(f, 478, y, "ckn", "ck")
    f.line(b["o"][0], y, t2[0][0], y, role="data")
    c = f.gate("not", 590, y - 17)
    f.line(t2[1][0], y, c["i"][0][0], y, role="data")
    d = f.gate("not", 736, y - 17)
    f.line(c["o"][0], y, d["i"][0][0], y, role="data")
    f.wire(d["o"], "h", 822, role="data")
    f.text(830, y, "Q", 14, "f-ink", anchor="start", mono=True, weight=700)
    for g, x0, x1, on in ((b, 288, 400, "ck = 1 时接上"), (c, 548, 660, "ck = 0 时接上")):
        f.box((x0 + x1) / 2 - 46, 176, 92, 30, "时钟反相器", role="io", size=12)
        f.wire((x1, y), "v", 191, "h", (x0 + x1) / 2 + 46, role="io")
        f.wire(((x0 + x1) / 2 - 46, 191), "h", x0, "v", y, role="io", arrow=False)
        f.dot(x0, y, "data")
        f.dot(x1, y, "data")
        f.text((x0 + x1) / 2, 222, on, 11.5, "f-ink2")
    f.text(22, 288, "CLK", 13, "t-ctl", anchor="start", mono=True, weight=700)
    p, q = f.gate("not", 80, 271, role="ctl"), f.gate("not", 206, 271, role="ctl")
    f.line(54, 288, p["i"][0][0], 288, role="ctl")
    f.line(p["o"][0], 288, q["i"][0][0], 288, role="ctl")
    f.text(166, 272, "ckn", 12, "t-ctl", mono=True, weight=700)
    f.wire(q["o"], "h", 292, role="ctl")
    f.text(300, 288, "ck", 12, "t-ctl", anchor="start", mono=True, weight=700)
    f.text(600, 288, "24 只管子：传输 4，反相器 8，保持用的时钟反相器 8，造时钟的两个反相器 4", 12, "f-ink2")
    f.text(118, 156, "2 只", 11.5, "f-ink2")
    f.text(760, 156, "2 只", 11.5, "f-ink2")
    return f


# ───────────────────────── 5 一条路径 ─────────────────────────
@fig("cells_path")
def path():
    f = Fig(860, 236)
    y = 74
    g = [f.gate("not", 60, y - 17, role="io"), f.gate("nand", 190, y - 17), f.gate("nor", 350, y - 17), f.gate("nand", 500, y - 17), f.gate("not", 640, y - 17)]
    names = ["inv_1（固定）", "nand3", "nor2", "nand2", "inv"]
    f.wire((20, y), "h", g[0]["i"][0][0], role="data")
    for k, (a, b) in enumerate(zip(g, g[1:])):
        yy = b["i"][0][1]
        f.wire(a["o"], "h", a["o"][0] + 22, "v", yy, "h", b["i"][0][0], role="data", arrow=False)
    f.wire(g[-1]["o"], "h", 748, role="data")
    f.box(750, y - 17, 92, 34, "150 fF", role="gold", size=13)
    for a, n in zip(g, names):
        f.text(a["box"].cx, y - 34, n, 12.5, "f-ink", weight=700)
    f.dot(258, y, "data", 4)
    f.wire((258, y), "v", 176, "h", 352, role="data")
    f.box(354, 158, 488, 36, "一条一模一样的支路：nor2、nand2、inv，再推 150 fF", role="io", size=12.5)
    f.text(430, 220, "哪一级换成大号，哪一级就更快；可它的输入也更重，前一级就更慢", 12.5, "f-ink2")
    return f
