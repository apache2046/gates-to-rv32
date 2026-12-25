"""spice 一章的手绘图。晶体管的画法和 gates 一章一致：P 管在上，N 管在下，栅极在左。"""
from figlib import Fig, tw
from reg import fig


def rail(f, x1, x2, y, name, role):
    f.line(x1, y, x2, y, role=role, width=2.8)
    f.text(x1 - 8, y, name, 11.5, f"t-{role}", anchor="end", weight=700)


def cap(f, x, y, s=1.0, role="gold"):
    """电容：上极板接 (x, y)，下极板的引线到 (x, y + 34)。"""
    f.line(x, y, x, y + 13 * s, role=role, width=2)
    f.line(x - 13 * s, y + 13 * s, x + 13 * s, y + 13 * s, role=role, width=2.6)
    f.line(x - 13 * s, y + 20 * s, x + 13 * s, y + 20 * s, role=role, width=2.6)
    f.line(x, y + 20 * s, x, y + 34 * s, role=role, width=2)


# ───────────────────────── 1 这张表从哪来 ─────────────────────────
@fig("spice_where")
def where():
    f = Fig(860, 202)
    a = f.box(10, 26, 176, 62, "晶体管模型", "电压 → 电流、电荷", role="io")
    b = f.box(10, 122, 176, 62, "单元的网表", "管子、连线电阻、寄生电容", role="io")
    c = f.box(262, 66, 176, 78, "SPICE 仿真", "ngspice：解电路方程", role="hot", size=15)
    d = f.box(514, 66, 150, 78, "工艺库 .lib", "延迟表、功耗表", role="mem")
    e = f.box(724, 66, 126, 78, "综合、\n时序分析", role="comb")
    f.wire(a.r, "h", 224, "v", 92, "h", c.x, role="io")
    f.wire(b.r, "h", 224, "v", 118, "h", c.x, role="io")
    f.wire(c.r, "h", d.x, role="hot")
    f.wire(d.r, "h", e.x, role="mem")
    f.text(476, 90, "量出来", 11.5, "t-hot", weight=650)
    f.text(694, 90, "查表", 11.5, "t-mem", weight=650)
    f.brace(262, 438, 164, "这一章在这里", up=False, role="hot")
    f.text(98, 14, "工厂公开的两样东西", 12, "f-ink2")
    return f


# ───────────────────────── 2 网表里的一行 ─────────────────────────
@fig("spice_line")
def line():
    f = Fig(860, 292)
    parts = [("xn", "名字", "io"), ("y", "漏极", "data"), ("a", "栅极", "ctl"), ("0", "源极", "seq"), ("0", "衬底", "gold"), ("sky130_fd_pr__nfet_01v8", "型号", "io"), ("w=0.65", "宽", "mem"), ("l=0.15", "长", "mem")]
    x = 20.0
    for s, zh, role in parts:
        w = max(tw(s, 14.5, True) + 18, 48)
        f.box(x, 16, w, 34, s, role=role, mono=True, size=14.5, rx=6)
        f.text(x + w / 2, 66, zh, 12, f"t-{role}", weight=700)
        x += w + 8
    # 左：符号
    t = f.fet("n", 150, 176, s=1.5, role="comb")
    f.line(150, 98, *t["t"], role="data", width=2.2)
    f.line(*t["b"], 150, 254, role="seq", width=2.2)
    f.line(152, 176, 206, 176, role="gold", width=2)
    f.text(162, 104, "y（漏极 D）", 12.5, "t-data", anchor="start", weight=700)
    f.text(t["g"][0] - 6, 176, "a（栅极 G）", 12.5, "t-ctl", anchor="end", weight=700)
    f.text(162, 248, "0（源极 S）", 12.5, "t-seq", anchor="start", weight=700)
    f.text(212, 176, "0（衬底 B）", 12.5, "t-gold", anchor="start", weight=700)
    f.text(150, 280, "电路图上的符号", 12, "f-ink2")
    # 右：从上往下看
    ox, oy = 480, 132
    f.rect(ox, oy, 250, 84, "f-seq", 3, 'stroke-width="1.5"')
    f.rect(ox + 108, oy - 26, 34, 136, "f-ctl", 3, 'stroke-width="1.5"')
    f.text(ox + 54, oy + 42, "源极", 13, "t-seq", weight=700)
    f.text(ox + 196, oy + 42, "漏极", 13, "t-seq", weight=700)
    f.text(ox + 125, oy + 42, "栅\n极", 13, "t-ctl", weight=700)
    f.wire((ox + 108, oy - 38), "h", ox + 142, role="mem", both=True, width=1.4)
    f.text(ox + 152, oy - 38, "长 l = 0.15 µm", 12, "t-mem", anchor="start", weight=700)
    f.wire((ox + 268, oy), "v", oy + 84, role="mem", both=True, width=1.4)
    f.text(ox + 278, oy + 42, "宽 w =\n0.65 µm", 12, "t-mem", anchor="start", weight=700)
    f.text(ox + 125, 280, "从上往下看：电流从漏极横穿栅极底下，到源极", 12, "f-ink2")
    return f


