"""《C 扩展》一章的手绘图。cext_align 里的地址和指令就是 labs/cext/prog/mix.s 汇编出来的那一段。"""
from figlib import Fig
from reg import fig


@fig("cext_save")
def save():
    f = Fig(840, 316)
    u, x = 25.0, 20
    f.text(x, 14, "addi sp, sp, -32", 14, "f-ink", anchor="start", mono=True, weight=700)
    f.text(x + 800, 14, "32 位", 13, "f-ink2", anchor="end", weight=650)
    a = f.bits(x, 42, [(31, 20, "立即数 12 位", "data", "111111100000"), (19, 15, "rs1", "seq", "00010"), (14, 12, "funct3", "ctl", "000"),
                       (11, 7, "rd", "seq", "00010"), (6, 0, "opcode", "ctl", "0010011")], bit_w=u, h=44)
    y2 = 208
    x2 = x + 8 * u
    b = f.bits(x2, y2, [(15, 13, "funct3", "ctl", "000"), (12, 12, "", "data", "1"), (11, 7, "rd，也是 rs1", "seq", "00010"), (6, 2, "立即数低 5 位", "data", "00000"), (1, 0, "op", "ctl", "01")],
               total=16, bit_w=u, h=44)
    f.text(x2 - 14, y2 + 22, "c.addi sp, -32", 14, "f-ink", anchor="end", mono=True, weight=700)
    f.text(x2 + 414, y2 + 22, "16 位", 13, "f-ink2", anchor="start", weight=650)
    # 三处省下来的
    f.wire((a[0].cx, 86), "v", 116, "h", b[1].cx, "v", y2 - 16, role="data")
    f.pill(a[0].cx, 130, "−32 只用得着 6 位：省 6", role="data")
    f.wire((a[1].cx, 86), "v", 150, "h", b[2].cx - 18, "v", y2 - 16, role="seq")
    f.wire((a[3].cx, 86), "v", 150, "h", b[2].cx + 18, "v", y2 - 16, role="seq")
    f.pill(b[2].cx, 172, "同一个寄存器只写一次：省 5", role="seq")
    f.wire((a[4].cx, 86), "v", 126, "h", b[4].cx, "v", y2 - 16, role="ctl")
    f.pill(a[4].cx + 8, 142, "7 位变 2 位：省 5", role="ctl")
    f.text(420, 288, "6 + 5 + 5 = 16，正好省掉一半", 14, "t-hot", weight=700)
    return f


@fig("cext_align")
def align():
    f = Fig(840, 330)
    half, x0, y0 = 66, 20, 58
    insns = [("c.addi", 1, "①", "io"), ("c.mv", 1, "②", "comb"), ("lui", 2, "③", "mem"), ("c.addi", 1, "①", "io"), ("xor", 2, "④", "hot"), ("add", 2, "④", "hot"),
             ("c.addi", 1, "②", "comb"), ("c.bnez", 1, "①", "io"), ("", 1, "", "")]
    f.text(x0, 12, "存储器里的样子，左边是低地址", 13, "f-ink", anchor="start", weight=700)
    for w in range(6):
        x = x0 + w * 2 * half
        f.text(x + half, 34, f"0x{0x80000008 + 4 * w:08x}", 11, "f-dim", mono=True)
        f.rect(x + 1, y0 - 8, 2 * half - 2, 62, "f-paper", 7)
    k = 0
    for name, n, mark, role in insns:
        x = x0 + k * half
        if name:
            f.rect(x + 5, y0, n * half - 10, 46, f"f-{role}", 6)
            f.text(x + n * half / 2, y0 + 15, name, 12.5, "f-ink", mono=True, weight=650)
            f.text(x + n * half / 2, y0 + 34, mark, 13, f"t-{role}", weight=700)
        k += n
    rows = [("①", "io", "字的低半是一条 16 位的指令", "交出低半，高半先存起来"),
            ("②", "comb", "存着的半个字自己就是一条", "交出去；不用等新的字，手里空了"),
            ("③", "mem", "一条 32 位的指令正好占满一个字", "整个字交出去"),
            ("④", "hot", "存着的只是一条 32 位指令的前一半", "和新字的低半拼起来交出去，新字的高半再存起来")]
    for i, (mark, role, what, do) in enumerate(rows):
        y = 150 + i * 40
        f.rect(x0, y, 792, 32, "f-paper", 7)
        f.badge(x0 + 20, y + 16, mark, role=role)
        f.text(x0 + 44, y + 16, what, 13, "f-ink", anchor="start", weight=600)
        f.text(x0 + 330, y + 16, do, 13, "f-ink2", anchor="start")
    f.text(420, 320, "怎么知道一条有多长：最低两位是 11 就是 32 位的，00、01、10 都是 16 位的", 12.5, "t-ctl", weight=650)
    return f


@fig("cext_place")
def place():
    f = Fig(840, 232)
    q = f.box(12, 84, 100, 76, "队列", "32 位的字", role="seq", size=14)
    cutb = f.box(152, 84, 112, 76, "切", "找出头尾", role="ctl", size=14)
    f.wire(q.r, "h", cutb.x)
    m = f.mux(540, 50, h=144, n=2, labels=["1", "0"])
    top, low = m["i"]
    f.wire((264, top[1]), "h", top[0], role="data", width=2)
    f.text(396, top[1] - 12, "32 位的指令，原样过去", 12, "f-ink2")
    rvc = f.box(336, low[1] - 28, 124, 56, "rvc", "16 位变 32 位", role="comb", mono=True)
    f.wire((264, low[1]), "h", rvc.x, role="data", width=2)
    f.wire(rvc.r, "h", low[0], role="data", width=2)
    d = f.box(636, 84, 124, 76, "decode", "一个字没有改", role="ctl", mono=True)
    f.wire(m["o"], "h", d.x, role="data", width=2)
    f.text(602, 110, "insn", 11.5, "f-ink2", mono=True)
    f.wire(d.r, "h", 826)
    f.wire((208, 160), "v", 218, "h", m["s"][0], "v", m["s"][1], role="ctl")
    f.text(380, 206, "is32：这一条有几位", 12, "t-ctl", weight=650)
    f.wire((208, 84), "v", 22, "h", 540, role="ctl")
    f.text(548, 22, "下一条的地址：pc + 4 或者 pc + 2", 12, "t-ctl", anchor="start", weight=650)
    return f
