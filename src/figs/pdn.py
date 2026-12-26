"""pdn 一章的手绘图。电源用金色，地用灰色；受影响的线 v 用蓝色，旁边的线 a 用红色。"""
from figlib import Fig
from reg import fig


def res(f, x1, x2, y, role="gold", label="", below=True):
    """横着的电阻：小方框，两头各留一段线。"""
    m, w = (x1 + x2) / 2, min(44, (x2 - x1) * 0.6)
    f.line(x1, y, m - w / 2, y, role=role, width=2)
    f.rect(m - w / 2, y - 7, w, 14, f"f-{role}", 2, 'stroke-width="1.6"')
    f.line(m + w / 2, y, x2, y, role=role, width=2)
    if label:
        f.text(m, y + (20 if below else -18), label, 11.5, f"t-{role}", weight=650)


def cap_v(f, x, y1, y2, role="gold", w=15):
    """竖着的电容，上端 y1，下端 y2。"""
    m = (y1 + y2) / 2
    f.line(x, y1, x, m - 4, role=role, width=2)
    f.line(x - w, m - 4, x + w, m - 4, role=role, width=2.8)
    f.line(x - w, m + 4, x + w, m + 4, role=role, width=2.8)
    f.line(x, m + 4, x, y2, role=role, width=2)


def coil(f, x1, x2, y, role="gold", n=4):
    """横着的电感：几个半圆。"""
    r = (x2 - x1) / (2 * n)
    d = f"M{x1:g},{y:g} " + " ".join(f"a{r:g},{r:g} 0 0 1 {2 * r:g},0" for _ in range(n))
    f.raw(f'<path d="{d}" class="b-none s-{role}" stroke-width="2.2"/>')


def ground(f, x, y, role="io"):
    for k, w in enumerate((12, 8, 4)):
        f.line(x - w, y + 4 * k, x + w, y + 4 * k, role=role, width=2)


# ───────────────────────── 1 线的三件坏事 ─────────────────────────
@fig("pdn_three")
def three():
    f = Fig(860, 262)
    for k, (title, sub) in enumerate((("远处的单元吃不饱", "电源条有电阻，走得越远电压越低"), ("两根线互相推", "隔壁一动，这根线跟着晃一下，或者慢下来"), ("金属被慢慢搬走", "电流太密，几年以后线断了"))):
        x = 8 + k * 288
        f.rect(x, 8, 268, 246, "f-box", 10)
        f.text(x + 134, 32, title, 14.5, weight=700)
        f.text(x + 134, 232, sub, 11.8, "f-ink2")
    # 一：电压一级一级往下掉
    f.line(32, 84, 252, 84, role="gold", width=3)
    f.text(32, 66, "电源条", 11.5, "t-gold", anchor="start", weight=650)
    for k, h in enumerate((80, 73, 67, 62, 58)):
        x = 38 + k * 44
        f.line(x + 14, 86, x + 14, 118, role="gold", width=1.6)
        f.rect(x, 120 + 80 - h, 28, h, "f-gold", 2, 'stroke-width="1.2"')
    f.line(32, 120, 252, 120, role="io", width=1.2, dash=True)
    f.line(32, 200, 252, 200, role="io", width=1.4)
    f.text(142, 212, "每个单元实际拿到的电压", 11.5, "f-ink2")
    # 二：两根并排的线
    f.text(318, 84, "a", 14, "t-hot", weight=700, mono=True)
    f.text(318, 168, "v", 14, "t-comb", weight=700, mono=True)
    f.line(332, 84, 432, 84, role="hot", width=5)
    f.line(332, 168, 432, 168, role="comb", width=5)
    for x in (352, 382, 412):
        cap_v(f, x, 88, 164, "io", 9)
    f.raw('<path d="M456,104 H476 L484,66 H546" class="b-none s-hot" stroke-width="2.4" stroke-linejoin="round"/>')
    f.raw('<path d="M456,184 H476 C482,184 484,150 488,150 C496,150 500,184 520,184 H546" class="b-none s-comb" stroke-width="2.4" stroke-linejoin="round"/>')
    f.text(442, 212, "v 自己没有动，却冒出一个尖", 11.5, "f-ink2")
    # 三：空洞
    f.rect(618, 104, 218, 38, "f-hot", 3, 'stroke-width="1.5"')
    f.raw('<path d="M636,143 V128 q3,-14 18,-12 q14,3 11,27 Z" class="b-paper s-hot" stroke-width="1.5"/>')
    f.rect(622, 143, 24, 44, "f-io", 2, 'stroke-width="1.4"')
    f.rect(808, 143, 24, 44, "f-io", 2, 'stroke-width="1.4"')
    f.wire((690, 123), "h", 800, role="data", width=2)
    f.text(742, 112, "电子", 11.5, "t-data", weight=650)
    f.text(652, 84, "空洞", 12, "t-hot", weight=700)
    f.line(652, 93, 652, 116, role="hot", width=1.2)
    f.text(634, 200, "通孔", 11.5, "f-ink2")
    f.text(820, 200, "通孔", 11.5, "f-ink2")
    return f


