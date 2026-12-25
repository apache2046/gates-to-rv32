"""锁存器与触发器：手绘图。"""
from figlib import Fig
from reg import fig


# ───────────────────────── 几个共用的零件 ─────────────────────────
def vw(f, start, *steps, v=None, **kw):
    """一根线，颜色和粗细表示它此刻的值：1 青绿粗线，0 灰线，None 普通线。"""
    f.wire(start, *steps, role={1: "data", 0: "io"}.get(v), width={1: 2.8, 0: 1.9}.get(v, 1.7), arrow=False, **kw)


def vt(f, x, y, name, v=None, anchor="start", size=14):
    """名字，后面跟着值。"""
    cls = {1: "t-data", 0: "t-io"}.get(v, "f-ink")
    f.text(x, y, name if v is None else f"{name} = {v}", size, cls, anchor=anchor, mono=True, weight=700)


def pair(f, kind, x, y, vals=(None, None), dy=84, s=1.0, role="comb"):
    """两个首尾相接的门，(x, y) 是上面那个的左上角。返回上面的 a、下面的 b 两个输入和两个输出。"""
    g1, g2 = f.gate(kind, x, y, s=s, role=role), f.gate(kind, x, y + dy, s=s, role=role)
    p, n = vals
    m, xr = (g1["o"][1] + g2["o"][1]) / 2, g1["o"][0]
    role_of = lambda v: {1: "data", 0: "io"}.get(v)                                 # noqa: E731
    vw(f, g1["o"], "h", xr + 14, "v", m - 8, "h", x - 14, "v", g2["a"][1], "h", g2["a"][0], v=p, radius=4)
    vw(f, g2["o"], "h", xr + 24, "v", m + 8, "h", x - 24, "v", g1["b"][1], "h", g1["b"][0], v=n, radius=4)
    f.dot(xr + 14, g1["o"][1], role_of(p))
    f.dot(xr + 24, g2["o"][1], role_of(n))
    return {"a": g1["a"], "b": g2["b"], "p": g1["o"], "n": g2["o"], "xr": xr}


def ff(f, x, y, w=62, h=62, name="D", q="q", role="seq"):
    """触发器的符号：左边 d 和时钟三角，右边 q。返回各引脚的位置。"""
    f.box(x, y, w, h, role=role, rx=5)
    f.text(x + 12, y + 17, name, 13, "f-ink", mono=True, weight=700)
    f.text(x + w - 12, y + 17, q, 13, "f-ink", mono=True, weight=700)
    yc = y + h - 16
    f.raw(f'<path d="M{x:g},{yc - 7:g} L{x + 10:g},{yc:g} L{x:g},{yc + 7:g}" class="b-none s-{role}" stroke-width="1.5"/>')
    return {"d": (x, y + 17), "q": (x + w, y + 17), "c": (x, yc), "x2": x + w, "y2": y + h, "cx": x + w / 2}


# ───────────────────────── 能记住的环 ─────────────────────────
@fig("latchff_loop")
def loop():
    f = Fig(840, 282)
    for x0, q in ((0, 1), (424, 0)):
        nq = 1 - q
        f.text(x0 + 206, 16, f"停在 q = {q}", 14.5, "f-ink", weight=700)
        p = pair(f, "nor", x0 + 170, 48, (q, nq), dy=88, s=1.15)
        for pin, nm in ((p["a"], "r"), (p["b"], "s")):
            vw(f, (x0 + 92, pin[1]), "h", pin[0], v=0)
            vt(f, x0 + 84, pin[1], nm, 0, "end")
        vw(f, p["p"], "h", x0 + 296, v=q)
        vw(f, p["n"], "h", x0 + 296, v=nq)
        vt(f, x0 + 304, p["p"][1], "q", q)
        vt(f, x0 + 304, p["n"][1], "qn", nq)
        up = "上面的门看到 r = 0、qn = 0，输出 1" if q else "上面的门看到 qn = 1，输出 0"
        dn = "下面的门看到 q = 1，输出 0" if q else "下面的门看到 s = 0、q = 0，输出 1"
        f.text(x0 + 206, 212, dn if q else up, 13, "f-ink2")
        f.text(x0 + 206, 233, up if q else dn, 13, "f-ink2")
        f.text(x0 + 206, 258, f"绕了一圈，又回到 q = {q}：站得住", 13, "t-data" if q else "t-io", weight=700)
    f.line(420, 8, 420, 270, width=1, cls="s-dim")
    return f


