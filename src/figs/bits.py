"""位、向量与数：手绘图。"""
import math

from figlib import Fig
from reg import fig


def mi(v):
    return str(v).replace("-", "−")


def bitrow(f, x, y, bits, role="io", cw=30, h=30, size=14.5):
    """一排位。bits 里每一位写成 '1' 或 ('1', 角色)。"""
    return f.cells(x, y, list(bits), cw=cw, h=h, role=role, size=size)


@fig("bits_fourvals")
def fourvals():
    f = Fig(840, 232)
    cards = (("0", "io", "有人把它拉到地", "低电平"), ("1", "data", "有人把它拉到电源", "高电平"),
             ("x", "hot", "仿真器说：我不知道", "不是一种电压"), ("z", "gold", "没有人在驱动它", "悬空，像断开了一样"))
    for k, (v, role, s1, s2) in enumerate(cards):
        x = 12 + k * 207
        f.rect(x, 10, 195, 212, "f-paper", 10, 'stroke-width="1.1"')
        f.rect(x + 74, 24, 47, 47, f"f-{role}", 9, 'stroke-width="1.8"')
        f.text(x + 97.5, 48, v, 25, f"t-{role}", mono=True, weight=700)
        cx, yh, yl, ym = x + 97, 96, 146, 121
        if v in "01":
            f.line(x + 52, yh, x + 142, yh, role="data", width=2.6)
            f.line(x + 52, yl, x + 142, yl, role="io", width=2.6)
            up = v == "1"
            f.line(cx, yh if up else ym, cx, ym if up else yl, role=role, width=2.4)
            f.line(cx, ym, cx, yl if up else yh, width=1.2, dash=True, cls="s-dim")
            f.wire((cx, ym), "h", x + 142, role=role, width=2.4)
            f.dot(cx, ym, role)
        elif v == "x":
            f.line(x + 52, yh, x + 142, yh, role="data", width=2.6)
            f.line(x + 52, yl, x + 142, yl, role="io", width=2.6)
            f.rect(x + 66, 103, 62, 36, "f-hot", 4, 'stroke-width="1.6" stroke-dasharray="5 4"')
            f.text(cx, ym, "是几？", 13, "t-hot", weight=700)
        else:
            f.line(x + 52, yh, x + 142, yh, role="data", width=2.6)
            f.line(x + 52, yl, x + 142, yl, role="io", width=2.6)
            f.line(cx, yh, cx - 13, yh + 15, width=1.8)
            f.line(cx, yl, cx - 13, yl - 15, width=1.8)
            f.dot(cx, ym, "gold")
            f.wire((cx, ym), "h", x + 142, role="gold", width=2.2, dash=True, arrow=False)
        f.text(x + 97, 176, s1, 13.5, "f-ink", weight=700)
        f.text(x + 97, 200, s2, 12.5, "f-ink2")
    return f


@fig("bits_redhunt")
def redhunt():
    f = Fig(840, 330)
    a = f.box(14, 128, 164, 62, "找最早变红的线", "把波形往左拖到头", role="io", size=13.5)
    q = f.box(226, 128, 150, 62, "第 0 ns 就红？", None, role="ctl", size=13.5)
    f.wire(a.r, "h", q.x)
    f.wire((q.cx, q.y), "v", 54, "h", 432, role="ctl")
    f.wire((q.cx, q.y2), "v", 252, "h", 432, role="ctl")
    f.text(q.cx + 10, 82, "是", 13, "t-ctl", anchor="start", weight=700)
    f.text(q.cx + 10, 228, "不是，中途才红", 13, "t-ctl", anchor="start", weight=700)
    rows = [["从来没有人给过它值", "怎么办"], [("触发器没有复位", "hot"), "加复位，测试台里要真的复位一次"],
            [("例化时漏接了一根输入", "hot"), "看编译警告 dangling input port"], [("测试台忘了给输入初值", "hot"), "声明时写上初值"]]
    f.grid(432, 12, rows, [168, 226], rh=28, size=12.5)
    rows = [["那一刻，它的输入里", "怎么办"], [("有两个驱动者，意见不一", "hot"), "改用 logic 声明，编译时就会报错"],
            [("选择端变红了", "hot"), "接着往回追选择端"], [("下标超出了范围", "hot"), "看下标此刻是几"]]
    f.grid(432, 196, rows, [168, 226], rh=28, size=12.5)
    f.text(420, 322, "它的输入里有一根也是红的？那就换成那一根，从头再问一遍", 13, "t-hot", weight=700)
    return f