# ───────────────────────── 2 电从哪里来 ─────────────────────────
@fig("pdn_path")
def path():
    f = Fig(860, 262)
    steps = [("电路板\n1.8 V", "", "io", 76), ("封装的引线", "2.65 nH\n0.29 Ω", "gold", 92), ("第 5 层\n电源条", "0.018 Ω/µm", "gold", 92), ("一个\n大通孔", "0.38 Ω", "gold", 76), ("第 4 层\n电源条", "0.029 Ω/µm", "gold", 92),
             ("十三个\n小通孔", "2.6 Ω", "gold", 82), ("第 1 层\n轨道", "0.26 Ω/µm", "gold", 88)]
    x, y = 10, 26
    last = None
    for t, r, role, w in steps:
        b = f.box(x, y, w, 52, t, role=role, size=13)
        if r:
            f.text(b.cx, y + 70 + (8 if "\n" in r else 0), r, 11.8, "f-ink", mono=False, weight=650)
        if last:
            f.wire(last.r, "h", b.x, role="gold", width=2)
        last, x = b, x + w + 21
    c = f.box(764, 100, 86, 56, "单元", "取走电流", role="comb")
    f.wire(last.r, "h", c.cx, "v", c.y, role="gold", width=2)
    f.wire((c.cx, c.y2), "v", 212, "h", 48, "v", 82, role="io", width=2)
    f.text(430, 197, "地走的是同样一条路，一样长，一样有电阻：第 1 层轨道、小通孔、第 4 层、大通孔、第 5 层、引线、电路板", 12, "f-ink2")
    f.text(430, 238, "单元真正得到的 = 1.8 V − 去的路上掉的 − 回的路上抬高的", 13, "f-ink", weight=650)
    return f


# ───────────────────────── 3 拿掉一个节点 ─────────────────────────
@fig("pdn_star")
def star():
    f = Fig(860, 282)
    pos = {"a": (70, 60), "b": (330, 60), "c": (200, 226)}
    n = (200, 118)
    for ox, after in ((0, False), (450, True)):
        P = {k: (x + ox, y) for k, (x, y) in pos.items()}
        if not after:
            for k, (x, y) in P.items():
                f.line(n[0], n[1], x, y, role="gold", width=2.4)
            for t, x, y in (("ga", 128, 104), ("gb", 272, 104), ("gc", 218, 172)):
                f.text(x, y, t, 13, "t-gold", weight=700, mono=True)
            f.raw(f'<circle cx="{n[0]}" cy="{n[1]}" r="17" class="f-hot" stroke-width="1.8"/>')
            f.text(n[0], n[1], "n", 14, "t-hot", weight=700, mono=True)
            f.wire((n[0], n[1] - 18), "v", 56, role="hot", width=2)
            f.text(200, 44, "取走电流 p", 12, "t-hot", weight=650)
        else:
            for u, v in (("a", "b"), ("b", "c"), ("a", "c")):
                f.line(*P[u], *P[v], role="gold", width=2.4)
            for t, x, y, an in (("ga·gb / G", 650, 44, "middle"), ("gb·gc / G", 736, 152, "start"), ("ga·gc / G", 566, 152, "end")):
                f.text(x, y, t, 12.5, "t-gold", weight=700, mono=True, anchor=an)
        for k, (x, y) in P.items():
            f.raw(f'<circle cx="{x}" cy="{y}" r="17" class="f-comb" stroke-width="1.8"/>')
            f.text(x, y, k, 14, "t-comb", weight=700, mono=True)
    f.wire((388, 128), "h", 462, role="io", width=2.4)
    f.text(425, 112, "拿掉 n", 12.5, "f-ink", weight=650)
    for x, y, t, dx in ((520, 60, "p·ga / G", -1), (780, 60, "p·gb / G", 1)):
        f.wire((x + 17 * dx, y), "dh", 30 * dx, role="hot", width=2)
    f.text(476, 88, "p·ga / G", 12, "t-hot", weight=650, mono=True)
    f.text(822, 88, "p·gb / G", 12, "t-hot", weight=650, mono=True)
    f.wire((650, 243), "v", 266, role="hot", width=2)
    f.text(664, 262, "p·gc / G", 12, "t-hot", weight=650, mono=True, anchor="start")
    f.text(200, 268, "G = ga + gb + gc", 13, "f-ink", weight=650, mono=True)
    return f


