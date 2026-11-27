"""第 2 章的手绘图：四态、向量、数的两种读法、扩展、位宽、三类运算符。"""
import math

from figlib import Fig
from reg import fig


@fig("c02_fourvals")
def fourvals():
    f = Fig(800, 236)
    cards = [
        ("0", "io", "低电平", "逻辑 0", ["电压接近地"], "real"),
        ("1", "data", "高电平", "逻辑 1", ["电压接近电源"], "real"),
        ("x", "hot", "未知", "仿真器不知道", ["没赋初值，或者两个", "驱动源在打架"], "sim"),
        ("z", "gold", "高阻", "没有人驱动", ["驱动源“松手”了，", "线是悬空的"], "real"),
    ]
    for i, (sym, role, title, sub, cap, kind) in enumerate(cards):
        x = 14 + i * 196
        f.rect(x, 14, 184, 208, "f-paper", 12)
        f.rect(x + 14, 26, 44, 44, f"f-{role}", 10, 'stroke-width="1.5"')
        f.text(x + 36, 48, sym, 26, f"t-{role}", weight=700, mono=True)
        f.text(x + 70, 38, title, 15, "f-ink", anchor="start", weight=700)
        f.text(x + 70, 58, sub, 11.5, "f-ink2", anchor="start")
        gy = 118
        if sym == "0":
            f.wire((x + 40, gy), "h", x + 118, "v", gy + 16, role=role, arrow=False, width=2, radius=0)
            for k, w in enumerate((26, 16, 6)):
                f.line(x + 118 - w / 2, gy + 16 + k * 5, x + 118 + w / 2, gy + 16 + k * 5, role=role, width=2)
        elif sym == "1":
            f.wire((x + 40, gy + 8), "h", x + 118, "v", gy - 14, role=role, arrow=False, width=2, radius=0)
            f.line(x + 104, gy - 14, x + 132, gy - 14, role=role, width=2.4)
            f.text(x + 150, gy - 14, "VDD", 10.5, f"t-{role}", mono=True, weight=600)
        elif sym == "x":
            f.raw(f'<path d="M{x + 28},{gy - 13} L{x + 54},{gy} L{x + 28},{gy + 13} Z" class="f-{role}" stroke-width="1.6"/>')
            f.raw(f'<path d="M{x + 156},{gy - 13} L{x + 130},{gy} L{x + 156},{gy + 13} Z" class="f-{role}" stroke-width="1.6"/>')
            f.line(x + 54, gy, x + 130, gy, role=role, width=2)
            f.text(x + 36, gy - 26, "1", 13, "f-ink", mono=True, weight=700)
            f.text(x + 148, gy - 26, "0", 13, "f-ink", mono=True, weight=700)
            f.text(x + 92, gy - 16, "?", 20, f"t-{role}", weight=700)
        else:
            f.raw(f'<path d="M{x + 28},{gy - 13} L{x + 54},{gy} L{x + 28},{gy + 13} Z" class="f-{role}" stroke-width="1.6"/>')
            f.line(x + 54, gy, x + 86, gy, role=role, width=2)
            f.line(x + 86, gy, x + 108, gy - 16, role=role, width=2)
            f.dot(x + 86, gy, role, 3)
            f.dot(x + 112, gy, role, 3)
            f.line(x + 112, gy, x + 160, gy, role=role, width=2, dash=True)
        for k, line in enumerate(cap):
            f.text(x + 92, 162 + k * 18, line, 12, "f-ink2")
        f.pill(x + 92, 206, "真实电路里存在" if kind == "real" else "只存在于仿真器里", role=role, size=11)
    return f


def _bitrow(f, x, y, bits, roles, cw=46, h=40, size=16):
    return f.cells(x, y, [(b, r) for b, r in zip(bits, roles)], cw=cw, h=h, size=size)


