"""“项目：做一台游戏机”（game）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("game_board")
def game_board():
    f = Fig(840, 344)
    s, x0, y0 = 11, 24, 24
    f.rect(x0, y0, 40 * s, 30 * s * .86, "f-paper", 3, 'stroke-width="1.2"')
    v = s * .86
    f.rect(x0, y0, 40 * s, 2 * v, "f-gold", 0, 'stroke-width="1"')
    f.text(x0 + 20 * s, y0 + v, "第 0、1 行：分数，怎么画随你", 11.5, "f-ink", weight=650)
    for x, y, w, h in ((0, 2, 40, 1), (0, 29, 40, 1), (0, 2, 1, 28), (39, 2, 1, 28)):
        f.rect(x0 + x * s, y0 + y * v, w * s, h * v, "b-io", 0, 'opacity=".75"')
    f.text(x0 + 20 * s, y0 + 11 * v, "场地 38 × 26 格，外面一圈是墙", 13, "f-ink", weight=650)
    for i in range(4):
        f.rect(x0 + (20 - i) * s, y0 + 24 * v, s - 1, v - 1, "b-gold" if i == 0 else "b-mem", 1)
    f.wire((x0 + 21 * s + 2, y0 + 24.5 * v), "h", x0 + 24 * s, role="ink")
    f.text(x0 + 18 * s, y0 + 21.6 * v, "开局：头在第 24 行第 20 列，朝右，一共 4 节", 11.8, "f-ink2")
    f.text(x0 + 20 * s, y0 + 30 * v + 16, "40 列 × 30 行，每格 8 × 8 个像素", 12, "f-ink2")
    gx, gy, c = 540, 60, 22
    f.text(gx + 4 * c, 36, "一格放大了看", 13, "f-ink", weight=700)
    for r in range(8):
        for q in range(8):
            mid = r == 4 and q == 4
            f.rect(gx + q * c, gy + r * c, c, c, "b-mem" if mid else "f-mem" if r and q else "f-paper", 0, 'stroke-width="0.7"')
    f.wire((gx + 4.5 * c, gy + 4.5 * c), "h", gx + 8 * c + 26, role="hot")
    f.text(gx + 8 * c + 32, gy + 4.5 * c - 9, "验收只看", 12, "t-hot", weight=650, anchor="start")
    f.text(gx + 8 * c + 32, gy + 4.5 * c + 9, "这一个像素", 12, "t-hot", weight=650, anchor="start")
    f.text(gx + 4 * c, gy + 8 * c + 22, "其余 63 个画成什么样都行，", 12, "f-ink2")
    f.text(gx + 4 * c, gy + 8 * c + 40, "留一条缝，就看得出一节一节", 12, "f-ink2")
    return f


@fig("game_frame")
def game_frame():
    f = Fig(840, 236)
    x0, w = 92, 720
    f.text(420, 16, "一帧，840,000 个周期。干活的那一段画宽了，实际上只占百分之几", 13, "f-ink", weight=650)
    f.rect(x0, 40, 62, 150, "f-hot", 3, 'stroke-width="0" opacity=".5"')
    f.text(x0 + 31, 206, "消隐", 11.5, "t-hot", weight=650)
    f.text(x0 - 10, 64, "显示控制器", 12, "f-ink", anchor="end", weight=650)
    f.text(x0 - 10, 120, "主循环", 12, "f-ink", anchor="end", weight=650)
    f.text(x0 - 10, 172, "GPIO 0", 12, "f-ink", anchor="end", weight=650, mono=False)
    f.rect(x0 + 64, 48, w - 66, 32, "f-gold", 5, 'stroke-width="1.3"')
    f.text(x0 + 64 + (w - 66) / 2, 64, "扫描画面 A，480 行", 13, "f-ink")
    x = x0 + 8
    for s, ww, r in (("收按键", 76, "ctl"), ("走一格？", 84, "comb"), ("补画 B", 86, "comb"), ("写回 cache", 88, "mem"), ("登记 B", 72, "ctl")):
        f.rect(x, 104, ww - 3, 32, f"f-{r}", 5, 'stroke-width="1.3"')
        f.text(x + (ww - 3) / 2, 120, s, 12, "f-ink", weight=600)
        x += ww
    f.rect(x + 4, 104, x0 + w - x - 6, 32, "f-paper", 5, 'stroke-width="1" stroke-dasharray="5 4"')
    f.text((x + 4 + x0 + w) / 2, 120, "等下一次消隐", 12.5, "f-ink2")
    f.raw(f'<path d="M{x0},{184} H{x0 + 8} V{160} H{x} V{184} H{x0 + w}" class="b-none s-hot" stroke-width="2"/>')
    f.text(x + 14, 170, "这一段的长度 ÷ 一帧 = 处理器占用率", 12, "t-hot", weight=650, anchor="start")
    f.text(420, 226, "下一帧，A 和 B 对调", 12, "f-ink2")
    return f


@fig("game_two")
def game_two():
    f = Fig(840, 270)
    f.text(420, 16, "只在走一步的时候才补画的话，轮到哪一块，它都已经旧了两步", 13.5, "f-ink", weight=700)
    c = 26

    def snake(x, y, head, n, label, role, fade=()):
        for i in range(12):
            r = "f-paper"
            if i == head:
                r = "f-gold"
            elif head - n < i < head:
                r = "f-mem"
            f.rect(x + i * c, y, c - 2, c - 2, r, 3, 'stroke-width="1.1"')
            if i in fade:
                f.raw(f'<rect x="{x + i * c - 1}" y="{y - 1}" width="{c}" height="{c}" rx="4" class="b-none s-hot" stroke-width="2.4"/>')
        f.text(x - 12, y + c / 2, label, 12.5, "f-ink", anchor="end", weight=650)
    snake(150, 50, 7, 4, "现在应当是", "io")
    snake(150, 112, 6, 4, "画面 A 上是", "gold")
    snake(150, 174, 5, 4, "画面 B 上是", "comb", fade=(2, 3, 5, 6, 7))
    f.text(480, 124, "正在显示，不许动", 12.5, "f-ink2", anchor="start")
    f.text(480, 178, "这一帧要补的是它：", 12.5, "f-ink", anchor="start", weight=650)
    f.text(480, 198, "红框的 5 格，不是一步改动的 3 格", 12.5, "t-hot", anchor="start", weight=650)
    f.text(420, 244, "只记得“刚才那一步改了哪几格”是不够的。下一帧轮到 A，它又落后了两步", 12.5, "f-ink2")
    return f