@fig("bits_pad")
def pad():
    f = Fig(840, 258)

    def dev(x, name, flip):
        f.group(x, 22, 250, 168, name, "io", size=13)
        y = 124
        if not flip:
            f.raw(f'<path d="M{x + 104},{y - 20} L{x + 146},{y} L{x + 104},{y + 20} Z" class="f-comb" stroke-width="1.6" stroke-linejoin="round"/>')
            f.wire((x + 48, y), "h", x + 104, arrow=False)
            f.text(x + 42, y, "out", 13, "f-ink", anchor="end", mono=True, weight=700)
            f.wire((x + 122, 78), "v", y - 12, role="ctl", arrow=False)
            f.text(x + 130, 78, "oe", 13, "t-ctl", anchor="start", mono=True, weight=700)
            f.wire((x + 146, y), "h", 420, role="gold", width=2.4, arrow=False)
            f.dot(x + 200, y, "gold")
            f.wire((x + 200, y), "v", 52, "h", x + 50, role="data", width=2)
            f.text(x + 42, 52, "in", 13, "t-data", anchor="end", mono=True, weight=700)
        else:
            f.raw(f'<path d="M{x + 146},{y - 20} L{x + 104},{y} L{x + 146},{y + 20} Z" class="f-comb" stroke-width="1.6" stroke-linejoin="round"/>')
            f.wire((x + 202, y), "h", x + 146, arrow=False)
            f.text(x + 208, y, "ext", 13, "f-ink", anchor="start", mono=True, weight=700)
            f.wire((x + 128, 78), "v", y - 12, role="ctl", arrow=False)
            f.text(x + 120, 78, "ext_oe", 13, "t-ctl", anchor="end", mono=True, weight=700)
            f.wire((x + 104, y), "h", 420, role="gold", width=2.4, arrow=False)
    dev(30, "你的芯片", False)
    dev(560, "线那头的器件", True)
    f.text(420, 146, "pad", 14.5, "t-gold", mono=True, weight=700)
    f.rect(410, 58, 20, 34, "f-io", 3, 'stroke-width="1.6"')
    f.line(420, 38, 420, 58)
    f.line(420, 92, 420, 124)
    f.line(404, 38, 436, 38, role="data", width=2.8)
    f.dot(420, 124, "gold")
    f.text(440, 75, "上拉电阻", 12, "f-ink2", anchor="start")
    f.text(444, 38, "电源", 12, "t-data", anchor="start", weight=650)
    f.text(420, 216, "oe = 1：三角形像一根导线，把 out 送上去；oe = 0：像断开了一样，这就是 z", 13.5, "f-ink", weight=650)
    f.text(420, 241, "两边都松手时，上拉电阻把线轻轻拉到 1，免得它悬空", 13, "f-ink2")
    return f


@fig("bits_vector")
def vector():
    f = Fig(840, 260)
    x, y, cw = 196, 52, 44
    v = "10100101"
    for i, c in enumerate(v):
        f.text(x + i * cw + cw / 2, 22, f"d[{7 - i}]", 12.5, "f-ink2", mono=True, weight=650)
    f.cells(x, y - 14, [(c, "comb" if i < 4 else "seq") for i, c in enumerate(v)], cw=cw, h=36, size=17)
    f.text(x - 16, y + 4, "d = 8'hA5", 14.5, "f-ink", anchor="end", mono=True, weight=700)
    f.brace(x, x + 4 * cw - 4, 88, "d[7:4] = 4'hA", up=False, role="comb", size=13)
    f.brace(x + 4 * cw + 4, x + 8 * cw, 88, "d[3:0] = 4'h5", up=False, role="seq", size=13)
    f.text(x + 8 * cw + 22, y - 2, "最高位在左边，", 12.5, "f-ink2", anchor="start")
    f.text(x + 8 * cw + 22, y + 17, "编号从 0 数起", 12.5, "f-ink2", anchor="start")
    y2 = 198
    f.wire((x + 6 * cw + 18, 122), "v", 142, "h", x + 2 * cw + 18, "v", y2 - 3, role="seq", width=2)
    f.wire((x + 2 * cw - 18, 122), "v", 162, "h", x + 6 * cw - 18, "v", y2 - 3, role="comb", width=2)
    f.cells(x, y2, [(c, "seq" if i < 4 else "comb") for i, c in enumerate("01011010")], cw=cw, h=36, size=17)
    f.text(x - 16, y2 + 18, "{d[3:0], d[7:4]}", 14.5, "f-ink", anchor="end", mono=True, weight=700)
    f.text(x + 8 * cw + 22, y2 + 9, "8'h5A：写在前面的，", 12.5, "f-ink2", anchor="start")
    f.text(x + 8 * cw + 22, y2 + 28, "放在高位", 12.5, "f-ink2", anchor="start")
    return f