@fig("latchff_ball")
def ball():
    f = Fig(840, 262)
    x0, x1, yb, hh = 40, 560, 214, 118

    def pt(u):                                          # 双谷曲线：(u² − 1)²，两个谷底在 u = ±1，山顶在 u = 0
        return x0 + (u + 1.62) / 3.24 * (x1 - x0), yb - hh * (u * u - 1) ** 2

    pts = [pt(-1.52 + k * 3.04 / 80) for k in range(81)]
    f.raw(f'<path d="M{pts[0][0]:.1f},{yb + 14} L' + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f' L{pts[-1][0]:.1f},{yb + 14} Z" class="f-io" style="stroke:none" opacity=".6"/>')
    f.raw('<path d="M' + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + '" class="b-none s-ink" stroke-width="2"/>')
    r = 12
    for u, role in ((-1, "io"), (1, "data")):
        x, y = pt(u)
        f.raw(f'<circle cx="{x:.1f}" cy="{y - r - 1:.1f}" r="{r}" class="b-{role}"/>')
    x, y = pt(0)
    f.raw(f'<circle cx="{x:.1f}" cy="{y - r - 1:.1f}" r="{r}" class="f-hot" stroke-width="2" stroke-dasharray="4 3"/>')
    f.text(pt(-1)[0], yb + 30, "停在 q = 0", 13.5, "t-io", weight=700)
    f.text(pt(1)[0], yb + 30, "停在 q = 1", 13.5, "t-data", weight=700)
    f.text(x, 36, "正好停在山顶：亚稳态", 13.5, "t-hot", weight=700)
    a, b = pt(-.74), pt(.74)
    f.raw(f'<path d="M{a[0] + 2:.0f},{a[1] - 26:.0f} Q{x - 74:.0f},{y - 28:.0f} {x - 22:.0f},{y - 22:.0f}" class="f-wire s-data" marker-end="url(#ah-data)" style="stroke-width:2"/>')
    f.raw(f'<path d="M{b[0] - 2:.0f},{b[1] - 26:.0f} Q{x + 74:.0f},{y - 28:.0f} {x + 22:.0f},{y - 22:.0f}" class="f-wire s-io" marker-end="url(#ah-io)" style="stroke-width:2"/>')
    f.text(160, 92, "s 往右推", 13, "t-data", weight=650)
    f.text(440, 92, "r 往左推", 13, "t-io", weight=650)
    for k, (t, d, role) in enumerate((("两个谷底", "不推就不动：这就是保持", "ink"), ("推过山顶", "才算翻过去：按的时间要够长", "ink"),
                                      ("停在山顶", "一点点噪声就会让它滚下去，\n往哪边、等多久都说不准", "hot"))):
        yy = 60 + k * 58
        f.text(596, yy, t, 14, "t-hot" if role == "hot" else "f-ink", anchor="start", weight=700)
        f.text(596, yy + (21 if "\n" not in d else 30), d, 12.5, "f-ink2", anchor="start")
    return f