# ───────────────────────── 4 封装的电感、片上的电容 ─────────────────────────
@fig("pdn_rlc")
def rlc():
    f = Fig(860, 246)
    y, g = 70, 196
    f.raw(f'<circle cx="60" cy="{(y + g) / 2}" r="20" class="f-gold" stroke-width="1.8"/>')
    f.text(60, (y + g) / 2, "1.8 V", 12, "t-gold", weight=700)
    f.line(60, y, 60, (y + g) / 2 - 20, role="gold", width=2)
    f.line(60, (y + g) / 2 + 20, 60, g, role="io", width=2)
    f.line(60, y, 130, y, role="gold", width=2)
    coil(f, 130, 226, y)
    res(f, 226, 340, y)
    res(f, 340, 470, y)
    f.line(470, y, 760, y, role="gold", width=2)
    f.line(60, g, 760, g, role="io", width=2)
    f.text(178, 40, "引线的电感", 12.5, "t-gold", weight=650)
    f.text(178, 94, "两边一共 2.65 nH", 11.5, "f-ink2")
    f.text(283, 40, "引线的电阻", 12.5, "t-gold", weight=650)
    f.text(283, 94, "0.29 Ω", 11.5, "f-ink2")
    f.text(405, 40, "供电网格", 12.5, "t-gold", weight=650)
    f.text(405, 94, "2.04 Ω", 11.5, "f-ink2")
    cap_v(f, 560, y, g, "mem", 20)
    f.text(590, (y + g) / 2, "片上的电容\n286 pF", 12.5, "t-mem", anchor="start", weight=650)
    f.raw(f'<circle cx="720" cy="{(y + g) / 2}" r="20" class="f-comb" stroke-width="1.8"/>')
    f.line(720, y, 720, (y + g) / 2 - 20, role="comb", width=2)
    f.line(720, (y + g) / 2 + 20, 720, g, role="comb", width=2)
    f.wire((720, (y + g) / 2 - 11), "v", (y + g) / 2 + 12, role="comb", width=2)
    f.text(750, (y + g) / 2, "所有单元\n取走的电流", 12.5, "t-comb", anchor="start", weight=650)
    f.dot(560, y, "gold", 4)
    f.dot(720, y, "gold", 4)
    f.brace(352, 850, 214, "裸片", up=False, role="io")
    f.brace(118, 340, 214, "封装", up=False, role="io")
    f.brace(20, 104, 214, "电路板", up=False, role="io")
    return f


# ───────────────────────── 5 一份、零份、两份、三份 ─────────────────────────
@fig("pdn_miller")
def miller():
    f = Fig(860, 268)
    cases = [("邻居不动", "1 份", "M0,0 H92", "差从 0 变到 1.8"), ("邻居同向", "0 份", "M0,0 H30 L46,-46 H92", "差一直是 0"), ("邻居反向", "2 份", "M0,-46 H30 L46,0 H92", "差从 −1.8 变到 1.8"), ("v 过了半才来反向", "约 3 份", "M0,-46 H62 L70,0 H92", "已经搬好的，又被打回去")]
    for k, (title, share, a, why) in enumerate(cases):
        x = 8 + k * 214
        hot = k > 1
        f.rect(x, 8, 202, 250, "f-hot" if k == 3 else "f-box", 10, 'opacity=".55"' if k == 3 else "")
        f.text(x + 101, 32, title, 13.5, weight=700)
        f.raw(f'<path transform="translate({x + 58},112)" d="{a}" class="b-none s-hot" stroke-width="2.4" stroke-linejoin="round"/>')
        f.text(x + 42, 90, "a", 13.5, "t-hot", weight=700, mono=True)
        d = "M0,0 H30 L46,-46 H92" if k < 3 else "M0,0 H22 L52,-34 L70,-34 L72,4 L92,-26"
        f.raw(f'<path transform="translate({x + 58},188)" d="{d}" class="b-none s-comb" stroke-width="2.4" stroke-linejoin="round"/>')
        f.text(x + 42, 168, "v", 13.5, "t-comb", weight=700, mono=True)
        f.text(x + 101, 212, why, 11.6, "f-ink2")
        f.text(x + 101, 238, share, 17, "t-hot" if hot else "f-ink", weight=700)
    return f


# ───────────────────────── 6 时间窗口 ─────────────────────────
@fig("pdn_window")
def window():
    f = Fig(860, 206)
    x0, x1 = 170, 830
    X = lambda ns: x0 + (x1 - x0) * ns / 12                                            # noqa: E731
    for ns in range(0, 13, 2):
        f.line(X(ns), 24, X(ns), 172, role="line", width=1)
        f.text(X(ns), 188, f"{ns}" + (" ns" if ns == 12 else ""), 11.5, "f-ink2")
    rows = [("v", 3.18, 9.13, "comb", "v 可能在这段时间里翻转"), ("邻居 1", 4.92, 11.9, "hot", "有重叠：最坏按反向算，乘 2"), ("邻居 2", 2.0, 2.75, "io", "")]
    for k, (name, a, b, role, t) in enumerate(rows):
        y = 34 + k * 46
        f.text(156, y + 15, name, 13.5, f"t-{role}", anchor="end", weight=700, mono=name == "v")
        f.rect(X(a), y, X(b) - X(a), 30, f"f-{role}", 5, 'stroke-width="1.5"')
        if t:
            f.text((X(4.92) + X(9.13)) / 2, y + 15, t, 12.3, "f-ink", weight=600)
    f.text(X(2.95), 141, "v 开始动之前它已经停了：碰不上，按不动算，乘 1", 12.3, "f-ink2", anchor="start")
    f.raw(f'<rect x="{X(4.92):g}" y="30" width="{X(9.13) - X(4.92):g}" height="84" rx="6" class="b-none s-hot" stroke-width="1.6" stroke-dasharray="6 4"/>')
    return f