@fig("bits_weights")
def weights():
    f = Fig(840, 214)
    for x0, title, ws, role, total in ((20, "当无符号数读", (8, 4, 2, 1), "io", "8 + 4 = 12"), (440, "当有符号数读：最高位的权变成负的", (-8, 4, 2, 1), "seq", "−8 + 4 = −4")):
        f.text(x0 + 190, 16, title, 14, "f-ink" if role == "io" else "t-seq", weight=700)
        for i, (b, w) in enumerate(zip("1100", ws)):
            x = x0 + 70 + i * 62
            r = role if i == 0 else "io"
            f.text(x + 26, 50, mi(w), 15, "t-seq" if w < 0 else "f-ink2", mono=True, weight=700)
            f.rect(x, 66, 52, 46, f"f-{r}" if b == "1" else "f-paper", 7, 'stroke-width="1.5"')
            f.text(x + 26, 89, b, 21, "f-ink" if b == "1" else "f-dim", mono=True, weight=700)
            f.text(x + 26, 134, mi(w) if b == "1" else "·", 15, ("t-seq" if w < 0 else "f-ink") if b == "1" else "f-dim", mono=True, weight=700)
        f.text(x0 + 58, 50, "权", 12.5, "f-ink2", anchor="end")
        f.text(x0 + 58, 134, "加起来", 12.5, "f-ink2", anchor="end")
        f.text(x0 + 190, 172, total, 18, "t-seq" if role == "seq" else "f-ink", mono=True, weight=700)
    f.line(420, 8, 420, 200, width=1, cls="s-dim")
    return f


def _wheel(f, cx, cy, R, unsigned=True, signed=True, shade=True):
    n = 16

    def at(v, r):
        t = v / n * 2 * math.pi
        return cx + r * math.sin(t), cy - r * math.cos(t)
    if shade:
        a, b = at(7.5, R + 11), at(15.5, R + 11)
        f.raw(f'<path d="M{cx:g},{cy:g} L{a[0]:.1f},{a[1]:.1f} A{R + 11:g},{R + 11:g} 0 0 1 {b[0]:.1f},{b[1]:.1f} Z" class="f-seq" style="stroke:none" opacity=".6"/>')
    f.raw(f'<circle cx="{cx:g}" cy="{cy:g}" r="{R:g}" class="b-none s-dim" stroke-width="1.6"/>')
    for k in range(n):
        p = at(k, R)
        f.dot(*p, r=2.8)
        if unsigned:
            q = at(k, R + 21)
            f.text(*q, str(k), 13, "f-ink", mono=True, weight=700)
        if signed:
            s = at(k, R - 18)
            f.text(*s, mi(k - 16 if k > 7 else k), 12, "t-seq" if k > 7 else "f-ink2", mono=True, weight=650)
    return at


