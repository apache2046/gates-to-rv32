"""《项目 1：七段显示计算器》（calc）的手绘图。"""
from figlib import Fig
from reg import fig

# 和 src/widgets/sevenseg.js、labs/calc/sol/seg7.sv 同一套图案，{g, f, e, d, c, b, a}
SEG = {" ": 0x00, "0": 0x3F, "1": 0x06, "2": 0x5B, "3": 0x4F, "4": 0x66, "5": 0x6D, "6": 0x7D, "7": 0x07, "8": 0x7F, "9": 0x6F, "-": 0x40, "E": 0x79, "r": 0x50}
SHAPE = {"a": "24,10 30,4 78,4 84,10 78,16 30,16", "b": "86,12 92,18 92,62 86,68 80,62 80,18", "c": "86,72 92,78 92,122 86,128 80,122 80,78",
         "d": "24,130 30,124 78,124 84,130 78,136 30,136", "e": "22,72 28,78 28,122 22,128 16,122 16,78", "f": "22,12 28,18 28,62 22,68 16,62 16,18",
         "g": "24,70 30,64 78,64 84,70 78,76 30,76"}


def digit(f: Fig, x: float, y: float, ch: str, s: float = 0.4) -> None:
    """一位数码管，宽 108s，高 140s。"""
    for k, name in enumerate("abcdefg"):
        pts = " ".join(f"{x + float(p.split(',')[0]) * s:.1f},{y + float(p.split(',')[1]) * s:.1f}" for p in SHAPE[name].split())
        f.raw(f'<polygon points="{pts}" ' + ('class="b-hot"/>' if SEG[ch] >> k & 1 else 'style="fill:var(--line2)"/>'))


