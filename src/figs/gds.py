"""“从网表到版图”的手绘图。版图本身的图是 tools/gds_pics.py 从真实结果画的，不在这里。"""
from figlib import Fig
from reg import fig


@fig("gds_flow")
def flow():
    f = Fig(860, 330)
    steps = [("floorplan", "划地、铺电源", "利用率", "io"), ("placement", "给每个单元找位置", "线长", "comb"), ("CTS", "让时钟同时到达", "skew、hold", "seq"),
             ("routing", "用五层金属连起来", "违例个数", "data"), ("提取", "算出每根线的 RC", "延迟、压降", "mem"), ("sign-off", "一样一样查", "全部是 0", "gold")]
    w, gap, y = 116, 24, 118
    x0 = 14
    for k, (name, what, num, role) in enumerate(steps):
        x = x0 + k * (w + gap)
        f.box(x, y, w, 96, "", role=role, rx=11)
        f.badge(x + 16, y + 17, str(k + 1), role=role)
        f.text(x + w / 2 + 10, y + 18, name, 14.5, "f-ink", weight=700)
        f.text(x + w / 2, y + 46, what, 11.5, "f-ink2")
        f.pill(x + w / 2, y + 74, num, role=role, size=11.5)
        if k < 5:
            f.wire((x + w + 2, y + 48), "h", x + w + gap - 2, width=2)
    for k, (t, sub) in enumerate((("网表 .v", "用了哪些单元，谁连谁"), ("约束 .sdc", "时钟多快"), ("工艺库 .lef .lib", "单元的外形和延迟"))):
        bx = x0 + k * 190
        f.box(bx, 14, 176, 46, t, sub, role="io", size=13)
        f.wire((bx + 88, 60), "v", 88, role=None, width=1.6, arrow=False)
    f.wire((x0 + w / 2, 88), "h", x0 + 380 + 88, width=1.6, arrow=False)
    f.wire((x0 + w / 2, 88), "v", 116, width=1.8)
    xe = x0 + 5 * (w + gap) + w / 2
    f.box(xe - 58, 14, 116, 46, "版图 .gds", "交给工厂的就是它", role="gold", size=13)
    f.wire((xe, 116), "v", 62, role="gold", width=2)
    f.wire((xe, 216), "v", 262, "h", x0 + w / 2, "v", 218, role="hot", dash=True, width=1.8)
    f.text(430, 282, "有一项不过，就回到前面某一步，改设置、改约束，或者改 RTL，再走一遍", 13, "t-hot", weight=600)
    f.text(430, 308, "每个方框里最下面的一行，是做完这一步先看的数", 12, "f-ink2")
    return f


@fig("gds_util")
def util():
    """单元面积、利用率、芯片大小的关系。"""
    f = Fig(820, 250)
    f.rect(20, 78, 118, 118, "f-comb", 3, 'stroke-width="1.5"')
    f.text(79, 132, "单元", 14, "f-ink", weight=700)
    f.text(79, 152, "面积 A", 12.5, "f-ink2")
    f.text(79, 40, "把所有单元紧挨着摆", 12.5, "f-ink2")
    f.text(176, 137, "÷ 利用率", 14, "t-hot", weight=700)
    f.wire((144, 158), "h", 208, role="hot", width=2)
    f.rect(222, 53, 168, 168, "f-io", 3, 'stroke-width="1.5"')
    for r in range(8):
        for c in range(9):
            if (r * 7 + c * 5 + r * c) % 9 < 5:
                f.raw(f'<rect x="{226 + c * 18:g}" y="{57 + r * 20.3:g}" width="16" height="17" class="f-comb" stroke-width="0.8"/>')
    f.text(306, 30, "摆单元的区域（core）", 13, "f-ink", weight=700)
    f.text(306, 236, "空出来的地方留给走线和修时序的缓冲器", 11.5, "f-ink2")
    f.text(432, 137, "＋ 四边", 14, "t-hot", weight=700)
    f.wire((400, 158), "h", 464, role="hot", width=2)
    f.rect(478, 39, 196, 196, "f-paper s-io", 3, 'stroke-width="1.5"')
    f.rect(492, 53, 168, 168, "f-io", 2, 'stroke-width="1.2"')
    for k in range(9):
        f.raw(f'<rect x="{496:g}" y="{57 + k * 18.2:g}" width="160" height="15" class="f-comb" stroke-width="0.6" opacity=".55"/>')
    for k in range(6):
        f.raw(f'<rect x="474" y="{62 + k * 28:g}" width="8" height="5" class="b-gold"/><rect x="670" y="{62 + k * 28:g}" width="8" height="5" class="b-gold"/>')
    f.text(576, 20, "整颗芯片（die）", 13, "f-ink", weight=700)
    f.text(694, 72, "四边：引脚", 12, "f-ink2", anchor="start")
    f.text(694, 137, "里面：一行一行", 12, "f-ink2", anchor="start")
    f.text(694, 155, "高度都一样的格子", 12, "f-ink2", anchor="start")
    return f


