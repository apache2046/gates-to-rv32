"""第 14 章的手绘图：陷入与返回、精确、中断开关的两位、定时器到处理器。"""
from figlib import Fig
from reg import fig


def code(f, x, y, lines, w, hot=None, good=None, rh=24):
    """A strip of code lines; returns {index: (x, y_mid, x2)}."""
    pos = {}
    for k, t in enumerate(lines):
        yy = y + k * rh
        cls = "f-hot" if k == hot else "f-mem" if k == good else "f-paper"
        f.rect(x, yy, w, rh - 3, cls, 4, 'stroke-width="1.1"')
        f.text(x + 10, yy + (rh - 3) / 2, t, 11.5, "f-ink", anchor="start", mono=True, weight=700 if k in (hot, good) else 400)
        pos[k] = (x, yy + (rh - 3) / 2, x + w)
    return pos


@fig("c14_flow")
def flow():
    f = Fig(800, 318)
    f.text(140, 18, "主程序", 13, "f-ink", weight=700)
    f.text(612, 18, "处理程序（地址在 mtvec 里）", 13, "f-ink", weight=700)
    a = code(f, 30, 36, ["li    a0, 1", "ecall", "addi  a0, a0, 100", "…"], 220, hot=1, good=2)
    b = code(f, 500, 36, ["csrr  s0, mcause", "csrr  s1, mepc", "…", "csrw  mepc, t1", "mret"], 224, good=4)
    # ① 陷入
    f.wire((a[1][2], a[1][1]), "h", 380, "v", b[0][1], "h", b[0][0], role="hot", width=2.2)
    f.badge(380, a[1][1] - 16, "1", role="hot")
    f.text(398, a[1][1] - 16, "陷入", 12, "t-hot", anchor="start", weight=700)
    # ② 返回
    f.wire((b[4][0], b[4][1]), "h", 430, "v", a[2][1], "h", a[2][2], role="mem", width=2.2)
    f.badge(430, b[4][1] + 18, "2", role="mem")
    f.text(448, b[4][1] + 18, "mret", 12, "t-mem", anchor="start", weight=700, mono=True)
    # 硬件做的四件事
    f.text(30, 192, "陷入的那一拍，硬件一次做完这几件事：", 12.5, "f-ink", anchor="start", weight=700)
    items = [("mepc", "被打断的那条指令的地址", "comb"), ("mcause", "原因", "comb"), ("mtval", "附带的信息", "comb"),
             ("mstatus", "把中断关掉", "ctl"), ("pc", "换成 mtvec 里的地址", "seq")]
    x = 30
    for name, what, role in items:
        w = 148
        f.rect(x, 210, w, 50, f"f-{role}", 7, 'stroke-width="1.3"')
        f.text(x + w / 2, 226, name, 12.5, f"t-{role}", mono=True, weight=700)
        f.text(x + w / 2, 246, what, 11, "f-ink")
        x += w + 6
    f.text(30, 288, "mret 只做两件：pc 换成 mepc 里的地址；把中断开关恢复成陷入之前的样子。", 12, "f-ink2", anchor="start")
    return f


@fig("c14_precise")
def precise():
    f = Fig(800, 238)
    names = [("IF", "第 n + 3 条", "io"), ("ID", "第 n + 2 条", "ctl"), ("EX", "第 n + 1 条", "comb"), ("MEM", "第 n 条", "hot"), ("WB", "第 n − 1 条", "mem")]
    x0, w, gap = 40, 128, 20
    for k, (st, who, role) in enumerate(names):
        x = x0 + k * (w + gap)
        dead = k < 3
        f.rect(x, 70, w, 62, f"f-{role}", 8, 'stroke-width="1.5"' + (' opacity="0.5" stroke-dasharray="5 4"' if dead else ""))
        f.text(x + w / 2, 90, st, 13, f"t-{role}", mono=True, weight=700)
        f.text(x + w / 2, 112, who, 12, "f-ink")
        if dead:
            f.text(x + w - 14, 82, "✕", 14, "t-hot", weight=700)
        if k < 4:
            f.wire((x + w, 101), "h", x + w + gap, role="ink")
    f.text(x0 + 3 * (w + gap) + w / 2, 52, "出了例外：在这里做决定", 12.5, "t-hot", weight=700)
    f.brace(x0, x0 + 2 * (w + gap) + w, 144, "比它年轻：还没有改过任何东西，全部作废", up=False, role="hot")
    f.brace(x0 + 4 * (w + gap), x0 + 4 * (w + gap) + w, 144, "比它老：照常做完", up=False, role="mem")
    f.wire((x0 + 3 * (w + gap) + w / 2, 132), "v", 206, "h", 20, "v", 101, "h", x0, role="hot", width=2)
    f.text(250, 220, "下一拍从 mtvec 取指", 12, "t-hot", weight=650)
    return f