# ───────────────────────── D 锁存器 ─────────────────────────
@fig("latchff_dlatch")
def dlatch():
    f = Fig(840, 254)
    f.rect(118, 34, 178, 176, "f-io", 10, 'stroke="none" opacity=".6"')
    f.rect(316, 34, 178, 176, "f-seq", 10, 'stroke="none" opacity=".45"')
    f.text(207, 18, "放不放行", 13.5, "f-ink2", weight=700)
    f.text(405, 18, "负责记住", 13.5, "t-seq", weight=700)
    a, b = f.gate("nand", 222, 60, s=1.1), f.gate("nand", 222, 144, s=1.1)
    p = pair(f, "nand", 366, a["o"][1] - 34 * 1.1 * .28, dy=84 - 34 * 1.1 * .0 + (b["o"][1] - a["o"][1] - 84) + 34 * 1.1 * (.28 - .72), s=1.1)
    n = f.gate("not", 142, b["b"][1] - 13.6, s=.8)
    f.wire((78, a["a"][1]), "h", a["a"][0], arrow=False)
    f.dot(128, a["a"][1])
    f.wire((128, a["a"][1]), "v", n["a"][1], "h", n["a"][0], arrow=False)
    f.wire(n["o"], "h", b["b"][0], arrow=False)
    ym = (a["b"][1] + b["a"][1]) / 2
    f.wire((78, ym), "h", 200, role="ctl", arrow=False, width=2)
    f.dot(200, ym, "ctl")
    f.wire((200, a["b"][1]), "v", b["a"][1], role="ctl", arrow=False, width=2)
    f.wire((200, a["b"][1]), "h", a["b"][0], role="ctl", arrow=False, width=2)
    f.wire((200, b["a"][1]), "h", b["a"][0], role="ctl", arrow=False, width=2)
    f.wire(a["o"], "h", p["a"][0], arrow=False)
    f.wire(b["o"], "h", p["b"][0], arrow=False)
    f.text(306, a["o"][1] - 11, "sn", 12, "f-dim", mono=True, weight=700)
    f.text(306, b["o"][1] + 12, "rn", 12, "f-dim", mono=True, weight=700)
    vt(f, 70, a["a"][1], "d", anchor="end")
    f.text(70, ym, "en", 14, "t-ctl", anchor="end", mono=True, weight=700)
    f.wire(p["p"], "h", 520)
    f.wire(p["n"], "h", 520)
    vt(f, 528, p["p"][1], "q")
    vt(f, 528, p["n"][1], "qn")
    f.grid(600, 62, [["en", "d", "q 接下来是"], [("1", "mem"), "0", "0"], [("1", "mem"), "1", "1"], ["0", "0 或 1", "原来的值"]], [40, 62, 100], rh=30, size=13)
    f.text(701, 206, "en = 1 透明，en = 0 保持", 13, "f-ink2", weight=600)
    f.text(207, 230, "en = 0 时 sn、rn 都是 1", 12.5, "f-ink2")
    f.text(405, 230, "sn、rn 都是 1 就保持", 12.5, "t-seq", weight=600)
    return f