@fig("gds_hpwl")
def hpwl():
    f = Fig(820, 262)
    ox, oy, g = 40, 226, 20

    def P(x, y):
        return ox + x * g, oy - y * g
    for k in range(18):
        f.line(*P(k, 0), *P(k, 10), width=0.5, cls="s-dim")
    for k in range(11):
        f.line(*P(0, k), *P(17, k), width=0.5, cls="s-dim")
    pins = [(2, 2, "A"), (6, 8, "B"), (11, 4, "C"), (14, 9, "D")]
    x0, y0 = P(2, 9)
    x1, y1 = P(14, 2)
    f.raw(f'<rect x="{x0:g}" y="{y0:g}" width="{x1 - x0:g}" height="{y1 - y0:g}" class="b-none s-hot" stroke-width="2" stroke-dasharray="7 5"/>')
    f.wire(P(2, 2), "v", P(0, 6)[1], "h", P(14, 0)[0], "v", P(0, 9)[1], role="data", arrow=False, width=2.4, radius=0)
    f.wire(P(6, 6), "v", P(0, 8)[1], role="data", arrow=False, width=2.4, radius=0)
    f.wire(P(11, 6), "v", P(0, 4)[1], role="data", arrow=False, width=2.4, radius=0)
    for x, y, n in pins:
        px, py = P(x, y)
        f.badge(px, py, n, role="comb", r=10)
    f.text((x0 + x1) / 2, y0 - 12, "宽 12", 12.5, "t-hot", weight=700)
    f.text(x1 + 8, (y0 + y1) / 2, "高 7", 12.5, "t-hot", weight=700, anchor="start")
    tx = 446
    f.text(tx, 40, "一个网络，四个引脚", 15, "f-ink", anchor="start", weight=700)
    f.text(tx, 76, "包住它们的最小矩形：12 × 7", 13, "t-hot", anchor="start", weight=600)
    f.text(tx, 100, "半周长（HPWL）= 12 + 7 = 19", 13, "f-ink", anchor="start", weight=600)
    f.text(tx, 136, "真的连起来（粗线）：4 + 12 + 3 + 2 + 2 = 23", 13, "t-data", anchor="start", weight=600)
    f.text(tx, 172, "引脚不超过三个时，半周长就是最短的连法；", 12.5, "f-ink2", anchor="start")
    f.text(tx, 192, "再多就偏短。它好在算起来快：布局要试上百万次。", 12.5, "f-ink2", anchor="start")
    return f


