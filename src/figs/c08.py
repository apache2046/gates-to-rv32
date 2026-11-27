"""第 8 章的手绘图：验证的两个问题、记分板结构、有界检查与归纳。"""
from figlib import Fig
from reg import fig


@fig("c08_axes")
def axes():
    f = Fig(800, 340)
    ox, oy = 150, 280                      # 原点
    xs = [250, 450, 660]                   # 手写几条 / 随机生成 / 求解器穷尽
    ys = [240, 160, 80]                    # 手算期望值 / 参考模型 / 断言
    f.wire((ox, oy), "h", 770, role="ink", width=1.4)
    f.wire((ox, oy), "v", 34, role="ink", width=1.4)
    f.text(772, oy - 12, "激励从哪里来", 12.5, "f-ink", weight=700, anchor="end")
    f.text(ox - 8, 24, "对错由谁判", 12.5, "f-ink", weight=700, anchor="end")
    for x, (a, b) in zip(xs, (("手写几条", "想得到的才测得到"), ("随机生成", "想不到的也可能碰上"), ("求解器穷尽", "所有输入，一个不漏"))):
        f.line(x, oy - 4, x, oy + 4, role="ink", width=1.4)
        f.text(x, oy + 20, a, 12.5, "f-ink", weight=650)
        f.text(x, oy + 38, b, 11, "f-ink2")
    for y, (a, b) in zip(ys, (("手算期望值", "每一步都要自己算"), ("参考模型", "自动算出该是什么"), ("断言", "随时随地都在查"))):
        f.line(ox - 4, y, ox + 4, y, role="ink", width=1.4)
        f.text(ox - 12, y - 7, a, 12.5, "f-ink", weight=650, anchor="end")
        f.text(ox - 12, y + 10, b, 11, "f-ink2", anchor="end")
    for x in xs:
        f.line(x, 50, x, oy, role="line", width=1, dash=True)
    for y in ys:
        f.line(ox, y, 740, y, role="line", width=1, dash=True)
    # 这一章走过的路
    stops = [(xs[0], ys[0], "第 7 章的定向测试", "io", None), (xs[0], ys[1], "自检", "comb", "①"),
             (xs[1], ys[1], "随机", "ctl", "②"), (xs[1], ys[2], "断言", "seq", "③"), (xs[2], ys[2], "形式验证", "mem", "④")]
    for (x0, y0, *_), (x1, y1, *_) in zip(stops, stops[1:]):
        if x0 == x1:
            f.wire((x0, y0 - 17), "v", y1 + 19, role="hot", width=2.2)
        else:
            f.wire((x0 + 56, y0), "h", x1 - 58, role="hot", width=2.2)
    for x, y, name, role, no in stops:
        w = 132 if no is None else 104
        f.box(x - w / 2, y - 16, w, 32, name, role=role, size=13)
        if no:
            f.badge(x - w / 2, y - 16, no, role="hot", r=10)
    return f


@fig("c08_scoreboard")
def scoreboard():
    f = Fig(800, 250)
    gen = f.box(30, 92, 128, 66, "激励", "随机数 + 旋钮", role="ctl", size=14)
    dut = f.box(292, 36, 170, 66, "被测电路", "fifo.sv", role="comb", size=14)
    mod = f.box(292, 148, 170, 66, "参考模型", "一个队列 [$]", role="mem", size=14)
    sb = f.box(590, 92, 130, 66, "记分板", "逐个比对", role="seq", size=14)
    f.dot(214, 125, "ctl")
    f.wire(gen.r, "h", 214, "v", dut.cy, "h", dut.x, role="ctl")
    f.wire((214, 125), "v", mod.cy, "h", mod.x, role="ctl")
    f.wire(dut.r, "h", 526, "v", 112, "h", sb.x, role="data")
    f.wire(mod.r, "h", 526, "v", 138, "h", sb.x, role="mem")
    f.text(226, 52, "同一串输入", 11.5, "f-ink2", anchor="start")
    f.text(526, 52, "实际读出的", 11.5, "t-data", weight=650)
    f.text(526, 200, "应该读出的", 11.5, "t-mem", weight=650)
    f.wire(sb.r, "h", 770, role="seq")
    f.text(746, 110, "PASS", 11.5, "t-mem", weight=700, mono=True)
    f.text(746, 142, "FAIL", 11.5, "t-hot", weight=700, mono=True)
    f.text(377, 236, "模型不必是电路：怎么简单怎么写，只要它“显然是对的”", 12, "f-ink2")
    return f