# ───────────────────────── 主从触发器 ─────────────────────────
@fig("latchff_ms")
def ms():
    f = Fig(840, 286)

    def door(x, y, open_, h=54):
        """房间左墙上的门：开着是一条斜出去的线，关着是一道实心的门。"""
        if open_:
            f.raw(f'<path d="M{x:g},{y:g} l-20,-17" class="f-wire s-mem" style="stroke-width:4"/>')
        else:
            f.raw(f'<path d="M{x:g},{y:g} v{h:g}" class="f-wire s-hot" style="stroke-width:5"/>')

    for k, (clk, title, note) in enumerate(((0, "clk = 0", "第一扇门开着，m 跟着 d 走；第二扇关着，q 不动"),
                                            (1, "clk = 1", "第一扇门关上，m 不再变；第二扇打开，把 m 送到 q"))):
        y0 = 34 + k * 134
        f.pill(56, y0 + 40, title, "seq", size=13, mono=True)
        for j, nm in enumerate(("主锁存器", "从锁存器")):
            x = 210 + j * 190
            open_ = (j == 0) == (clk == 0)
            f.raw(f'<path d="M{x:g},{y0 + 12:g} V{y0:g} H{x + 108:g} V{y0 + 80:g} H{x:g} V{y0 + 68:g}" class="b-none s-ink" stroke-width="2.4" stroke-linejoin="round"/>')
            f.text(x + 54, y0 + 26, nm, 14, "f-ink", weight=700)
            f.text(x + 54, y0 + 50, "开着" if open_ else "关着，记住", 12.5, "t-mem" if open_ else "t-hot", weight=700)
            door(x, y0 + 13, open_)
        f.wire((130, y0 + 40), "h", 250 if clk == 0 else 199, role="data" if clk == 0 else "io", width=3, dash=clk == 1)
        f.wire((319, y0 + 40), "h", 389 if clk == 0 else 440, role="data", width=3, dash=False)
        f.wire((509, y0 + 40), "h", 572, role="io" if clk == 0 else "data", width=3)
        f.text(122, y0 + 40, "d", 15, "f-ink", anchor="end", mono=True, weight=700)
        f.text(354, y0 + 24, "m", 14, "f-ink", mono=True, weight=700)
        f.text(580, y0 + 40, "q", 15, "f-ink", anchor="start", mono=True, weight=700)
        f.text(334, y0 + 101, note, 13, "f-ink2")
    f.line(614, 16, 614, 270, width=1, cls="s-dim")
    f.text(730, 26, "画电路图时的符号", 13.5, "f-ink2", weight=700)
    r = ff(f, 692, 60, 78, 78)
    f.wire((664, r["d"][1]), "h", r["d"][0], arrow=False)
    f.wire((664, r["c"][1]), "h", r["c"][0], role="seq", arrow=False)
    f.wire(r["q"], "h", 798, arrow=False)
    f.text(657, r["d"][1], "d", 13, "f-ink", anchor="end", mono=True, weight=700)
    f.text(657, r["c"][1], "clk", 13, "t-seq", anchor="end", mono=True, weight=700)
    f.text(805, r["q"][1], "q", 13, "f-ink", anchor="start", mono=True, weight=700)
    f.text(730, 172, "小三角的意思：\n看的是这根线的边沿", 12.5, "f-ink2")
    f.note(730, 236, "两扇门轮流开，d 没有\n机会一路走到 q", "gold")
    return f


def tgate(f, x, y, clk, below=False, w=40, h=26):
    """传输门：两个三角尖对尖。clk 写它在 clk 是几的时候接通。返回左右两端。"""
    role = "mem" if clk else "ctl"
    f.raw(f'<path d="M{x:g},{y - h / 2:g} L{x + w:g},{y + h / 2:g} V{y - h / 2:g} L{x:g},{y + h / 2:g} Z" class="f-{role}" stroke-width="1.6" stroke-linejoin="round"/>')
    f.text(x + w / 2, y + (h / 2 + 12 if below else -h / 2 - 12), f"clk = {clk} 通", 12, f"t-{role}", weight=700)
    return {"l": (x, y), "r": (x + w, y)}


def inv_left(f, x, y, s=.8):
    """朝左的反相器：x 是右边的输入。返回输出端的 x。"""
    w, h = 38 * s, 34 * s
    f.raw(f'<path d="M{x:g},{y - h / 2:g} L{x - w:g},{y:g} L{x:g},{y + h / 2:g} Z" class="f-comb" stroke-width="1.5" stroke-linejoin="round"/>')
    f.raw(f'<circle cx="{x - w - 4 * s:g}" cy="{y:g}" r="{3.6 * s:g}" class="f-comb" stroke-width="1.5"/>')
    return x - w - 8 * s