@fig("gds_skew")
def skew():
    f = Fig(840, 312)
    a = f.reg(150, 40, 92, 58, "发送", "时钟 2.0 ns 到")
    b = f.reg(560, 40, 92, 58, "接收", "时钟 2.3 ns 到")
    m = f.box(322, 46, 160, 46, "组合逻辑", role="comb")
    f.wire((242, 69), "h", 320, role="data")
    f.wire((482, 69), "h", 558, role="data")
    f.wire((60, 140), "h", 196, "v", 100, role="seq")
    f.wire((60, 140), "h", 606, "v", 100, role="seq")
    f.text(56, 140, "时钟", 13, "t-seq", anchor="end", weight=700)
    # 时间轴
    x0, s, y = 110, 118.0, 214

    def X(t):
        return x0 + t * s
    f.line(X(0), y, X(5.9), y, width=1.4)
    for t, name, role in ((0.0, "发送沿到发送端", "seq"), (0.3, "", "seq"), (5.0, "", "seq"), (5.3, "", "seq")):
        f.line(X(t), y - 34, X(t), y + 8, role=role, width=2)
    f.text(X(0), y - 46, "发送端", 12, "t-seq", weight=700)
    f.text(X(0.3) + 4, y - 24, "接收端晚 0.3 ns", 12, "t-seq", anchor="start", weight=700)
    f.text(X(5.0), y - 46, "下一个周期", 12, "t-seq", weight=700, anchor="end")
    f.raw(f'<path d="M{X(0):g},{y + 26:g} H{X(5.3):g}" class="f-wire s-mem" marker-end="url(#ah-mem)" style="stroke-width:2.2"/>')
    f.text(X(2.6), y + 42, "setup：数据可以晚到 0.3 ns，松了一点", 13, "t-mem", weight=600)
    f.raw(f'<path d="M{X(0):g},{y + 66:g} H{X(0.3):g}" class="f-wire s-hot" marker-end="url(#ah-hot)" style="stroke-width:2.2"/>')
    f.text(X(0.3) + 12, y + 66, "hold：接收端这一次的沿也晚了 0.3 ns，新数据太快到就会冲掉旧数据，紧了一点", 13, "t-hot", anchor="start", weight=600)
    return f