# ───────────────────────── 3 SA、SB ─────────────────────────
@fig("spice_sti")
def sti():
    f = Fig(860, 236)

    def device(x0, gates, unit, y=66, h=84):
        """画一条扩散区和上面的几根栅极，返回每根栅极的左右边。"""
        end, pitch, gl = 0.26 * unit, 0.42 * unit, 0.15 * unit
        w = 2 * end + (gates - 1) * pitch + gl
        f.rect(x0 - 34, y - 22, w + 68, h + 44, "f-io", 4, 'stroke-width="1"')
        f.rect(x0, y, w, h, "f-seq", 2, 'stroke-width="1.5"')
        out = []
        for k in range(gates):
            g = x0 + end + k * pitch
            f.rect(g, y - 12, gl, h + 24, "f-ctl", 2, 'stroke-width="1.3"')
            out.append((g, g + gl))
        return out, x0 + w

    g, xe = device(70, 1, 190)
    f.wire((70, 122), "h", g[0][0], role="mem", both=True, width=1.5)
    f.wire((g[0][1], 122), "h", xe, role="mem", both=True, width=1.5)
    f.text((70 + g[0][0]) / 2, 104, "SA", 13, "t-mem", weight=700)
    f.text((g[0][1] + xe) / 2, 104, "SB", 13, "t-mem", weight=700)
    f.text((70 + xe) / 2, 200, "inv_1：一根栅极", 12.5, "f-ink", weight=650)
    f.text((70 + xe) / 2, 220, "两边到隔离槽的距离一样", 11.5, "f-ink2")

    g, xe = device(330, 8, 126)
    f.wire((330, 90), "h", g[0][0], role="mem", both=True, width=1.4)
    f.text(330 - 18, 90, "SA", 12, "t-mem", anchor="middle", weight=700)
    f.wire((330, 124), "h", g[2][0], role="mem", both=True, width=1.4)
    f.text(330 - 18, 124, "SA", 12, "t-mem", anchor="middle", weight=700)
    f.text((330 + xe) / 2, 200, "inv_8：八根栅极并排", 12.5, "f-ink", weight=650)
    f.text((330 + xe) / 2, 220, "每往右一根，SA 多一个间距，SB 少一个间距", 11.5, "f-ink2")
    for x, role, s in ((330, "io", "隔离槽（氧化硅）"), (480, "seq", "扩散区（源极、漏极）"), (650, "ctl", "栅极")):
        f.rect(x, 12, 16, 16, f"f-{role}", 3, 'stroke-width="1.3"')
        f.text(x + 23, 20, s, 12, "f-ink2", anchor="start")
    return f