@fig("latchff_tg")
def tg():
    f = Fig(840, 262)
    y, y2, out = 80, 156, None
    for x0, name, cls, first, second in ((120, "主锁存器", "f-io", 0, 1), (408, "从锁存器", "f-seq", 1, 0)):
        f.rect(x0, 32, 256, 170, cls, 12, 'stroke="none" opacity=".5"')
        f.text(x0 + 128, 16, name, 13.5, "f-ink2" if first == 0 else "t-seq", weight=700)
        t = tgate(f, x0 + 24, y, first)
        f.wire((x0 - 32 if out is None else out, y), "h", t["l"][0], arrow=False)
        i = f.gate("not", x0 + 124, y - 15.3, s=.9)
        f.wire(t["r"], "h", i["a"][0], arrow=False)
        a, b = x0 + 88, x0 + 214                         # 存储点，和它的反
        f.dot(a, y)
        f.dot(b, y)
        f.wire((b, y), "v", y2, "h", b - 22, arrow=False)
        back = inv_left(f, b - 22, y2)
        t2 = tgate(f, a + 14, y2, second, below=True)
        f.wire((back, y2), "h", t2["r"][0], arrow=False)
        f.wire(t2["l"], "h", a, "v", y, arrow=False)
        f.text(x0 + 151, y + 42, "绕回来，自己维持", 12, "f-ink2")
        out = i["o"][0]
    vt(f, 80, y, "d", anchor="end")
    f.wire((out, y), "h", 720, arrow=False)
    vt(f, 728, y, "q")
    n = f.gate("not", 700, y + 46, s=.8)
    f.dot(684, y)
    f.wire((684, y), "v", n["a"][1], "h", n["a"][0], arrow=False)
    f.wire(n["o"], "h", 752, arrow=False)
    vt(f, 760, n["o"][1], "qn")
    f.text(420, 226, "图上还差一个产生 clkn 的反相器。4 个传输门 8 个晶体管，6 个反相器 12 个，一共 20 个；", 13, "f-ink2")
    f.text(420, 247, "前面与非门的那一种，两个锁存器各 18 个，加一个反相器，一共 38 个", 13, "f-ink2")
    return f