@fig("gds_tracks")
def tracks():
    f = Fig(860, 300)
    f.text(190, 18, "从上往下看", 14, "f-ink", weight=700)
    x0, y0 = 30, 38
    for k in range(9):
        f.line(x0, y0 + 14 + k * 26, x0 + 320, y0 + 14 + k * 26, width=0.8, cls="s-dim", dash=True)
    for k in range(11):
        f.line(x0 + 20 + k * 28, y0, x0 + 20 + k * 28, y0 + 236, width=0.8, cls="s-dim", dash=True)

    def h1(r, a, b, cls="f-data"):
        f.raw(f'<rect x="{x0 + 20 + a * 28 - 6:g}" y="{y0 + 14 + r * 26 - 6:g}" width="{(b - a) * 28 + 12:g}" height="12" class="{cls}" stroke-width="1.3"/>')

    def v2(c, a, b):
        f.raw(f'<rect x="{x0 + 20 + c * 28 - 6:g}" y="{y0 + 14 + a * 26 - 6:g}" width="12" height="{(b - a) * 26 + 12:g}" class="f-ctl" stroke-width="1.3" opacity=".85"/>')

    def via(c, r):
        f.raw(f'<rect x="{x0 + 20 + c * 28 - 4:g}" y="{y0 + 14 + r * 26 - 4:g}" width="8" height="8" class="b-ink"/>')
    h1(7, 1, 3)
    v2(3, 2, 7)
    h1(2, 3, 9)
    via(3, 7)
    via(3, 2)
    h1(5, 5, 8)
    v2(8, 5, 8)
    via(8, 5)
    f.badge(x0 + 20 + 28, y0 + 14 + 7 * 26, "a", role="comb", r=9)
    f.badge(x0 + 20 + 9 * 28, y0 + 14 + 2 * 26, "b", role="comb", r=9)
    f.text(x0 + 366, y0 + 40, "第 1 层：横着走", 12.5, "t-data", anchor="start", weight=700)
    f.text(x0 + 366, y0 + 64, "第 2 层：竖着走", 12.5, "t-ctl", anchor="start", weight=700)
    f.text(x0 + 366, y0 + 88, "黑方块：通孔", 12.5, "f-ink", anchor="start", weight=700)
    f.text(x0 + 366, y0 + 116, "虚线：轨道", 12.5, "f-ink2", anchor="start")
    f.text(x0 + 366, y0 + 150, "a 到 b：横、竖、横，", 12, "f-ink2", anchor="start")
    f.text(x0 + 366, y0 + 168, "换层两次", 12, "f-ink2", anchor="start")
    # 剖面
    X, W = 560, 286
    f.text(X + W / 2, 18, "从侧面切开看", 14, "f-ink", weight=700)
    rows = [("第 3 层金属", 48, 18, "mem"), ("第 2 层金属", 96, 18, "ctl"), ("第 1 层金属", 144, 18, "data"), ("局部互连", 186, 12, "io")]
    f.raw(f'<rect x="{X:g}" y="38" width="{W:g}" height="236" rx="4" class="f-paper" stroke-width="1"/>')
    for name, yy, hh, role in rows:
        f.text(X + W - 8, yy + hh / 2, name, 11.5, f"t-{role}", anchor="end", weight=600)
    for xx, yy, ww, hh, role in ((X + 20, 144, 56, 18, "data"), (X + 60, 96, 16, 18, "ctl"), (X + 60, 48, 110, 18, "mem"), (X + 24, 186, 44, 12, "io"), (X + 124, 144, 60, 18, "data"), (X + 154, 96, 16, 18, "ctl"), (X + 128, 186, 44, 12, "io")):
        f.raw(f'<rect x="{xx:g}" y="{yy:g}" width="{ww:g}" height="{hh:g}" class="f-{role}" stroke-width="1.2"/>')
    for xx, yy, hh in ((X + 64, 114, 30), (X + 64, 66, 30), (X + 158, 114, 30), (X + 158, 66, 30), (X + 36, 162, 24), (X + 144, 162, 24), (X + 36, 198, 26), (X + 144, 198, 26)):
        f.raw(f'<rect x="{xx:g}" y="{yy:g}" width="8" height="{hh:g}" class="b-ink" opacity=".75"/>')
    f.raw(f'<rect x="{X:g}" y="224" width="{W:g}" height="50" rx="4" class="f-io" stroke-width="1"/>')
    for xx in (X + 22, X + 130):
        f.raw(f'<rect x="{xx:g}" y="224" width="64" height="13" class="f-mem" stroke-width="1"/><rect x="{xx + 28:g}" y="212" width="10" height="12" class="f-hot" stroke-width="1"/>')
    f.text(X + 12, 258, "硅片：两个晶体管，红的是栅极", 12, "f-ink2", anchor="start")
    return f


@fig("gds_split")
def split():
    """一个周期怎么分给三段：先写的约束和改过的约束。"""
    f = Fig(840, 226)
    x0, s = 150, 32.0
    for t in range(0, 21, 2):
        f.text(x0 + t * s, 20, str(t), 11, "f-dim", mono=True)
        f.line(x0 + t * s, 30, x0 + t * s, 196, width=0.6, cls="s-dim")
    f.text(x0 + 20 * s + 14, 20, "ns", 11, "f-dim", anchor="start")
    for y, name, parts, note in ((44, "先写的", ((0, 8, "地址出去 8", "ctl"), (8, 12, "存储器 4", "mem"), (12, 20, "数据回来 8", "data")), "最慢的 corner：前一段差 1.3，后一段富余 4.6"),
                                 (124, "改过的", ((0, 11, "地址出去 11", "ctl"), (11, 15, "存储器 4", "mem"), (15, 20, "数据回来 5", "data")), "挪 3 ns 给前一段：周期没有变，两头都够了")):
        f.text(x0 - 14, y + 17, name, 14, "f-ink", anchor="end", weight=700)
        for a, b, t, role in parts:
            f.box(x0 + a * s, y, (b - a) * s, 34, t, role=role, rx=4, size=12.5)
        f.text(x0 + 10 * s, y + 52, note, 12.5, "f-ink2")
    return f