@fig("c02_vector")
def vector():
    f = Fig(800, 318)
    x0, cw = 196, 50
    top = _bitrow(f, x0, 52, "10100101", ["seq"] * 4 + ["data"] * 4, cw=cw)
    for k, c in enumerate(top):
        f.text(c.cx, 38, f"d[{7 - k}]", 11, "f-dim", mono=True)
    f.text(x0 - 16, 72, "d", 17, "f-ink", anchor="end", weight=700, mono=True)
    f.text(x0 - 16, 28, "最高位 MSB", 11, "f-ink2", anchor="end")
    f.text(x0 + 8 * cw + 16, 28, "最低位 LSB", 11, "f-ink2", anchor="start")
    f.text(14, 72, "logic [7:0] d;", 13, "f-ink", anchor="start", mono=True, weight=600)
    f.brace(x0 + 3, x0 + 4 * cw - 3, 100, "", up=False, role="seq")
    f.brace(x0 + 4 * cw + 3, x0 + 8 * cw - 3, 100, "", up=False, role="data")
    f.text(x0 + 2 * cw, 124, "d[7:4] = 4'hA", 12.5, "t-seq", mono=True, weight=700)
    f.text(x0 + 6 * cw, 124, "d[3:0] = 4'h5", 12.5, "t-data", mono=True, weight=700)
    bot = _bitrow(f, x0, 232, "01011010", ["data"] * 4 + ["seq"] * 4, cw=cw)
    for k in range(8):
        dst = k + 4 if k < 4 else k - 4
        role = "seq" if k < 4 else "data"
        f.line(top[k].cx, 140, bot[dst].cx, 228, role=role, width=1.5, arrow=True)
    f.text(x0 - 16, 252, "swapped", 15, "f-ink", anchor="end", weight=700, mono=True)
    f.text(x0 + 4 * cw, 294, "assign swapped = {d[3:0], d[7:4]};", 13, "f-ink", mono=True, weight=600)
    f.note(702, 180, "8 根线换了位置\n没有用到任何逻辑门", role="gold", size=12)
    return f


@fig("c02_wheel")
def wheel():
    f = Fig(800, 404)
    cx, cy = 222, 204
    f.raw(f'<circle cx="{cx}" cy="{cy}" r="142" class="b-none s-line" stroke-width="1.2"/>')
    f.raw(f'<circle cx="{cx}" cy="{cy}" r="68" class="b-none s-line" stroke-width="1.2"/>')

    def pt(r, i):
        a = math.radians(-90 + i * 22.5)
        return cx + r * math.cos(a), cy + r * math.sin(a)

    # 负数半圈（有符号读法）的底色：i = 8..15
    a0, a1 = pt(104, 7.5), pt(104, 15.5)
    b0, b1 = pt(72, 15.5), pt(72, 7.5)
    f.raw(f'<path d="M{a0[0]:.1f},{a0[1]:.1f} A104,104 0 0 1 {a1[0]:.1f},{a1[1]:.1f} L{b0[0]:.1f},{b0[1]:.1f} A72,72 0 0 0 {b1[0]:.1f},{b1[1]:.1f} Z" '
          'class="f-seq" stroke="none" opacity=".55"/>')
    for i in range(16):
        bx, by = pt(166, i)
        ux, uy = pt(123, i)
        sx, sy = pt(88, i)
        f.text(bx, by, f"{i:04b}", 12.5, "f-ink", mono=True, weight=600)
        f.text(ux, uy, str(i), 14.5, "t-comb", mono=True, weight=700)
        f.text(sx, sy, str(i - 16 if i >= 8 else i).replace("-", "−"), 14.5, "t-seq", mono=True, weight=700)
        t0, t1 = pt(138, i), pt(146, i)
        f.line(t0[0], t0[1], t1[0], t1[1], width=1.2)
    for seam, label, role, dy in ((15.5, "无符号在这里溢出", "comb", -1), (7.5, "有符号在这里溢出", "seq", 1)):
        s0, s1 = pt(74, seam), pt(150, seam)
        f.line(s0[0], s0[1], s1[0], s1[1], role="hot", width=2, dash=True)
    f.text(cx - 14, 8, "15 → 0：无符号溢出", 11.5, "t-hot", weight=650)
    f.text(cx + 30, 398, "7 → −8：有符号溢出", 11.5, "t-hot", weight=650)
    f.text(cx, cy - 8, "同一圈", 13, "f-ink2")
    f.text(cx, cy + 12, "4 位位串", 13, "f-ink2")
    # +1 的方向
    p0, p1 = pt(190, 1.2), pt(190, 2.8)
    f.raw(f'<path d="M{p0[0]:.1f},{p0[1]:.1f} A190,190 0 0 1 {p1[0]:.1f},{p1[1]:.1f}" class="f-wire s-data" marker-end="url(#ah-data)" style="stroke-width:2"/>')
    f.text(pt(190, 2)[0] + 34, pt(190, 2)[1] - 14, "+1", 15, "t-data", weight=700, mono=True)
    # 右侧说明
    x = 452
    f.text(x, 40, "同一圈位串，两种读法", 16, "f-ink", anchor="start", weight=700)
    f.pill(x, 78, "外圈 0 … 15", role="comb", anchor="start", size=12, mono=True)
    f.text(x + 106, 78, "无符号：直接当二进制数", 13, "f-ink", anchor="start")
    f.pill(x, 108, "内圈 −8 … 7", role="seq", anchor="start", size=12, mono=True)
    f.text(x + 106, 108, "有符号：最高位的权是 −8", 13, "f-ink", anchor="start")
    body = ["加 1 就是顺时针走一格，减 1 是逆时针。",
            "加法器只管让指针转，不知道你用哪种读法，",
            "所以同一个加法器，两种数都能加。",
            "",
            "溢出 = 越过那种读法的接缝：",
            "无符号的接缝在 15 和 0 之间（顶部），",
            "有符号的接缝在 7 和 −8 之间（底部）。",
            "",
            "这种“负数 = 逆时针走”的编码叫二补码。"]
    for k, line in enumerate(body):
        f.text(x, 150 + k * 23, line, 13, "f-ink2" if k != 8 else "f-ink", anchor="start", weight=600 if k == 8 else None)
    return f


