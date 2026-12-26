"""“晶圆厂”一章的手绘图。"""
import math

from figlib import Fig
from reg import fig


@fig("fab_sizes")
def sizes():
    """一把对数尺子：每大一格，长度大十倍。"""
    f = Fig(860, 236)
    x0, step, y = 46, 110, 122                                        # 0.1 nm 在 x0，每十倍 step 像素

    def at(nm):
        return x0 + (math.log10(nm) + 1) * step
    f.line(x0 - 10, y, x0 + 7 * step + 26, y, width=2)
    for k in range(8):
        x = x0 + k * step
        f.line(x, y - 6, x, y + 6, width=1.6)
        f.text(x + {3: -14, 7: 16}.get(k, 0), y + 20, ["0.1 nm", "1 nm", "10 nm", "100 nm", "1 µm", "10 µm", "100 µm", "1 mm"][k], 11.5, "f-ink2")
        if k < 7:
            for m in range(2, 10):
                f.line(x + math.log10(m) * step, y - 3, x + math.log10(m) * step, y + 3, width=1, cls="s-dim")
    up = [(0.235, 60, "两个硅原子的距离", "0.24 nm", "io", 0), (3.2, 34, "栅极下面的氧化层", "约 3.2 nm，十几层原子", "data", 0), (100, 74, "洁净室要数的灰尘", "0.1 µm 起", "hot", -30),
          (248, 30, "KrF 激光的波长", "248 nm", "ctl", 20), (70000, 60, "一根头发", "约 70 µm", "io", 0)]
    down = [(150, 176, "栅极的长度", "150 nm", "data", 6), (2500, 176, "PM2.5", "2.5 µm", "hot", 0), (775000, 176, "晶圆的厚度", "775 µm", "io", -14)]
    for nm, ty, name, val, role, dx in up:
        f.line(at(nm) + dx * 0, y - 5, at(nm), ty + 18, role=role, width=1.4)
        f.dot(at(nm), y, role=role, r=4.5)
        f.text(at(nm) + dx, ty - 9, name, 12.5, weight=650)
        f.text(at(nm) + dx, ty + 8, val, 12, "f-ink2")
    for nm, ty, name, val, role, dx in down:
        f.line(at(nm), y + 5, at(nm), ty - 16, role=role, width=1.4)
        f.dot(at(nm), y, role=role, r=4.5)
        f.text(at(nm) + dx, ty - 4, name, 12.5, weight=650)
        f.text(at(nm) + dx, ty + 13, val, 12, "f-ink2")
    f.text(430, 224, "尺子上每走一格，长度大十倍", 12, "f-ink2")
    return f


@fig("fab_ingot")
def ingot():
    """石英砂到晶圆：上面一行是纯度，下面是拉晶、切片。"""
    f = Fig(860, 330)
    steps = [("石英砂", "二氧化硅", "io"), ("冶金硅", "98%", "hot"), ("三氯氢硅", "变成液体，反复蒸馏", "seq"), ("多晶硅", "11 个 9", "data")]
    for k, (name, sub, role) in enumerate(steps):
        x = 14 + k * 214
        f.box(x, 14, 176, 58, name, sub, role=role)
        if k < 3:
            f.wire((x + 178, 43), "h", x + 212, width=2)
    f.wire((744, 74), "v", 96, "h", 150, "v", 118, role="data", width=2)
    # 拉晶
    f.raw('<path d="M62,196 V282 Q62,300 80,300 H220 Q238,300 238,282 V196" class="f-io" stroke-width="2"/>')
    f.raw('<path d="M70,226 V280 Q70,292 82,292 H218 Q230,292 230,280 V226 Q150,214 70,226 Z" class="f-seq" stroke-width="1.2"/>')
    f.raw('<path d="M147,122 V148 L112,176 V220 Q150,212 188,220 V176 L153,148 V122 Z" class="f-data" stroke-width="1.5" stroke-linejoin="round"/>')
    f.raw('<path d="M118,132 q32,14 64,0" class="b-none s-ink" stroke-width="1.6" marker-end="url(#ah-ink)"/><path d="M196,312 q-46,14 -92,0" class="b-none s-ink" stroke-width="1.6" marker-end="url(#ah-ink)"/>')
    f.text(150, 262, "熔化的硅", 12.5)
    f.text(150, 194, "单晶", 12.5, weight=650)
    f.text(204, 146, "籽晶，边转边往上拉", 12, "f-ink2", anchor="start")
    f.text(252, 262, "坩埚，反着转", 12, "f-ink2", anchor="start")
    # 切片
    f.wire((334, 214), "h", 366, width=2)
    f.raw('<path d="M392,186 H548 M392,242 H548" class="b-none s-data" stroke-width="1.5"/>')
    for k in range(9):
        x = 392 + k * 19.5
        f.raw(f'<ellipse cx="{x}" cy="214" rx="8" ry="28" class="f-data" stroke-width="1.3"/>')
    f.text(470, 262, "磨圆，用钢丝切成片", 12.5)
    f.text(470, 281, "再磨平、抛光", 12.5)
    f.wire((566, 214), "h", 598, width=2)
    # 晶圆
    f.raw('<path d="M717.5,287.6 A74,74 0 1 1 722.5,287.6 L720,281 Z" class="f-data" stroke-width="1.8" stroke-linejoin="round"/>')
    f.text(720, 196, "直径 300 mm", 12.5, weight=650)
    f.text(720, 216, "厚 775 µm", 12.5, weight=650)
    f.text(720, 240, "重约 128 g", 12.5, "f-ink2")
    f.wire((776, 306), "h", 736, "to", 723, 292, width=1.3, radius=0)
    f.text(782, 306, "缺口：标方向", 12, "f-ink2", anchor="start")
    return f


