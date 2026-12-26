"""si 一章的手绘图。"""
from figlib import Fig
from reg import fig


def copper(f, x, y, w, h):
    f.rect(x, y, w, h, "b-gold", 1.5)


@fig("si_lengths")
def lengths():
    f, mm, x0 = Fig(860, 300), 2.3, 118                # 1 mm 画成 2.3
    f.text(x0 - 14, 40, "走线", 13, "f-ink", anchor="end", weight=650)
    copper(f, x0, 36, 50 * mm, 8)
    f.brace(x0, x0 + 50 * mm, 32, "50 mm", role="gold")
    for x in (x0, x0 + 50 * mm):
        f.line(x, 48, x, 266, role="gold", width=1.2, dash=True)
    for y, name, long, role, what in ((140, "0.32 ns", 56, "hot", "两头差了将近一整个摆幅"),
                                      (246, "1.75 ns", 307, "data", "两头只差六分之一")):
        f.text(x0 - 14, y - 26, name, 13, f"t-{role}", anchor="end", weight=700)
        f.text(x0 - 14, y - 8, "的边沿", 11.5, "f-ink2", anchor="end")
        f.line(x0, y, 842, y, role="io", width=1)
        f.wire((x0, y - 52), "to", x0 + long * mm, y, *([] if long > 300 else ["h", 842]), role=role, arrow=False, width=2.6, radius=0)
        f.brace(x0, x0 + long * mm, y + 5, f"长 {long} mm", up=False, role=role)
        f.text(x0 + (50 if long > 300 else 66) * mm + 20, y - 34 if long < 300 else y - 62, what, 12, "f-ink", anchor="start")
    f.text(842, 20, "同一个时刻，电压沿着线怎样分布", 12, "f-ink2", anchor="end")
    return f


@fig("si_front")
def front():
    f = Fig(860, 268)
    x0, x1, mid = 150, 790, 470
    f.box(16, 126, 92, 62, "驱动器", "一只 r", role="comb")
    copper(f, x0, 136, x1 - x0, 9)
    copper(f, x0, 184, x1 - x0, 9)
    f.rect(x0, 145, x1 - x0, 39, "f-io", 0)
    f.line(108, 140, x0, 140, role="gold", width=2.4)
    f.line(108, 188, x0, 188, role="gold", width=2.4)
    f.text(x1 + 8, 140, "走线", 12, "f-ink", anchor="start")
    f.text(x1 + 8, 188, "平面", 12, "f-ink", anchor="start")
    for x in range(x0 + 24, mid, 44):
        f.text(x, 153, "+", 14, "t-hot", weight=700)
        f.text(x, 176, "−", 14, "t-data", weight=700)
    # 电压
    f.wire((x0, 48), "h", mid - 14, "to", mid + 14, 100, "h", x1, role="hot", arrow=False, width=2.6, radius=0)
    f.text(x0 + 60, 32, "这里已经是 V", 12.5, "t-hot", weight=650)
    f.text(mid + 170, 84, "这里还不知道驱动器动过", 12.5, "f-ink2")
    f.wire((mid + 22, 62), "dh", 70, role="hot", width=2)
    f.text(mid + 100, 62, "每毫米 5.7 ps", 12, "t-hot", anchor="start", weight=650)
    # 电流
    f.wire((x0 + 40, 122), "h", mid - 60, role="ctl", width=2.2)
    f.wire((mid, 148), "v", 181, role="ctl", width=2.6)
    f.wire((mid - 60, 210), "h", x0 + 40, role="ctl", width=2.2)
    f.text(mid + 14, 165, "电流在波前这里给新的一段充电，再从平面回去", 12, "f-ink", anchor="start")
    f.text(x0 + 150, 228, "回流", 12, "t-ctl", weight=650)
    f.text(430, 254, "往前走 1 mm 要充 1 mm 的电容。电压越高、走得越快，电流越大；电压和电流的比是一个定数", 12.5, "f-ink")
    return f