@fig("latchff_family")
def family():
    f = Fig(840, 392)

    def cell(x, y, title, rule):
        f.rect(x, y, 404, 176, "f-paper", 10, 'stroke-width="1.1"')
        f.text(x + 16, y + 20, title, 14, "f-ink", anchor="start", weight=700)
        f.text(x + 388, y + 20, rule, 12.5, "f-ink2", anchor="end")
        r = ff(f, x + 296, y + 62, 62, 66)
        f.wire(r["q"], "h", x + 392, arrow=False)
        return r

    # 带使能
    x, y = 8, 8
    r = cell(x, y, "带使能", "en = 0 时把旧值再存一遍")
    m = f.mux(x + 170, y + 50, h=58)
    f.wire(m["o"], "h", r["d"][0], arrow=False)
    f.wire((x + 74, m["i"][1][1]), "h", m["i"][1][0], arrow=False)
    f.text(x + 66, m["i"][1][1], "d", 13.5, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((x + 183, y + 140), "v", m["s"][1] + 1, role="ctl", arrow=False)
    f.text(x + 183, y + 152, "en", 13.5, "t-ctl", mono=True, weight=700)
    f.wire((x + 376, r["q"][1]), "v", y + 40, "h", x + 130, "v", m["i"][0][1], "h", m["i"][0][0], role="data", arrow=False)
    f.dot(x + 376, r["q"][1], "data")
    # 同步复位
    x, y = 428, 8
    r = cell(x, y, "带同步复位", "rst = 1 时送进去的是 0")
    g = f.gate("and", x + 170, r["d"][1] - 17)
    f.wire(g["o"], "h", r["d"][0], arrow=False)
    f.wire((x + 74, g["a"][1]), "h", g["a"][0], arrow=False)
    f.text(x + 66, g["a"][1], "d", 13.5, "f-ink", anchor="end", mono=True, weight=700)
    n = f.gate("not", x + 100, y + 98, s=.8)
    f.wire((x + 74, n["a"][1]), "h", n["a"][0], role="ctl", arrow=False)
    f.wire(n["o"], "h", x + 152, "v", g["b"][1], "h", g["b"][0], role="ctl", arrow=False)
    f.text(x + 66, n["a"][1], "rst", 13.5, "t-ctl", anchor="end", mono=True, weight=700)
    # T
    x, y = 8, 200
    r = cell(x, y, "T（toggle）", "t = 1 时翻转")
    g = f.gate("xor", x + 170, r["d"][1] - 17)
    f.wire(g["o"], "h", r["d"][0], arrow=False)
    f.wire((x + 74, g["b"][1]), "h", g["b"][0], arrow=False)
    f.text(x + 66, g["b"][1], "t", 13.5, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((x + 376, r["q"][1]), "v", y + 40, "h", x + 130, "v", g["a"][1], "h", g["a"][0], role="data", arrow=False)
    f.dot(x + 376, r["q"][1], "data")
    f.text(x + 193, y + 142, "异或：0 照样通过，1 取反", 12, "f-ink2")
    # JK
    x, y = 428, 200
    r = cell(x, y, "JK", "j 置 1，k 清 0，都是 1 就翻转")
    b = f.box(x + 96, y + 58, 152, 62, "(j & ~q) | (~k & q)", role="comb", mono=True, size=11.5)
    f.wire((b.x2, r["d"][1]), "h", r["d"][0], arrow=False)
    for nm, dy in (("j", 28), ("k", 46)):
        f.wire((x + 74, y + 58 + dy), "h", b.x, arrow=False)
        f.text(x + 66, y + 58 + dy, nm, 13.5, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((x + 376, r["q"][1]), "v", y + 40, "h", x + 172, "v", b.y, role="data", arrow=False)
    f.dot(x + 376, r["q"][1], "data")
    f.text(x + 172, y + 142, "它要看现在的 q", 12, "f-ink2")
    return f


# ───────────────────────── 时间 ─────────────────────────
@fig("latchff_window")
def window():
    f = Fig(840, 292)
    xe, x0, x1 = 430, 150, 800                          # 时钟沿、左右边界
    su, ho, tq = 118, 46, 150
    f.rect(xe - su, 40, su + ho, 126, "f-hot", 4, 'stroke="none" opacity=".75"')
    f.text(xe + (ho - su) / 2, 22, "d 在这一段里不许变", 13.5, "t-hot", weight=700)
    # clk
    f.raw(f'<path d="M{x0},82 H{xe} V54 H{x1}" class="f-wire s-seq" style="stroke-width:2.4"/>')
    f.text(x0 - 14, 68, "clk", 14, "t-seq", anchor="end", mono=True, weight=700)
    # d
    def bus(a, b, y, role, s, dash=False):
        f.raw(f'<path d="M{a:g},{y + 13:g} L{a + 7:g},{y:g} H{b - 7:g} L{b:g},{y + 13:g} L{b - 7:g},{y + 26:g} H{a + 7:g} Z" class="f-{role}" stroke-width="1.5" stroke-linejoin="round"/>')
        f.text((a + b) / 2, y + 13, s, 12.5, "f-ink", weight=650)
    yd, yq = 118, 214
    bus(x0, xe - su, yd, "io", "旧的数据，随便变")
    bus(xe - su, xe + ho, yd, "data", "稳定的 d")
    bus(xe + ho, x1, yd, "io", "可以换成下一个了")
    f.text(x0 - 14, yd + 13, "d", 14, "f-ink", anchor="end", mono=True, weight=700)
    bus(x0, xe + tq, yq, "io", "q 还是旧值")
    bus(xe + tq, x1, yq, "data", "q = 沿上的 d")
    f.text(x0 - 14, yq + 13, "q", 14, "f-ink", anchor="end", mono=True, weight=700)
    for x in (xe,):
        f.line(x, 40, x, 262, role="hot", width=1.6, dash=True)
    f.line(xe - su, 40, xe - su, 184, width=1, cls="s-dim")
    f.line(xe + ho, 40, xe + ho, 184, width=1, cls="s-dim")
    f.line(xe + tq, 196, xe + tq, 262, width=1, cls="s-dim")
    for a, b, y, s, role in ((xe - su, xe, 180, "建立时间 setup", "hot"), (xe, xe + ho, 180, "保持时间 hold", "hot"), (xe, xe + tq, 256, "时钟到输出 clock-to-Q", "data")):
        f.wire((a + 1, y), "h", b - 1, role=role, both=True, width=1.6)
        if s.startswith("保持"):
            f.text(b + 8, y + 1, s, 12.5, "t-hot", anchor="start", weight=700)
        else:
            f.text((a + b) / 2, y + (16 if role == "data" else 17), s, 12.5, f"t-{role}", weight=700)
    f.text(xe - 8, 276, "上升沿", 12.5, "t-hot", anchor="end", weight=700)
    return f


@fig("latchff_path")
def path():
    f = Fig(840, 296)
    y = 24
    a, b = ff(f, 150, y, 66, 70), ff(f, 620, y, 66, 70)
    c = f.rect(318, y - 6, 200, 60, "f-comb", 28, 'stroke-width="1.5"')
    f.text(c.cx, c.cy - 9, "组合逻辑", 14, "f-ink", weight=700)
    f.text(c.cx, c.cy + 11, "这里一共 8 ns", 12, "f-ink2")
    f.wire(a["q"], "h", c.x, role="data", width=2.4)
    f.wire((c.x2, b["d"][1]), "h", b["d"][0], role="data", width=2.4)
    f.wire((104, a["d"][1]), "h", a["d"][0], arrow=False)
    f.wire(b["q"], "h", 734, arrow=False)
    f.text(97, a["d"][1], "d", 13.5, "f-ink", anchor="end", mono=True, weight=700)
    f.text(264, a["q"][1] - 13, "q1", 13, "t-data", mono=True, weight=700)
    f.text(568, a["q"][1] - 13, "d2", 13, "t-data", mono=True, weight=700)
    f.text(742, b["q"][1], "q2", 13.5, "f-ink", anchor="start", mono=True, weight=700)
    f.wire((104, y + 96), "h", 596, "v", b["c"][1], "h", b["c"][0], role="seq", arrow=False)
    f.wire((128, y + 96), "v", a["c"][1], "h", a["c"][0], role="seq", arrow=False)
    f.dot(128, y + 96, "seq")
    f.text(97, y + 96, "clk", 13.5, "t-seq", anchor="end", mono=True, weight=700)
    # 时间条：1 ns = 46 px
    k, x0, yb = 46, 78, 182
    parts = [("时钟到输出 3", 3, "seq"), ("组合逻辑 8", 8, "comb"), ("建立 1.5", 1.5, "hot")]
    x = x0
    for s, t, role in parts:
        f.box(x, yb, t * k, 34, s, role=role, rx=3, size=13 if t > 2 else 11.5)
        x += t * k
    f.text(x + 10, yb + 17, "= 12.5 ns", 14, "f-ink", anchor="start", mono=True, weight=700)
    for xe, s in ((x0, "这个沿"), (x, "下一个沿最早只能在这里")):
        f.line(xe, yb - 14, xe, yb + 62, role="hot", width=1.6, dash=True)
        f.text(xe + (0 if s == "这个沿" else 0), yb + 74, s, 12.5, "t-hot", weight=700)
    f.wire((x0 + 2, yb + 50), "h", x - 2, both=True, role="seq", width=1.6)
    f.text((x0 + x) / 2, yb + 62, "时钟周期至少要这么长", 12.5, "t-seq", weight=700)
    f.text((x0 + x) / 2, yb - 16, "从左边的沿出发，赶到右边，还要提前一点到", 12.5, "f-ink2")
    return f


@fig("latchff_hold2")
def hold2():
    f = Fig(840, 356)

    def panel(y0, title, role, two):
        f.text(20, y0 + 8, title, 14.5, f"t-{role}", anchor="start", weight=700)
        xa, xb = 170, 610                                # 前一个沿、后一个沿
        for nm, dy in (("左边触发器的 clk", 34), ("右边触发器的 clk", 118)):
            y = y0 + dy
            f.raw(f'<path d="M120,{y + 20} H{xa} V{y} H{(xa + xb) / 2:g} V{y + 20} H{xb} V{y} H720" class="f-wire s-seq" style="stroke-width:2"/>')
            f.text(110, y + 10, nm, 12, "f-ink2", anchor="end")
        if two:
            f.wire((xa, y0 + 44), "to", xb - 6, y0 + 113, role=role, width=2.4)
            f.text(xa + 34, y0 + 92, "数据有一整个周期可以赶路", 13, f"t-{role}", anchor="start", weight=700)
        else:
            f.wire((xa, y0 + 44), "to", xa + 13, y0 + 114, role=role, width=2.4)
            f.text(xa + 34, y0 + 87, "新数据不许来得太快，不然右边还没有存好旧的", 13, f"t-{role}", anchor="start", weight=700)
        return xa, xb

    panel(4, "建立时间：看的是下一个沿", "mem", True)
    f.text(752, 78, "周期放长，", 13, "t-mem", anchor="start", weight=700)
    f.text(752, 98, "时间就多了", 13, "t-mem", anchor="start", weight=700)
    f.line(20, 172, 820, 172, width=1, cls="s-dim")
    panel(188, "保持时间：看的是同一个沿", "hot", False)
    f.text(752, 262, "周期多长，", 13, "t-hot", anchor="start", weight=700)
    f.text(752, 282, "都帮不上忙", 13, "t-hot", anchor="start", weight=700)
    return f


@fig("latchff_sync2")
def sync2():
    f = Fig(840, 210)
    a, b = ff(f, 230, 40, 66, 70), ff(f, 430, 40, 66, 70)
    f.pill(96, a["d"][1], "按键、别的时钟", "io", size=12.5)
    f.wire((156, a["d"][1]), "h", a["d"][0], role="hot", width=2.2)
    f.wire(a["q"], "h", b["d"][0], role="hot", width=2.2, dash=True)
    f.wire(b["q"], "h", 620, role="data", width=2.4)
    f.text(363, a["q"][1] - 14, "可能不稳", 12.5, "t-hot", weight=700)
    f.text(558, a["q"][1] - 14, "稳了", 12.5, "t-data", weight=700)
    f.box(622, 32, 150, 50, "你的电路", "只用这一根", role="comb")
    f.wire((170, 142), "h", 406, "v", b["c"][1], "h", b["c"][0], role="seq", arrow=False)
    f.wire((206, 142), "v", a["c"][1], "h", a["c"][0], role="seq", arrow=False)
    f.dot(206, 142, "seq")
    f.text(162, 142, "clk", 13.5, "t-seq", anchor="end", mono=True, weight=700)
    f.text(263, 166, "第一只：迟早会有一次\n正好碰上窗口", 12.5, "f-ink2")
    f.text(473, 166, "第二只：一个周期之后再看，\n那时多半已经倒向一边", 12.5, "f-ink2")
    return f


@fig("latchff_rtl")
def rtl():
    f = Fig(840, 240)
    xs = (40, 318, 596)
    for i, x in enumerate(xs):
        for k in range(3):
            f.raw(f'<rect x="{x + 64 + 6 * k}" y="{34 + 6 * k}" width="46" height="96" rx="5" class="f-seq" stroke-width="1.4"/>')
        f.text(x + 99, 94, "一组\n寄存器", 12, "f-ink", weight=700)
        f.wire((x + 99, 182), "v", 142, role="seq", arrow=False)
        f.raw(f'<path d="M{x + 92},{142} l7,-9 l7,9" class="b-none s-seq" stroke-width="1.5"/>')
        f.dot(x + 99, 182, "seq")
    for x in xs[:2]:
        c = f.rect(x + 170, 58, 132, 60, "f-comb", 28, 'stroke-width="1.5"')
        f.text(c.cx, c.cy, "组合逻辑", 13.5, "f-ink", weight=700)
        f.wire((x + 123, 88), "h", c.x, role="data", width=2.4)
        f.wire((c.x2, 88), "h", x + 342, role="data", width=2.4)
    f.wire((40, 182), "h", 720, role="seq", arrow=False, width=2)
    f.text(32, 182, "clk", 13.5, "t-seq", anchor="end", mono=True, weight=700)
    f.wire((719, 88), "h", 760, "v", 14, "h", 276, "v", 57, role="data", width=1.8, dash=True)
    f.text(630, 30, "算出来的结果也可以绕回去", 12.5, "t-data", anchor="end", weight=600)
    f.text(400, 212, "时钟沿一到，所有寄存器同时换值；两个沿之间，组合逻辑慢慢稳定", 13.5, "f-ink2", weight=600)
    return f
