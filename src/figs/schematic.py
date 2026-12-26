"""原理图一章的手绘图。颜色：电源 hot，时钟和复位 seq，存储 mem，外面的世界 io，芯片 comb。"""
from figlib import Fig
from reg import fig


# ───────────────────────── 1 一颗芯片周围要有什么 ─────────────────────────
@fig("schematic_around")
def around():
    f = Fig(860, 390)
    chip = f.box(352, 135, 156, 120, "U1", "7 × 7 mm，48 只脚", role="comb", size=20)
    # 外侧的两根在靠近芯片的地方拐弯，里侧的两根早一点拐：四根线谁也不碰谁
    # 每格几只脚，是照 g1 的网表数的，加起来正好 48：7 + 2 + 1，6 + 1 + 4 + 2，8 + 2 + 1，5 + 3 + 6
    left = [("电源", "1.2 V 在先，3.3 V 在后", "hot", "7 只脚"), ("去耦电容", "每只电源脚一只", "hot", ""), ("复位、DONE", "电稳了再放手，装好了亮灯", "seq", "2 只"), ("时钟", "25 MHz", "seq", "1 只")]
    right = [("flash", "断电也记得住", "mem", "6 只，合用"), ("PSRAM", "8 MB 的内存", "mem", "再加 1 只"), ("存储卡", "", "mem", "4 只"), ("USB 桥", "串口、烧写", "io", "2 只")]
    for k, (name, sub, role, pins) in enumerate(left):
        b = f.box(8, 8 + 100 * k, 176, 74, name, sub, role=role, size=15)
        y = 162 + 22 * k
        f.wire(b.r, "h", 272 - (k in (1, 2)) * 22, "v", y, "h", chip.x - 1, role=role)
        if pins:
            f.text(190, b.cy - 9, pins, 11.5, "f-ink2", anchor="start")
    for k, (name, sub, role, pins) in enumerate(right):
        b = f.box(676, 8 + 100 * k, 176, 74, name, sub or None, role=role, size=15)
        y = 162 + 22 * k
        f.wire((chip.x2 + 1, y), "h", 588 + (k in (1, 2)) * 22, "v", b.cy, "h", b.x - 1, role=role, both=True)
        f.text(670, b.cy - 9, pins, 11.5, "f-ink2", anchor="end")
    for k, (name, pins) in enumerate((("屏幕", "8 只"), ("键盘", "2 只"), ("声音", "1 只"))):
        b = f.box(286 + 100 * k, 8, 88, 58, name, pins, role="io", size=14)
        f.wire((b.cx, chip.y - 1), "v", b.y2 + 1, role="io") if chip.x < b.cx < chip.x2 else f.wire((min(max(b.cx, chip.x + 20), chip.x2 - 20), chip.y - 1), "v", 100, "h", b.cx, "v", b.y2 + 1, role="io")
    for k, (name, pins) in enumerate((("按键", "5 只"), ("三色灯", "3 只"), ("扩展口", "6 只"))):
        b = f.box(286 + 100 * k, 324, 88, 58, name, pins, role="io", size=14)
        f.wire((b.cx, chip.y2 + 1), "v", b.y - 1, role="io") if chip.x < b.cx < chip.x2 else f.wire((min(max(b.cx, chip.x + 20), chip.x2 - 20), chip.y2 + 1), "v", 290, "h", b.cx, "v", b.y - 1, role="io")
    return f


# ───────────────────────── 2 一只晶体管，两个方向 ─────────────────────────
@fig("schematic_shift")
def shift():
    f = Fig(860, 318)
    cases = [("谁都不拉", "两边各被自己的电阻拉高。门极和源极一样高，管子关着", "3.3 V", "5 V", None),
             ("芯片拉低", "源极到了 0，门极比它高 3.3 V：管子打开，把右边也带下去", "0 V", "0 V", "chip"),
             ("键盘拉低", "源极先被体二极管带到约 0.6 V，门极就比它高 2.7 V：管子接着打开", "0 V", "0 V", "key")]
    for k, (name, why, low, high, who) in enumerate(cases):
        x = 4 + 288 * k
        f.rect(x, 4, 276, 310, "f-paper", 10)
        f.text(x + 138, 26, name, 15, weight=700)
        y = 168                                                                    # 信号线的高度
        lx, rx, cx = x + 52, x + 224, x + 138
        on = who is not None
        role_l, role_r = ("comb" if low == "0 V" else "hot"), ("comb" if high == "0 V" else "hot")
        for px, rail, ohm, role in ((lx, "3.3 V", "10 kΩ", role_l), (rx, "5 V", "4.7 kΩ", role_r)):      # 两边的上拉电阻
            f.text(px, 60, rail, 12.5, "t-hot", weight=650)
            f.line(px, 68, px, 86, role="hot")
            f.rect(px - 7, 86, 14, 40, "f-box", 2, 'stroke-width="1.4"')
            f.line(px, 126, px, y, role=role)
            f.text(px + 13, 110, ohm, 11.5, "f-ink2", anchor="start") if px == lx else f.text(px - 13, 110, ohm, 11.5, "f-ink2", anchor="end")
        f.line(x + 14, y, cx - 30, y, role=role_l, width=2.4)                       # 芯片一侧、键盘一侧的线
        f.line(cx + 30, y, x + 262, y, role=role_r, width=2.4)
        f.box(cx - 30, y - 20, 60, 40, "通" if on else "断", None, role="mem" if on else "io", size=15, rx=6)
        f.line(cx, y - 20, cx, 100, role="hot")
        f.text(cx, 92, "门极 3.3 V", 11.5, "t-hot")
        f.text(cx - 36, y + 34, "源极", 11.5, "f-ink2", anchor="end")
        f.text(cx + 36, y + 34, "漏极", 11.5, "f-ink2", anchor="start")
        f.text(x + 14, y - 10, low, 13, "t-comb" if low == "0 V" else "t-hot", anchor="start", weight=650)
        f.text(x + 262, y - 10, high, 13, "t-comb" if high == "0 V" else "t-hot", anchor="end", weight=650)
        f.text(x + 14, y + 17, "芯片", 12, "f-ink2", anchor="start")
        f.text(x + 262, y + 17, "键盘", 12, "f-ink2", anchor="end")
        if who:
            f.pill(x + 34 if who == "chip" else x + 242, y + 58, "拉到地", role="comb", size=11.5)
            f.wire((x + 34 if who == "chip" else x + 242, y + 24), "v", y + 47, role="comb")
        line = 0
        text = why
        while text:                                                                # 一行 21 个字，自己折行
            cut = min(21, len(text))
            f.text(x + 14, y + 92 + 18 * line, text[:cut], 12, "f-ink", anchor="start")
            text, line = text[cut:], line + 1
    return f