@fig("si_stack")
def stack():
    f = Fig(860, 316)
    x0, w, s = 40, 470, 340                              # 1 mm 画成 340
    cx, top = x0 + w / 2, 96
    h, t, tw_ = 0.21 * s, 0.035 * s, 0.35 * s
    f.rect(x0, top, w, h, "f-io", 0)
    copper(f, cx - tw_ / 2, top - t, tw_, t)
    copper(f, x0, top + h, w, 0.0152 * s + 1)
    f.rect(x0, top + h + 7, w, 44, "f-mem", 0)
    f.text(x0 + 12, top + h / 2, "半固化片，εr 4.4", 12, "f-ink", anchor="start")
    f.text(x0 + 12, top + h + 29, "芯板，1.065 mm，下面还有电源平面和背面的走线", 12, "f-ink", anchor="start")
    f.brace(cx - tw_ / 2, cx + tw_ / 2, top - t - 6, "线宽 w = 0.35 mm", role="gold")
    f.wire((cx + tw_ / 2 + 34, top), "v", top + h, role="data", both=True, width=1.6)
    f.text(cx + tw_ / 2 + 44, top + h / 2, "h = 0.21 mm", 12.5, "t-data", anchor="start", weight=650)
    # 回流的分布：公式 1 / (1 + (D / h)²)
    base = 292
    f.line(x0, base, x0 + w, base, role="io", width=1)
    pts = []
    for k in range(0, 121):
        d = (k - 60) / 60 * (w / 2) / s
        pts.append(f"{cx + d * s:.1f},{base - 62 / (1 + (d / 0.21) ** 2):.1f}")
    f.raw(f'<path d="M{x0},{base} L' + " L".join(pts) + f' L{x0 + w},{base} Z" class="f-ctl" stroke-width="1.6"/>')
    f.text(x0 + 6, 250, "平面里的回流", 12.5, "t-ctl", anchor="start", weight=650)
    f.note(cx, base - 16, "± h 里占一半", role="ctl", size=11.5)
    # 右边的说明
    f.text(560, 50, "四个尺寸决定阻抗", 13.5, "f-ink", anchor="start", weight=700)
    for k, (a, b) in enumerate((("线越宽", "电容大，电感小，阻抗低"), ("平面越远", "电容小，电感大，阻抗高"),
                                ("铜越厚", "差一点点，和线变宽一样"), ("εr 越大", "只有电容变大，阻抗低，走得慢"))):
        f.text(560, 82 + 30 * k, a, 12.5, "t-comb", anchor="start", weight=650)
        f.text(636, 82 + 30 * k, b, 12, "f-ink", anchor="start")
    f.text(560, 222, "一部分场在空气里，一部分在板材里，", 12, "f-ink2", anchor="start")
    f.text(560, 242, "所以走得比埋在里层的线快：", 12, "f-ink2", anchor="start")
    f.text(560, 262, "外层 5.94 ps/mm，里层 7.00 ps/mm", 12, "f-ink2", anchor="start")
    return f


@fig("si_mount")
def mount():
    f = Fig(860, 282)
    for x, title, gap, y3, nh, role in ((24, "过孔紧挨着焊盘，平面很浅", 0, 128, "1.1 nH", "mem"),
                                        (452, "中间拉一段走线，平面很深", 62, 176, "3.2 nH", "hot")):
        w, top = 384, 84
        f.text(x + w / 2, 18, title, 13.5, f"t-{role}", weight=700)
        f.rect(x, top, w, 128, "f-io", 0)
        a, b = x + 124 - gap, x + 260 + gap                      # 两个过孔
        # 电流绕的那一圈
        f.raw(f'<rect x="{a}" y="{top - 14}" width="{b - a}" height="{y3 + 8 - top + 14}" class="f-{role}" stroke-width="0" opacity=".9"/>')
        copper(f, x, y3 - 22, w, 6)
        f.raw(f'<rect x="{b - 11}" y="{y3 - 23}" width="22" height="8" class="b-paper"/>')     # 过孔穿过地平面，周围让开
        copper(f, x, y3 + 8, w, 6)
        for v, y in ((a, y3 - 22), (b, y3 + 8)):
            copper(f, v - 5, top - 2, 10, y - top + 4)
        copper(f, a - 6, top - 6, x + 156 - a + 6, 6)
        copper(f, x + 228, top - 6, b + 6 - x - 228, 6)
        f.box(x + 142, top - 42, 100, 34, "电容 0603", role="data", size=12.5, rx=4)
        f.wire((b - 14, y3 + 4), "v", top + 9, "h", a + 14, "v", y3 - 26, role=role, width=2.4)
        f.text(x + 192, 230, nh, 16, f"t-{role}", weight=700)
        f.text(x + w - 8, y3 - 34, "地", 11.5, "f-ink", anchor="end")
        f.text(x + w - 8, y3 + 24, "3.3 V", 11.5, "f-ink", anchor="end")
    f.text(430, 264, "圈越大，电感越大。电容自己只有 0.3 – 0.5 nH，比接线的这一圈小得多", 12.5, "f-ink")
    return f