@fig("c02_extend")
def extend():
    f = Fig(800, 232)
    cw = 36
    for col, (title, new, role, expr, value) in enumerate([
            ("零扩展：高位补 0", "0000", "io", "{4'b0000, a}", "无符号读法：12 → 12"),
            ("符号扩展：高位抄符号位", "1111", "seq", "{{4{a[3]}}, a}", "有符号读法：−4 → −4")]):
        x = 46 + col * 400
        f.text(x + 4 * cw, 22, title, 14.5, "f-ink", weight=700)
        top = f.cells(x + 4 * cw, 44, [("1", "seq" if col else "data"), ("1", "data"), ("0", "data"), ("0", "data")], cw=cw, h=34, size=15)
        f.text(x + 4 * cw - 12, 61, "a", 14, "f-ink", anchor="end", mono=True, weight=700)
        bot = f.cells(x, 134, [(b, role) for b in new] + [(b, "data") for b in "1100"], cw=cw, h=34, size=15)
        for k in range(4):
            f.line(top[k].cx, 80, bot[k + 4].cx, 131, role="data", width=1.4, arrow=True)
        if col:
            for k in range(4):
                f.line(top[0].cx - 6, 80, bot[k].cx, 131, role="seq", width=1.4, arrow=True)
        else:
            for k in range(4):
                f.text(bot[k].cx, 120, "补 0", 10.5, "f-dim")
        f.text(x + 4 * cw, 190, expr, 13, "f-ink", mono=True, weight=600)
        f.text(x + 4 * cw, 212, value, 12.5, f"t-{'seq' if col else 'comb'}", weight=650)
    f.line(400, 14, 400, 220, role="line", width=1.2, dash=True)
    return f


@fig("c02_ctx")
def ctx():
    f = Fig(800, 300)
    cw = 30

    def number(x, y, bits, roles, label):
        f.cells(x, y, [(b, r) for b, r in zip(bits, roles)], cw=cw, h=28, size=14)
        f.text(x + len(bits) * cw + 12, y + 14, label, 12, "f-ink2", anchor="start")

    # 左：4 位
    x = 96
    f.text(200, 20, "全部按 4 位算", 14.5, "t-hot", weight=700)
    f.text(200, 42, "assign avg = (a + b) >> 1;", 12.5, "f-ink", mono=True, weight=600)
    number(x + cw, 62, "1001", ["io"] * 4, "a = 9")
    number(x + cw, 94, "1001", ["io"] * 4, "b = 9")
    f.text(x + cw - 14, 108, "+", 16, "f-ink", weight=700)
    f.line(x - 8, 128, x + 5 * cw + 8, 128, width=1.5)
    f.cells(x, 136, [("1", "hot")], cw=cw, h=28, size=14)
    f.line(x + 3, 139, x + cw - 3, 161, role="hot", width=2)
    number(x + cw, 136, "0010", ["io"] * 4, "和只剩 2")
    f.text(x - 10, 150, "进位没处放", 11.5, "t-hot", anchor="end", weight=650)
    f.text(x + cw - 14, 194, ">> 1", 12.5, "f-ink", anchor="end", mono=True, weight=700)
    number(x + cw, 180, "0001", ["hot"] * 4, "avg = 1  ✗")
    # 右：5 位
    x = 496
    f.text(600, 20, "先扩成 5 位再算", 14.5, "t-mem", weight=700)
    f.text(600, 42, "({1'b0, a} + {1'b0, b}) >> 1", 12.5, "f-ink", mono=True, weight=600)
    number(x, 62, "01001", ["gold"] + ["io"] * 4, "a = 9")
    number(x, 94, "01001", ["gold"] + ["io"] * 4, "b = 9")
    f.text(x - 14, 108, "+", 16, "f-ink", weight=700)
    f.line(x - 8, 128, x + 5 * cw + 8, 128, width=1.5)
    number(x, 136, "10010", ["mem"] + ["io"] * 4, "和 = 18")
    f.text(x - 14, 194, ">> 1", 12.5, "f-ink", anchor="end", mono=True, weight=700)
    number(x, 180, "01001", ["io"] + ["mem"] * 4, "avg = 9  ✓")
    f.line(400, 12, 400, 222, role="line", width=1.2, dash=True)
    f.note(400, 262, "规则：一个表达式里所有操作数先统一到“最宽的那个”的位宽，赋值号左边也算在内。\n左边 avg、a、b 都是 4 位，所以加法只有 4 位；>> 1 发生在进位丢掉之后。", role="gold", size=12.5)
    return f