def show(a: int, op: str, b: int) -> tuple:
    """照需求表：四个字符，和用到的那一条。"""
    if op == "÷" and b == 0:
        return " Err", 7
    v = {"+": a + b, "−": a - b, "×": a * b, "÷": a // (b or 1)}[op]
    return ("----", 5) if v > 9999 else (f"{v:4d}", {"+": 1, "−": 3 if v < 0 else 2, "×": 4, "÷": 6}[op])


@fig("calc_glyphs")
def glyphs():
    """段的名字，和要用到的十四种图案。"""
    f = Fig(840, 268)
    s = 1.3
    digit(f, 6, 34, "8", s)
    for name, pts in SHAPE.items():
        c = [tuple(map(float, p.split(","))) for p in pts.split()]
        f.text(6 + (c[0][0] + c[3][0]) / 2 * s, 34 + (c[0][1] + c[3][1]) / 2 * s, name, 13, "b-paper", mono=True, weight=700)
    f.text(76, 244, "七段的名字", 13, "f-ink", weight=700)
    f.line(168, 20, 168, 250, role="line", width=1.2)
    for k, ch in enumerate("0123456789-Er "):
        x, y = 182 + (k % 7) * 94, 14 + (k // 7) * 128
        digit(f, x + 20, y, ch, 0.5)
        bits = f"{SEG[ch]:07b}"
        f.text(x + 47, y + 90, {"-": "负号", " ": "熄灭"}.get(ch, ch), 13, "f-ink", weight=700, mono=ch not in "- ")
        f.text(x + 47, y + 108, bits[:3] + "_" + bits[3:], 11.5, "f-ink2", mono=True)
    return f


@fig("calc_show")
def examples():
    """八组容易出错的输入，各应当显示成什么。"""
    f = Fig(840, 300)
    cases = [(12, "+", 30, "靠右，多余的 0 不显示"), (7, "−", 7, "0 要显示出来"), (3, "−", 5, "负号紧挨着数字"), (0, "−", 255, "四位正好放满"),
             (99, "×", 101, "9999，还放得下"), (100, "×", 100, "10000，放不下了"), (7, "÷", 9, "只要商"), (5, "÷", 0, "除以 0")]
    want = ["  42", "   0", "  -2", "-255", "9999", "----", "   0", " Err"]
    for k, (a, op, b, note) in enumerate(cases):
        text, req = show(a, op, b)
        assert text == want[k]
        x, y = 14 + (k % 4) * 206, 8 + (k // 4) * 148
        f.text(x + 97, y + 11, f"{a} {op} {b}", 14.5, "f-ink", weight=700)
        f.rect(x, y + 26, 194, 72, "f-io", 8, 'stroke-width="1.2"')
        for i, ch in enumerate(text):
            digit(f, x + 11 + i * 43, y + 35, ch, 0.39)
        f.text(x + 97, y + 114, f"R{req}：{note}", 12.5, "f-ink2")
    return f


@fig("calc_blocks")
def blocks():
    """一种分法：算、变成十进制、排版、译码。"""
    f = Fig(840, 214)
    y, h = 40, 72
    names = (("算", "arith", "comb", 104, 116), ("变成十进制", "bin2bcd", "mem", 316, 116), ("排版", "layout", "ctl", 520, 116), ("译码 × 4", "seg7", "data", 716, 104))
    b = [f.box(x, y, w, h, t, sub, role=r, size=15) for t, sub, r, x, w in names]
    for k, (n, w) in enumerate((("a", "8"), ("b", "8"), ("op", "2"))):
        yy = y + 14 + 22 * k
        f.text(18, yy, n, 14, "f-ink", mono=True, weight=700, anchor="start")
        f.wire((44, yy), "h", b[0].x, role="io")
        f.text(70, yy - 8, w, 11, "f-dim", mono=True)
    for p, q, top, bot in ((0, 1, "绝对值", "16 位"), (1, 2, "五位数字", "5 × 4 位"), (2, 3, "编号", "4 × 4 位")):
        f.wire(b[p].r, "h", b[q].x, role="data", bus=True)
        mid = (b[p].x2 + b[q].x) / 2 - 3
        f.text(mid, b[p].cy - 14, top, 12, "f-ink2", weight=600)
        f.text(mid, b[p].cy + 16, bot, 11.5, "f-dim")
    f.wire((b[0].cx, b[0].y2), "v", 158, "h", b[2].cx, "v", b[2].y2, role="hot")
    f.text((b[0].cx + b[2].cx) / 2, 146, "是负数、除以 0：各 1 位，不经过十进制那一块", 12.5, "t-hot", weight=600)
    f.wire((b[3].cx, b[3].y2), "v", 158, role="data", bus=True)
    f.text(b[3].cx, 172, "seg，4 × 7 位", 12.5, "f-ink", weight=650)
    f.text(420, 200, "前三块各一份，译码要四份，每位数码管一份", 12.5, "f-ink2")
    return f


@fig("calc_double")
def doubling():
    """从最高位往下读：每多读一位，就是翻倍再加上它。"""
    f = Fig(840, 214)
    n = 156
    bits = f"{n:08b}"
    x0, step, w = 66, 96, 58
    f.text(16, 38, "读进来", 13, "f-ink", anchor="start", weight=700)
    f.text(16, 128, "到此", 13, "f-ink", anchor="start", weight=700)
    f.text(16, 146, "为止", 13, "f-ink", anchor="start", weight=700)
    v = 0
    for k, c in enumerate(bits):
        x = x0 + 14 + k * step
        old, v = v, 2 * v + int(c)
        f.cells(x + 12, 22, [(c, "data" if c == "1" else "io")], cw=34, h=32, size=16)
        f.wire((x + 29, 56), "v", 118, role="data")
        f.box(x, 118, w, 38, str(v), role="mem" if k == 7 else "io", mono=True, size=16, rx=6)
        if k:
            f.wire((x - step + w, 137), "h", x, role="comb")
            f.text(x - (step - w) / 2, 124, "× 2", 11, "t-comb", weight=650, mono=False)
        f.text(x + 35, 90, "+" + c, 12, "t-data", weight=650, mono=True, anchor="start")
        assert v == n >> (7 - k) and v == 2 * old + int(c)
    f.text(420, 190, "156 = 10011100。从最高位开始读，读完八位，手里的数就是 156。例如 39 = 19 × 2 + 1", 13, "f-ink2")
    return f


@fig("calc_plus3")
def plus3():
    """一位十进制数字翻倍：直接左移，和先加 3 再左移。"""
    f = Fig(840, 348)
    cw = 40

    def nibble(x, y, v, bits=4, roles=None):
        return f.cells(x, y, [(c, (roles or {}).get(k, "io")) for k, c in enumerate(f"{v:0{bits}b}")], cw=cw, h=34, size=16)

    f.text(200, 16, "7 直接左移", 14.5, "f-ink", weight=700)
    nibble(110, 36, 7)
    f.text(96, 53, "7", 14, "f-ink", anchor="end", mono=True, weight=700)
    nibble(110, 126, 14, roles={0: "hot", 1: "hot", 2: "hot", 3: "hot"})
    f.wire((190, 74), "v", 122, role="ink")
    f.text(200, 98, "左移一位", 12.5, "f-ink2", anchor="start")
    f.text(190, 178, "这一格成了 14，它不是一位十进制数字，\n也没有东西进到左边那一位", 12.5, "t-hot", weight=600)

    f.line(396, 8, 396, 206, role="line", width=1.2)
    f.text(620, 16, "7 先加 3，再左移", 14.5, "f-ink", weight=700)
    nibble(540, 36, 7)
    f.text(526, 53, "7", 14, "f-ink", anchor="end", mono=True, weight=700)
    nibble(540, 82, 10, roles={k: "gold" for k in range(4)})
    f.text(526, 99, "加 3", 13, "t-gold", anchor="end", weight=700)
    c = nibble(500, 128, 20, bits=5, roles={0: "mem", **{k: "data" for k in range(1, 5)}})
    f.text(486, 145, "左移", 13, "f-ink2", anchor="end", weight=600)
    f.text(c[0].cx, 176, "进 1", 12.5, "t-mem", weight=700)
    f.text((c[1].x + c[4].x2) / 2, 176, "留下 4", 12.5, "t-data", weight=700)
    f.text(620, 200, "7 × 2 = 14：左边一位进 1，自己留 4", 12.5, "f-ink2")

    ds = range(5, 10)
    for d in ds:
        assert (d + 3 << 1) >> 4 == 1 and (d + 3 << 1) & 15 == 2 * d - 10
    f.grid(130, 224, [["这一位"] + [str(d) for d in ds], ["加 3"] + [str(d + 3) for d in ds],
                      ["再左移一位"] + [str(d + 3 << 1) for d in ds], ["就是 16 加"] + [(str((d + 3 << 1) - 16), "data") for d in ds]],
           [130] + [90] * 5, rh=26, size=13)
    f.text(420, 340, "左移以后都不小于 16，正好进到左边一格；留在原地的，就是翻倍以后的个位", 12.5, "f-ink2")
    return f


@fig("calc_dabble")
def dabble():
    """156 走完八步。"""
    n, steps = 156, []
    bits = f"{n:08b}"
    r = 0
    steps.append(("开始", 0, bits, [], ""))
    for k, c in enumerate(bits):
        fixed, marks = r, []
        for d in range(3):
            if (r >> 4 * d & 15) >= 5:
                fixed += 3 << 4 * d
                marks.append(d)
        if marks:
            steps.append(("加 3", fixed, bits[k:], marks, "、".join({0: "个位", 1: "十位", 2: "百位"}[d] for d in sorted(marks, reverse=True)) + "不小于 5"))
        r = fixed << 1 | int(c)
        val = n >> 7 - k
        assert int(f"{r:03x}") == val
        steps.append((f"左移 {k + 1}", r, bits[k + 1:], [], str(val)))
    f = Fig(840, 44 + 25 * len(steps) + 34)
    cw, xs = 26, (150, 266, 382)
    for x, t in zip(xs, ("百位", "十位", "个位")):
        f.text(x + 2 * cw, 16, t, 13.5, "f-ink", weight=700)
    f.text(560, 16, "还没读的位", 13.5, "f-ink", weight=700)
    f.text(720, 16, "到此为止的数", 13.5, "f-ink", weight=700)
    for i, (name, v, rest, marks, note) in enumerate(steps):
        y = 34 + 25 * i
        f.text(128, y + 11, name, 12.5, "t-gold" if marks else "f-ink", anchor="end", weight=650)
        for j, x in enumerate(xs):
            d = v >> 4 * (2 - j) & 15
            on = 2 - j in marks
            f.cells(x, y, [(c, "gold" if on else "data" if c == "1" else "io") for c in f"{d:04b}"], cw=cw, h=22, size=13)
        f.text(512, y + 11, " ".join(rest), 13, "f-ink2", mono=True, anchor="start")
        f.text(720, y + 11, note, 12.5 if marks else 14, "t-gold" if marks else "f-ink", weight=600 if marks else 700, mono=not marks)
    f.text(420, 44 + 25 * len(steps) + 16, "八次左移，156 的三位数字 1、5、6 就排好了。黄色是左移之前加过 3 的那一格", 12.5, "f-ink2")
    return f


@fig("calc_lead")
def lead():
    """哪些位置不用显示，负号放在哪里。"""
    f = Fig(840, 274)
    cw = 66
    for p, (digits, title) in enumerate((("0042", "数字是 0 0 4 2"), ("0000", "数字是 0 0 0 0"))):
        x0 = 156 + p * 370
        flags, run = [], True
        for i, c in enumerate(digits):
            run = run and c == "0" and i < 3                     # 个位永远显示
            flags.append(run)
        f.text(x0 + 2 * cw, 16, title, 14, "f-ink", weight=700)
        f.cells(x0, 34, [(c, "io") for c in digits], cw=cw, h=32, size=16)
        f.cells(x0, 82, [("是", "gold") if t else ("否", "io") for t in flags], cw=cw, h=30, size=13.5, mono=False)
        for i in range(3):
            f.wire((x0 + i * cw + cw * 0.7, 116), "v", 122, "h", x0 + (i + 1) * cw + cw * 0.3, "v", 114, role="gold", width=1.4, radius=3)
        plus = [" " if t else c for t, c in zip(flags, digits)]
        minus = list(plus)
        if p == 0:
            at = max(i for i, t in enumerate(flags) if t)
            minus[at] = "-"
            assert "".join(minus) == f"{-int(digits):4d}"
        assert "".join(plus) == f"{int(digits):4d}"
        for row, chars in ((140, plus), (196, minus)):
            if row == 196 and p:
                f.text(x0 + 2 * cw, 220, "0 没有负的", 13, "f-ink2")
                continue
            f.rect(x0, row, 4 * cw, 48, "f-io", 6, 'stroke-width="1.2"')
            for i, ch in enumerate(chars):
                digit(f, x0 + i * cw + 19, row + 5, ch, 0.27)
    for y, t in ((50, "十进制的四位"), (97, "不用显示？"), (164, "正数显示成"), (220, "负数显示成")):
        f.text(140, y, t, 13, "f-ink", anchor="end", weight=650)
    f.text(420, 262, "不用显示：自己是 0，而且左边的全都不用显示。个位例外，永远显示", 12.5, "f-ink2")
    return f