# ───────────────────────── 4 FO4 和环形振荡器 ─────────────────────────
@fig("spice_chain")
def chain():
    f = Fig(860, 252)
    f.text(20, 18, "FO4：每一级都带四个和自己一样的反相器", 13.5, "f-ink", anchor="start", weight=700)
    y = 76
    x = 60
    ends = []
    for k in range(4):
        hot = k in (1, 2)
        g = f.gate("not", x, y, s=1.0, role="hot" if hot else "comb")
        ends.append(g)
        x += 118
    f.wire((22, y + 17), "h", ends[0]["i"][0][0], role="io")
    for a, b in zip(ends, ends[1:]):
        f.wire(a["o"], "h", b["i"][0][0], role="data", arrow=False)
        nx = a["o"][0] + 22
        f.dot(nx, y + 17, "data")
        f.wire((nx, y + 17), "v", y + 64, role="data", arrow=False)
        f.gate("not", nx - 10, y + 50, s=0.62, role="io")
        f.text(nx + 26, y + 62, "× 3", 12, "t-io", anchor="start", weight=700)
    f.wire(ends[-1]["o"], "h", ends[-1]["o"][0] + 26, role="io")
    f.brace(ends[1]["box"].x, ends[2]["box"].x2, y - 8, "量这两级：一次上升，一次下降", up=True, role="hot", size=11.5)
    # 右：环
    f.text(570, 18, "环形振荡器：奇数个，首尾相接", 13.5, "f-ink", anchor="start", weight=700)
    gs = [f.gate("not", 590 + k * 84, 62, s=1.0, role="comb") for k in range(3)]
    for a, b in zip(gs, gs[1:]):
        f.wire(a["o"], "h", b["i"][0][0], role="data", arrow=False)
    f.wire(gs[-1]["o"], "h", 838, "v", 126, "h", 572, "v", 79, "h", gs[0]["i"][0][0], role="data")
    f.text(705, 146, "一个变化绕一圈回来，正好相反，于是再绕一圈", 11.5, "f-ink2")
    # 下：周期
    f.line(20, 184, 840, 184, role="line", width=1)
    f.text(430, 206, "绕一圈，每一级翻一次；一个周期绕两圈，每一级上升一次、下降一次", 13, "f-ink")
    f.text(430, 232, "周期 = 2 × 级数 × 每级延迟", 14.5, "t-data", weight=700)
    return f


# ───────────────────────── 5 串起来的管子 ─────────────────────────
@fig("spice_stack")
def stack():
    f = Fig(860, 330)
    # 反相器的下拉
    f.text(110, 18, "反相器的下拉", 13.5, "f-ink", weight=700)
    t = f.fet("n", 110, 190, on=True)
    f.line(110, 78, *t["t"], role="data", width=2.4)
    f.line(*t["b"], 110, 290, role="io", width=2.4)
    rail(f, 70, 150, 290, "地", "io")
    f.text(t["g"][0] - 5, 190, "a", 13, "t-data", anchor="end", mono=True, weight=700)
    f.text(126, 74, "y", 14, "t-data", anchor="start", mono=True, weight=700)
    f.pill(172, 190, "R", role="mem")
    # nand3
    f.text(380, 18, "三输入与非门的下拉", 13.5, "f-ink", weight=700)
    x, ys = 380, (112, 184, 256)
    prev = (x, 78)
    for k, (yy, s) in enumerate(zip(ys, "abc")):
        t = f.fet("n", x, yy, on=True)
        f.line(*prev, *t["t"], role="data" if k == 0 else "gold", width=2.4)
        f.text(t["g"][0] - 5, yy, s, 13, "t-data", anchor="end", mono=True, weight=700)
        f.pill(x + 62, yy, "R", role="mem")
        prev = t["b"]
        if k < 2:
            f.dot(x, yy + 36, "gold", 4)
            cap(f, x + 118, yy + 36, s=0.62)
            f.line(x, yy + 36, x + 118, yy + 36, role="gold", width=1.4)
            f.line(x + 110, yy + 57, x + 126, yy + 57, role="io", width=2)
    f.line(*prev, x, 290, role="io", width=2.4)
    rail(f, 340, 420, 290, "地", "io")
    f.text(396, 74, "y", 14, "t-data", anchor="start", mono=True, weight=700)
    f.text(516, 148, "中间的节点也有电容", 11.5, "t-gold", anchor="start", weight=650)
    f.text(516, 220, "也要一起放电", 11.5, "t-gold", anchor="start", weight=650)
    f.text(110, 316, "电流只经过一只管子", 12, "f-ink2")
    f.text(380, 316, "电流要连着穿过三只：3R", 12, "f-ink2")
    # 右：两条后果
    f.note(748, 70, "靠近 y 的那只最后来，\n中间节点早已放空，快一些", role="mem", size=12)
    f.note(748, 270, "靠近地的那只最后来，\n中间节点都还充着电，慢一些", role="hot", size=12)
    f.wire((655, 70), "h", 446, "v", 92, "h", 402, role="mem", dash=True)
    f.wire((648, 270), "h", 402, role="hot", dash=True)
    return f