@fig("c14_mstatus")
def mstatus():
    f = Fig(800, 170)

    def state(x, title, mpie, mie):
        f.text(x + 62, 30, title, 12.5, "f-ink", weight=700)
        f.rect(x, 50, 62, 50, "f-ctl", 6, 'stroke-width="1.4"')
        f.rect(x + 62, 50, 62, 50, "f-ctl", 6, 'stroke-width="1.4"')
        f.text(x + 31, 64, "MPIE", 10.5, "t-ctl", mono=True, weight=700)
        f.text(x + 93, 64, "MIE", 10.5, "t-ctl", mono=True, weight=700)
        f.text(x + 31, 84, mpie, 15, "f-ink", mono=True, weight=700)
        f.text(x + 93, 84, mie, 15, "f-ink", mono=True, weight=700)

    state(40, "主程序里", "?", "1")
    state(338, "处理程序里", "1", "0")
    state(636, "回到主程序", "1", "1")
    f.wire((164, 75), "h", 338, role="hot", width=2)
    f.text(251, 58, "陷入", 12, "t-hot", weight=700)
    f.text(251, 118, "MPIE ← MIE\nMIE ← 0", 11.5, "f-ink2", mono=True)
    f.wire((462, 75), "h", 636, role="mem", width=2)
    f.text(549, 58, "mret", 12, "t-mem", weight=700, mono=True)
    f.text(549, 118, "MIE ← MPIE\nMPIE ← 1", 11.5, "f-ink2", mono=True)
    f.text(400, 156, "MIE 是总开关。陷入时把它的值存进 MPIE 再关掉，mret 时原样拿回来：两位寄存器，一层的“栈”。", 11.5, "f-ink2")
    return f


@fig("c14_timer")
def timer():
    f = Fig(800, 236)
    g1 = f.group(24, 36, 330, 170, "定时器（处理器外面的一个外设）", role="io")
    mt = f.reg(48, 70, 110, 44, "mtime", "每拍加 1", size=13, mono=True)
    mc = f.reg(48, 140, 110, 44, "mtimecmp", "程序写的", size=13, mono=True)
    cmp_ = f.box(214, 100, 72, 52, "≥ ?", role="comb", size=16)
    f.wire(mt.r, "h", 186, "v", 114, "h", cmp_.x, role="ink")
    f.wire(mc.r, "h", 186, "v", 138, "h", cmp_.x, role="ink")
    g2 = f.group(436, 36, 340, 170, "处理器", role="io")
    f.wire(cmp_.r, "h", 500, role="hot", width=2.2)
    f.text(395, 112, "irq_timer", 11.5, "t-hot", mono=True, weight=700)
    f.text(395, 142, "一直举到被撤销", 10, "f-ink2")
    gate = f.gate("and", 610, 94, s=1.5, role="ctl")
    f.wire((500, 126), "h", 560, "v", gate["a"][1], "h", gate["a"][0], role="hot", width=2.2, arrow=False)
    f.text(528, 86, "mip.MTIP", 10.5, "t-hot", mono=True, weight=700)
    f.pill(520, 160, "mie.MTIE", role="ctl", mono=True)
    f.pill(520, 186, "mstatus.MIE", role="ctl", mono=True)
    f.wire((572, 160), "h", 590, "v", 119, "h", 612, role="ctl", arrow=False)
    f.wire((578, 186), "h", 598, "v", gate["b"][1], "h", gate["b"][0], role="ctl", arrow=False)
    f.wire(gate["o"], "h", 760, role="hot", width=2.2)
    f.text(722, 104, "响应中断", 12, "t-hot", weight=700)
    f.text(400, 224, "三个条件同时成立才响应：中断在请求，这一种中断被允许，总开关开着。", 11.5, "f-ink2")
    _ = g1, g2
    return f
