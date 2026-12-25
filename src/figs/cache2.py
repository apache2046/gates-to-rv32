"""cache（下）的手绘图。角色：存储和有效的副本用 mem，旧的副本用 hot，自己发起的动作用 ctl，还没做的事用虚线。"""
from figlib import Fig
from reg import fig


@fig("cache2_policy")
def policy():
    f = Fig(840, 262)
    for name, y, act, sub, late, end in (("写穿", 26, "改", "内存里的总和它一样", False, "每个 store 都写一次"),
                                         ("写回", 152, "改，标成 dirty", "dirty：内存里那份是旧的", True, "换走的时候，整行写一次")):
        f.text(14, y + 40, name, 16, "f-ink", weight=700, anchor="start")
        cpu = f.box(76, y + 12, 108, 56, "处理器", "sw", role="comb")
        c = f.box(330, y, 200, 80, "cache 里的一行", sub, role="mem")
        m = f.box(714, y + 12, 108, 56, "内存", role="io")
        f.wire(cpu.r, "h", c.x, role="data")
        f.text((cpu.x2 + c.x) / 2, y + 26, act, 12.5, "t-data", weight=650)
        f.wire(c.r, "h", m.x, role="hot" if not late else "ctl", dash=late)
        f.text((c.x2 + m.x) / 2, y + 26, end, 12.5, "t-hot" if not late else "t-ctl", weight=650)
    return f


@fig("cache2_fsm")
def fsm():
    f = Fig(840, 344)
    r = 40
    a = f.state(92, 186, "LOOKUP", "查", r=r, role="io", start=True)
    b = f.state(300, 108, "WB_ASK", "要写回", r=r, role="hot")
    c = f.state(490, 108, "WB_DATA", "送旧行", r=r, role="hot")
    d = f.state(490, 252, "REQUEST", "要新行", r=r, role="ctl")
    e = f.state(650, 252, "FILL", "填新行", r=r, role="mem")
    g = f.state(784, 252, "REPLAY", "再读一次", r=r, role="seq")
    f.loop(a, "命中", "t", role="io")
    f.loop(c, "送一个字，读下一个字", "t", role="hot")
    f.loop(e, "来一个，写一个", "t", role="mem")
    f.arc(a, b, "", bend=0, role="hot")
    f.arc(a, d, "", bend=0, role="ctl")
    f.text(172, 118, "miss，旧行改过", 12, "t-hot", weight=650)
    f.text(244, 240, "miss，旧行没改过", 12, "t-ctl", weight=650)
    f.arc(b, c, "mem_ack", bend=0, role="hot")
    f.arc(c, d, "整行送完", bend=0, role="hot")
    f.arc(d, e, "ack", bend=0, role="ctl")
    f.arc(e, g, "", bend=0, role="mem")
    f.wire((784, 252 + r + 3), "v", 314, "h", 92, "v", 186 + r + 4, role="seq")
    f.text(438, 330, "查同一个地址，这次一定命中；要是写，这时才写", 12.5, "t-seq", weight=650)
    return f


@fig("cache2_smc")
def smc():
    f = Fig(840, 196)
    y, h = 66, 66
    s = f.box(14, y, 100, h, "处理器", "sw 新指令", role="comb")
    d = f.box(190, y, 140, h, "D-cache", "新的，dirty", role="mem")
    m = f.box(410, y, 110, h, "内存", "旧的", role="hot")
    i = f.box(600, y, 120, h, "I-cache", "旧的", role="hot")
    g = f.box(766, y, 62, h, "取指", role="comb", size=13)
    f.wire(s.r, "h", d.x, role="data")
    f.wire(d.r, "h", m.x, role="ctl", dash=True)
    f.wire(m.r, "h", i.x, role="ctl", dash=True)
    f.wire(i.r, "h", g.x, role="hot")
    f.text((d.x2 + m.x) / 2, y - 22, "① 写回", 13, "t-ctl", weight=700)
    f.text((m.x2 + i.x) / 2, y - 22, "② 作废，再取", 13, "t-ctl", weight=700)
    f.text((i.x2 + g.x) / 2, y + h + 20, "取到旧的", 12.5, "t-hot", weight=650)
    f.text(365, y + h + 44, "两条虚线，硬件都不会自己去走：要靠一条 fence.i", 13, "f-ink", weight=650)
    return f