@fig("c02_ops")
def ops():
    f = Fig(800, 262)
    cw = 30
    titles = [("按位  &  |  ^  ~", "comb", "每一位各算各的", "结果和操作数一样宽"),
              ("逻辑  &&  ||  !", "ctl", "先把每个操作数压成真 / 假", "结果只有 1 位"),
              ("缩减  &a  |a  ^a", "seq", "把一个向量的所有位折叠起来", "结果只有 1 位")]
    for i, (title, role, l1, l2) in enumerate(titles):
        x = 14 + i * 264
        f.rect(x, 12, 248, 238, "f-paper", 12)
        f.text(x + 124, 34, title, 14.5, f"t-{role}", weight=700, mono=True)
        f.text(x + 124, 214, l1, 12, "f-ink2")
        f.text(x + 124, 233, l2, 12, "f-ink", weight=650)
    # 按位
    x = 14 + 78
    f.cells(x, 56, list("1010"), cw=cw, h=28, role="io", size=14)
    f.cells(x, 92, list("0110"), cw=cw, h=28, role="io", size=14)
    f.cells(x, 148, list("0010"), cw=cw, h=28, role="comb", size=14)
    f.text(x - 12, 70, "a", 13, "f-ink", anchor="end", mono=True, weight=700)
    f.text(x - 12, 106, "b", 13, "f-ink", anchor="end", mono=True, weight=700)
    f.text(x - 12, 162, "a & b", 13, "t-comb", anchor="end", mono=True, weight=700)
    for k in range(4):
        f.line(x + k * cw + cw / 2, 124, x + k * cw + cw / 2, 145, role="comb", width=1.3, arrow=True)
    # 逻辑
    x = 14 + 264 + 30
    f.cells(x, 56, list("1010"), cw=cw, h=28, role="io", size=14)
    f.cells(x, 92, list("0110"), cw=cw, h=28, role="io", size=14)
    f.text(x - 10, 70, "a", 13, "f-ink", anchor="end", mono=True, weight=700)
    f.text(x - 10, 106, "b", 13, "f-ink", anchor="end", mono=True, weight=700)
    for y in (70, 106):
        f.wire((x + 4 * cw + 6, y), "h", x + 4 * cw + 30, role="ctl", width=1.3)
        f.text(x + 4 * cw + 36, y, "非零 → 真", 11.5, "t-ctl", anchor="start", weight=600)
    f.cells(x + 3 * cw, 148, [("1", "ctl")], cw=cw, h=28, size=14)
    f.text(x + 3 * cw - 12, 162, "a && b", 13, "t-ctl", anchor="end", mono=True, weight=700)
    f.text(x + 4 * cw + 12, 162, "真且真", 11.5, "f-ink2", anchor="start")
    # 缩减
    x = 14 + 528 + 24
    f.cells(x, 56, list("1010"), cw=cw, h=28, role="io", size=14)
    f.text(x - 10, 70, "a", 13, "f-ink", anchor="end", mono=True, weight=700)
    rows = [("&a", "0", "全是 1 吗"), ("|a", "1", "有 1 吗"), ("^a", "0", "1 的个数是奇数吗")]
    for k, (op, val, meaning) in enumerate(rows):
        y = 100 + k * 34
        f.text(x + 24, y + 14, op, 13, "t-seq", anchor="end", mono=True, weight=700)
        f.cells(x + 36, y, [(val, "seq")], cw=cw, h=28, size=14)
        f.text(x + 36 + cw + 10, y + 14, meaning, 11.5, "f-ink2", anchor="start")
    return f