def _blob(f, cx, cy, rx, ry, cls, extra=""):
    f.raw(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" class="{cls}" stroke-width="1.5" {extra}/>')


@fig("c08_space")
def space():
    f = Fig(800, 344)
    for col, title in enumerate(("有界检查：从复位出发，一步一步往外查", "归纳：从“断言成立”的任意状态出发，再走一步")):
        x = 20 + col * 400
        f.text(x + 180, 20, title, 13.5, "f-ink", weight=700)
        f.rect(x, 40, 360, 240, "f-plain", 14)
        f.text(x + 12, 58, "全部状态", 11, "f-dim", anchor="start")
        _blob(f, x + 190, 166, 152, 96, "f-mem", 'stroke-dasharray="6 4"')
        f.text(x + 190, 84, "断言成立的状态", 11.5, "t-mem", weight=650)
        _blob(f, x + 150, 176, 84, 62, "f-comb")
    halo = 'style="paint-order:stroke;stroke:var(--comb-bg);stroke-width:5px;stroke-linejoin:round"'
    # 左：一圈圈往外
    x = 20
    cx, cy = x + 150, 176
    for (rx, ry), lab in (((30, 22), "1 步"), ((54, 40), "2 步"), ((78, 57), "3 步")):
        f.raw(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" class="f-wire s-comb" stroke-dasharray="3 3" stroke-width="1.2"/>')
        f.text(cx, cy - ry, lab, 10.5, "t-comb", weight=650, extra=halo)
    f.dot(cx, cy - 3, "comb", r=4.5)
    f.text(cx, cy + 11, "复位", 11, "t-comb", weight=700)
    f.text(cx, cy + 80, "能到达的状态", 11.5, "t-comb", weight=650,
           extra='style="paint-order:stroke;stroke:var(--mem-bg);stroke-width:5px;stroke-linejoin:round"')
    f.raw(f'<path d="M{x + 316},{78} l14,14 m0,-14 l-14,14" class="f-wire s-hot" stroke-width="2.4"/>')
    f.text(x + 318, 62, "出错的状态", 11, "t-hot", weight=650)
    f.text(x + 180, 300, "查到第 k 步都没碰到出错的状态：k 步之内没有错", 12, "f-ink", weight=650)
    f.text(x + 180, 320, "更远的地方还没看", 12, "f-ink2")
    # 右：从一个到不了的状态走出去
    x = 420
    f.text(x + 150, 176, "能到达的状态", 11.5, "t-comb", weight=650)
    f.dot(x + 286, 150, "gold", r=5)
    f.text(x + 292, 170, "到不了", 11, "t-gold", weight=700)
    f.text(x + 292, 186, "但断言成立", 11, "t-gold", weight=700)
    f.raw(f'<path d="M{x + 318},{78} l14,14 m0,-14 l-14,14" class="f-wire s-hot" stroke-width="2.4"/>')
    f.wire((x + 289, 145), "to", x + 320, 98, role="hot", width=2)
    f.text(x + 300, 62, "走一步就出错", 11, "t-hot", weight=650)
    f.text(x + 180, 300, "求解器找到这样的反例，不代表电路有错", 12, "f-ink", weight=650)
    f.text(x + 180, 320, "对策：补上不变量，把绿色区域收紧到贴着蓝色区域", 12, "f-ink2")
    return f