@fig("bits_wheel")
def wheel():
    f = Fig(840, 352)
    at = _wheel(f, 190, 180, 112)
    f.text(190, 14, "同一个位置，两种读法", 14, "f-ink", weight=700)
    f.text(190, 170, "外圈：无符号", 12.5, "f-ink2", weight=650)
    f.text(190, 190, "内圈：有符号", 12.5, "t-seq", weight=650)
    f.text(190, 340, "橙色的一半最高位是 1，按有符号读是负数", 12.5, "t-seq", weight=600)
    # 右边：往回 4 步，等于往前 12 步
    cx, cy, R = 618, 180, 112
    at = _wheel(f, cx, cy, R, signed=False, shade=False)
    f.text(cx, 14, "往回走 4 步，等于往前走 12 步", 14, "f-ink", weight=700)

    def arc(a, b, r, role, big, sweep):
        p, q = at(a, r), at(b, r)
        f.raw(f'<path d="M{p[0]:.1f},{p[1]:.1f} A{r:g},{r:g} 0 {big} {sweep} {q[0]:.1f},{q[1]:.1f}" class="f-wire s-{role}" marker-end="url(#ah-{role})" style="stroke-width:2.8"/>')
    arc(5, 1.25, R - 20, "hot", 0, 0)
    arc(5, 16.75, R - 42, "mem", 1, 1)
    p, q = at(5, R), at(1, R)
    f.raw(f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="8" class="b-comb"/>')
    f.raw(f'<circle cx="{q[0]:.1f}" cy="{q[1]:.1f}" r="8" class="b-data"/>')
    f.text(cx, cy - 12, "5 − 4 = 1", 15, "t-hot", mono=True, weight=700)
    f.text(cx, cy + 14, "5 + 12 = 17", 15, "t-mem", mono=True, weight=700)
    f.text(cx, cy + 34, "绕过 0，剩下 1", 12, "t-mem", weight=650)
    f.text(cx, 340, "所以 −4 可以就写成 12 的样子：1100", 13, "f-ink2", weight=600)
    return f


@fig("bits_extend")
def extend():
    f = Fig(840, 206)
    for x0, title, fill, role, note in ((24, "当无符号数：左边补 0", "0", "io", "8 + 4 = 12，还是 12"), (444, "当有符号数：左边补符号位", "1", "seq", "−128 + 64 + 32 + 16 + 8 + 4 = −4，还是 −4")):
        f.text(x0 + 186, 14, title, 14, "f-ink" if role == "io" else "t-seq", weight=700)
        f.cells(x0 + 186, 34, list("1100"), cw=44, h=34, role="data", size=16)
        f.cells(x0 + 10, 122, [(fill, role)] * 4 + [(c, "data") for c in "1100"], cw=44, h=34, size=16)
        for i in range(4):
            xs = x0 + 186 + i * 44 + 22
            f.wire((xs, 70), "v", 119, role="data", width=1.6)
        if role == "seq":
            f.wire((x0 + 208, 82), "h", x0 + 32, "v", 119, role="seq", width=1.8)
            for i in range(1, 4):
                f.wire((x0 + 32 + 44 * i, 82), "v", 119, role="seq", width=1.8)
            f.dot(x0 + 208, 82, "seq")
        f.text(x0 + 186, 182, note, 13, "f-ink2", weight=600)
    f.line(420, 8, 420, 196, width=1, cls="s-dim")
    return f


@fig("bits_ops3")
def ops3():
    f = Fig(840, 262)
    cards = (("按位", "a & b", "一位对一位，结果还是 4 位"), ("逻辑", "a && b", "先各问一句“是不是 0”，结果 1 位"), ("缩减", "&a", "一个数的各位连着算，结果 1 位"))
    for k, (name, code, note) in enumerate(cards):
        x = 10 + k * 278
        f.rect(x, 8, 264, 246, "f-paper", 10, 'stroke-width="1.1"')
        f.text(x + 16, 28, name, 14, "f-ink", anchor="start", weight=700)
        f.text(x + 248, 28, code, 15, "t-comb", anchor="end", mono=True, weight=700)
        if k < 2:
            xc = x + 72 if k == 0 else x + 34
            f.cells(xc, 48, list("1100"), cw=34, h=28, role="data", size=14.5)
            f.cells(xc, 80, list("0110"), cw=34, h=28, role="data", size=14.5)
            f.text(xc - 10, 62, "a", 14, "f-ink", anchor="end", mono=True, weight=700)
            f.text(xc - 10, 94, "b", 14, "f-ink", anchor="end", mono=True, weight=700)
        else:
            f.cells(x + 72, 64, list("1100"), cw=34, h=28, role="data", size=14.5)
            f.text(x + 62, 78, "a", 14, "f-ink", anchor="end", mono=True, weight=700)
        if k == 0:
            for i in range(4):
                gx = x + 72 + i * 34 + 8
                f.raw(f'<path d="M{gx},{134} v8 a9,9 0 0 0 18,0 v-8 Z" class="f-comb" stroke-width="1.4"/>')
                f.line(gx + 5, 110, gx + 5, 134, width=1.2)
                f.line(gx + 13, 110, gx + 13, 134, width=1.2)
                f.line(gx + 9, 151, gx + 9, 170, width=1.2)
            f.cells(x + 72, 172, list("0100"), cw=34, h=30, role="comb", size=15)
        elif k == 1:
            for y, s in ((62, "不是 0"), (94, "不是 0")):
                f.pill(x + 214, y, s, "io", size=12)
            b = f.box(x + 78, 122, 112, 30, "都不是 0 吗", role="comb", size=12.5, rx=7)
            f.wire((x + 214, 105), "v", b.cy - 6, "h", b.x2 + 1, role="comb")
            f.wire((x + 239, 62), "h", x + 249, "v", b.cy + 6, "h", b.x2 + 1, role="comb")
            f.line(b.cx, b.y2, b.cx, 170, width=1.2)
            f.cells(b.cx - 17, 172, ["1"], cw=34, h=30, role="comb", size=15)
        else:
            g = [x + 72 + i * 34 + 17 for i in range(4)]
            for gx in g:
                f.line(gx, 94, gx, 118, width=1.2)
            f.raw(f'<path d="M{x + 80},118 H{x + 200} V128 Q{x + 200},152 {x + 140},152 Q{x + 80},152 {x + 80},128 Z" class="f-comb" stroke-width="1.4"/>')
            f.text(x + 140, 134, "全是 1 吗", 12, "f-ink")
            f.line(x + 140, 152, x + 140, 170, width=1.2)
            f.cells(x + 123, 172, ["0"], cw=34, h=30, role="comb", size=15)
        f.text(x + 132, 230, note, 12.5, "f-ink2", weight=600)
    return f


@fig("bits_ctx")
def ctx():
    f = Fig(840, 350)
    for x0, w, role in ((0, 4, "hot"), (424, 5, "mem")):
        f.text(x0 + 206, 15, f"y 有 {w} 位", 14.5, f"t-{role}", weight=700)
        cx = x0 + 176
        nodes = {"y": (cx, 52, "y ="), "sh": (cx, 122, ">> 1"), "add": (cx, 192, "+"), "a": (cx - 62, 262, "a"), "b": (cx + 62, 262, "b")}
        own = {"y": w, "sh": 4, "add": 4, "a": 4, "b": 4}
        for p, q in (("y", "sh"), ("sh", "add"), ("add", "a"), ("add", "b")):
            (x1, y1, _), (x2, y2, _) = nodes[p], nodes[q]
            f.line(x1, y1 + 19, x2, y2 - 19, width=1.4, cls="s-dim")
        for k, (x, y, s) in nodes.items():
            f.box(x - 34, y - 18, 68, 36, s, role="io" if k in "ab" else "comb" if k != "y" else "seq", mono=True, rx=7, size=15)
            f.text(x - 42, y, f"{own[k]}", 13, "f-dim", anchor="end", mono=True, weight=700)
            f.text(x + 42, y, f"{max(4, w)} 位" if k != "y" else f"{w} 位", 13, f"t-{role}" if k != "y" else "t-seq", anchor="start", weight=700)
        f.wire((x0 + 52, 274), "v", 112, role="io", width=1.8)
        f.text(x0 + 44, 190, "①\n自己\n几位", 12, "f-ink2", anchor="end")
        f.wire((x0 + 322, 48), "v", 272, role=role, width=2)
        f.text(x0 + 331, 160, "②\n按几位\n算", 12, f"t-{role}", anchor="start", weight=650)
        r = ("9 + 9 = 18，4 位只剩 0010，进位丢了", "0010 右移一位，y = 1") if w == 4 else ("9 + 9 = 18，5 位装得下 10010", "10010 右移一位，y = 9")
        f.text(x0 + 206, 306, r[0], 13, f"t-{role}", weight=650)
        f.text(x0 + 206, 330, r[1], 13.5, f"t-{role}", weight=700)
    f.line(420, 8, 420, 340, width=1, cls="s-dim")
    return f