# ───────────────────────── 6 六管位元 ─────────────────────────
def cell6(f, x, y, mode):
    """(x, y) 是位元中心。mode: 'read' / 'write'。q = 0（读）或 q = 1 正被写成 0（写）。"""
    L, R = x - 62, x + 62
    top, bot = y - 104, y + 104
    rail(f, x - 100, x + 100, top, "1.8 V", "data")
    rail(f, x - 100, x + 100, bot, "0", "io")
    for cx, left in ((L, True), (R, False)):
        g = 1 if left else -1                                         # 栅极朝里
        q0 = left                                                     # 左边存 0
        pon, non = (not q0, q0) if mode == "read" else (q0, not q0)
        for kind, yy, on in (("p", y - 52, pon), ("n", y + 52, non)):
            role = "mem" if on else "io"
            a = f'class="b-none s-{role}" stroke-width="{2.4 if on else 1.7}" stroke-linecap="round"' + ("" if on else ' stroke-dasharray="4 3"')
            f.raw(f'<path d="M{cx:g},{yy - 26:g} V{yy - 11:g} H{cx + 8 * g:g} V{yy + 11:g} H{cx:g} V{yy + 26:g}" {a}/>')
            f.raw(f'<path d="M{cx + 13 * g:g},{yy - 11:g} V{yy + 11:g}" class="b-none s-{role}" stroke-width="2.2"/>')
            if kind == "p":
                f.raw(f'<circle cx="{cx + 17 * g:g}" cy="{yy:g}" r="3.4" class="b-paper s-{role}" stroke-width="1.5"/>')
            f.line(cx + (21 if kind == "p" else 13) * g, yy, cx + 34 * g, yy, role="line", width=1.6)
        f.line(cx, top, cx, y - 78, role="data", width=2)
        f.line(cx, y - 26, cx, y + 26, role="data" if (mode == "write") == left else "io", width=2.6)
        f.line(cx, y + 78, cx, bot, role="io", width=2)
        f.line(cx + 34 * g, y - 52, cx + 34 * g, y + 52, role="line", width=1.6)
    # 交叉连接
    f.line(L, y - 12, R - 34, y - 12, role="line", width=1.6)
    f.line(R, y + 12, L + 34, y + 12, role="line", width=1.6)
    for px, py in ((L, y - 12), (R, y + 12), (R - 34, y - 12), (L + 34, y + 12)):
        f.dot(px, py, "ink", 3)
    # 传输管：横放
    out = {}
    for cx, sgn, bl in ((L, -1, "bl"), (R, 1, "blb")):
        a, b = cx + sgn * 34, cx + sgn * 86
        f.line(cx, y, a, y, role="comb", width=2.2)
        f.raw(f'<path d="M{a:g},{y:g} V{y - 8:g} H{b:g} V{y:g}" class="b-none s-comb" stroke-width="2.4"/>')
        f.raw(f'<path d="M{a:g},{y - 13:g} H{b:g}" class="b-none s-comb" stroke-width="2.4"/>')
        mid = (a + b) / 2
        f.line(mid, y - 13, mid, y - 34, role="ctl", width=1.8)
        f.text(mid, y - 44, "wl = 1", 11.5, "t-ctl", weight=700, mono=True)
        bx = cx + sgn * 112
        f.line(b, y, bx, y, role="comb", width=2.2)
        f.line(bx, y - 112, bx, y + 112, role="gold", width=3)
        out[bl] = bx
    return L, R, out