@fig("fab_orders")
def orders():
    """三种情形：线粗，收得到 -1、0、+1 级；线细，两边都跑掉；光斜着来，0 级和一个 1 级都收得到。"""
    f = Fig(860, 326)
    cases = [("线条粗", 0.0, 26, "两束以上叠在一起：有明暗", True), ("线条细", 0.0, 52, "只剩一束：一片均匀的灰", False), ("线条细，光斜着来", -26, 52, "又有了两束：又有了明暗", True)]
    for k, (title, tilt, spread, says, good) in enumerate(cases):
        cx, top, lens = 146 + k * 286, 92, 196
        f.text(cx, 14, title, 14, weight=700)
        for dx in (-26, 0, 26):                                       # 入射的光
            a = math.radians(tilt)
            f.line(cx + dx - math.tan(a) * 44, top - 50, cx + dx - math.tan(a) * 6, top - 8, role="seq", width=1.8, arrow=True)
        n, w = (6, 13) if spread < 40 else (12, 6.5)
        for i in range(n):                                            # 掩膜：不透光的线
            f.rect(cx - 78 + i * 156 / n + (156 / n - w) / 2, top, w, 8, "b-ink", 1)
        if k == 0:
            f.text(cx - 112, top + 4, "掩膜", 12, "f-ink2")
            f.text(cx - 96, 277, "晶圆", 12, "f-ink2")
        half = 72
        for m in (-1, 0, 1):
            ang = math.radians(tilt + m * spread)
            x = cx + math.tan(ang) * (lens - top - 10)
            inside = abs(x - cx) < half
            x = max(min(x, cx + 136), cx - 136)
            y = top + 10 + (x - cx) / math.tan(ang) if abs(ang) > 0.02 and not inside else lens - 7
            f.line(cx, top + 10, x, y, role="data" if inside else "io", width=2.2 if inside else 1.5, dash=not inside, arrow=not inside)
            if inside:
                f.line(x, lens + 7, cx, 268, role="data", width=2.2)
            far = math.hypot(x - cx, y - top - 10)                       # 字放在线的外侧，离线 13
            out = -1 if x < cx - 1 else 1
            f.text(cx + (x - cx) * 0.6 + out * 13 * (y - top - 10) / far, top + 10 + (y - top - 10) * 0.6 - 13 * abs(x - cx) / far, {-1: "−1", 0: "0", 1: "+1"}[m], 11.5, "t-data" if inside else "f-dim", weight=700)
        f.raw(f'<ellipse cx="{cx}" cy="{lens}" rx="{half}" ry="10" class="f-comb" stroke-width="1.6"/>')
        if k == 0:
            f.text(cx + 92, lens, "镜头", 12, "f-ink2", anchor="start")
        f.rect(cx - 62, 270, 124, 14, "f-io", 2, 'stroke-width="1.4"')
        if good:
            for i in range(6 if k == 0 else 12):
                p = 124 / (6 if k == 0 else 12)
                f.rect(cx - 62 + i * p + p * 0.25, 270, p * 0.5, 14, "b-gold", 1)
        f.text(cx, 306, says, 12.5, "f-ink" if good else "t-hot", weight=600)
    return f