@fig("cache2_two")
def two():
    f = Fig(840, 262)
    for x, core, state, role in ((70, "核 0 刚写了 x = 1", "x = 1，新的", "mem"), (530, "核 1 来读 x", "x = 0，旧的", "hot")):
        a = f.box(x, 18, 240, 46, core, role="comb")
        b = f.box(x, 104, 240, 58, f"核 {0 if x < 100 else 1} 的 cache", state, role=role)
        f.wire(a.b, "v", b.y, role="data")
    f.text(420, 133, "谁来告诉它？", 15, "t-hot", weight=700)
    m = f.box(300, 202, 240, 46, "内存：x = 0，旧的", role="hot")
    f.wire((190, 162), "v", 225, "h", m.x, role="ctl", dash=True, arrow=False)
    f.wire((650, 162), "v", 225, "h", m.x2, role="ctl", dash=True, arrow=False)
    return f


@fig("cache2_msi")
def msi():
    f = Fig(840, 344)
    r = 46
    i = f.state(120, 170, "I", "没有", r=r, role="io", start=True)
    s = f.state(420, 170, "S", "可能都有", r=r, role="mem")
    m = f.state(720, 170, "M", "只有我，改过", r=r, role="hot")
    f.arc(i, s, "自己读 · RD", bend=0, role="ctl")
    f.arc(s, m, "自己写 · UPG", bend=0, role="ctl")
    f.arc(i, m, "自己写 · RDX", bend=0.2, role="ctl")
    f.loop(s, "自己读", "t", role="io")
    f.loop(m, "自己读、写", "t", role="io")
    f.arc(s, i, "听见别人要写", bend=0.15, role="seq")
    f.arc(m, s, "听见别人要读：拿出来", bend=0.15, role="seq", at=0.6)
    f.arc(m, i, "听见别人要写：拿出来，再作废", bend=0.22, role="seq")
    return f


@fig("cache2_buffers")
def buffers():
    f = Fig(840, 270)
    for k, x, code, buf, got in ((0, 40, "x = 1；r1 = y", "x = 1，还没写出去", "r1 = 0"), (1, 520, "y = 1；r2 = x", "y = 1，还没写出去", "r2 = 0")):
        a = f.box(x, 18, 280, 48, f"核 {k}：{code}", role="comb")
        b = f.box(x + (0 if k == 0 else 120), 110, 160, 46, "写缓冲", buf, role="gold", size=13)
        f.wire((b.cx, a.y2), "v", b.y, role="data")
        gx = x + (220 if k == 0 else 60)
        f.wire((gx, 206), "v", a.y2, role="hot")
        f.text(gx + (12 if k == 0 else -12), 134, got, 14, "t-hot", anchor="start" if k == 0 else "end", weight=700)
        f.wire((b.cx, b.y2), "v", 206, role="ctl", dash=True)
    f.box(40, 208, 760, 44, "内存：x = 0，y = 0", role="io")
    return f


@fig("cache2_walk")
def walk():
    f = Fig(840, 262)
    c = 19
    for p, (x, name, note) in enumerate(((44, "i j k：顺着一列往下", "8 个数，在 8 个 cache line 里"), (344, "i k j：顺着一行往右", "8 个数，在 2 个 cache line 里"), (644, "分块：一小块用完再走", "16 个数，在 4 个 line 里，反复用"))):
        f.text(x + 4 * c, 18, name, 13.5, "f-ink", weight=700)
        for i in range(8):
            for j in range(8):
                on = (j == 2) if p == 0 else (i == 2) if p == 1 else (i < 4 and j < 4)
                f.rect(x + j * c + (3 if j >= 4 else 0), 36 + i * c, c - 2, c - 2, ("f-hot" if p == 0 else "f-mem") if on else "f-io", 2)
        f.text(x + 4 * c, 36 + 8 * c + 18, note, 12.5, "t-hot" if p == 0 else "t-mem", weight=650)
    f.text(420, 244, "矩阵 B 的一角，横着 4 个数是一个 cache line。涂了色的是里层循环走到的；程序里的小块是 8 × 8，这里画小了", 12.5, "f-ink2")
    return f