@fig("spice_sram")
def sram():
    f = Fig(860, 336)
    for x, mode, title in ((216, "read", "读：两条位线先充到 1.8 V，再放开"), (644, "write", "写 0：左边的位线拉到 0")):
        L, R, bl = cell6(f, x, 176, mode)
        f.text(x, 18, title, 14, "f-ink", weight=700)
        f.text(bl["bl"], 54, "bl", 13, "t-gold", mono=True, weight=700)
        f.text(bl["blb"], 54, "blb", 13, "t-gold", mono=True, weight=700)
        f.text(L + 8, 177, "q", 13, "f-ink", mono=True, weight=700, anchor="start")
        f.text(R - 7, 177, "qb", 13, "f-ink", mono=True, weight=700, anchor="end")
        if mode == "read":
            f.wire((bl["bl"] - 14, 196), "h", L - 12, "v", 262, role="hot", width=2.6)
            f.text(x, 312, "电流从 bl 经传输管、下拉管流到地，q 被顶起来一点", 12, "f-ink2")
        else:
            f.wire((L - 12, 112), "v", 196, "h", bl["bl"] - 14, role="hot", width=2.6)
            f.text(x, 312, "传输管往下拉 q，左边的上拉管还在往上拉：看谁力气大", 12, "f-ink2")
    f.line(430, 10, 430, 322, role="line", width=1.2)
    return f


# ───────────────────────── 7 电荷往哪走 ─────────────────────────
@fig("spice_charge")
def charge():
    f = Fig(860, 262)
    for x, up in ((150, True), (560, False)):
        f.text(x + 80, 18, "输出从 0 到 1" if up else "输出从 1 到 0", 14, "f-ink", weight=700)
        rail(f, x - 46, x + 60, 48, "V", "data")
        rail(f, x - 46, x + 190, 222, "0", "io")
        p, n = f.fet("p", x, 92, on=up), f.fet("n", x, 180, on=not up)
        f.line(x, 48, *p["t"], role="data", width=2.2)
        f.line(*p["b"], *n["t"], role="data", width=2.2)
        f.line(*n["b"], x, 222, role="io", width=2.2)
        f.line(x, 136, x + 150, 136, role="data", width=2.2)
        cap(f, x + 150, 136, s=1.3)
        f.line(x + 150, 180, x + 150, 222, role="gold", width=2)
        f.text(x + 174, 157, "C", 15, "t-gold", anchor="start", weight=700)
        if up:
            f.wire((x + 16, 56), "v", 122, "h", x + 134, role="hot", width=3)
            f.note(x + 208, 78, "电源给出 C·V²\n一半进了电容，一半在 P 管里变成热", role="gold", size=12)
        else:
            f.wire((x + 134, 150), "h", x + 16, "v", 214, role="hot", width=3)
            f.note(x + 196, 78, "电源什么也没给\n电容里那一半在 N 管里变成热", role="gold", size=12)
    f.text(430, 248, "一来一回，从电源拿走 C·V²，全部变成热。管子的宽窄只决定快慢，不改变这个数", 12.5, "f-ink")
    return f
