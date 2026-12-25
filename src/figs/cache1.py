"""cache（上）的手绘图。角色在这一章里固定：tag 用 ctl，index 用 comb，offset 用 io，存储用 mem，触发器用 seq。"""
from figlib import Fig
from reg import fig


@fig("cache1_idea")
def idea():
    f = Fig(840, 262)
    cpu = f.box(26, 92, 128, 84, "处理器", "每个周期要一条指令", role="comb")
    c = f.rect(300, 58, 176, 152, "f-paper", 12)
    f.text(388, 76, "cache", 15, "f-ink", weight=700)
    for i, n in enumerate((3, 4, 9, 10)):
        f.box(318, 90 + i * 24, 140, 21, f"第 {n} 行的副本", role="mem", rx=4, size=12, weight=600)
    f.text(388, 198, "几 KB，1 个周期", 12, "f-ink2")
    m = f.rect(640, 18, 176, 232, "f-paper", 12)
    f.text(728, 36, "内存", 15, "f-ink", weight=700)
    for i in range(8):
        n = [2, 3, 4, 5, 8, 9, 10, 11][i]
        y = 48 + i * 19.5 + (22 if i >= 4 else 0)
        f.box(658, y, 140, 18, f"第 {n} 行", role="mem" if n in (3, 4, 9, 10) else "io", rx=3, size=11.5, weight=500)
    f.text(728, 135, "⋮", 15, "f-dim", weight=700)
    f.text(728, 238, "很大，几十个周期", 12, "f-ink2")
    f.wire((cpu.x2, 118), "h", c.x, role="ctl")
    f.text(227, 107, "地址", 12.5, "t-ctl", weight=650)
    f.wire((c.x, 150), "h", cpu.x2, role="data")
    f.text(227, 163, "命中：下个周期就有", 12.5, "t-data", weight=650)
    f.wire((c.x2, 118), "h", m.x, role="ctl", dash=True)
    f.text(558, 107, "没有：去取一整行", 12.5, "t-ctl", weight=650)
    f.wire((m.x, 150), "h", c.x2, role="mem", bus=True)
    f.text(558, 166, "连着送回来", 12.5, "t-mem", weight=650)
    return f


@fig("cache1_split")
def split():
    f = Fig(840, 292)
    f.text(420, 20, "地址 0x8000_0214，cache 共 1 KB、每行 16 字节：1024 ÷ 16 = 64 格", 13.5, "f-ink", weight=650)
    x, y, w = 36, 62, 24
    tag, idx, off = f.bits(x, y, [(31, 10, "tag", "ctl", "1000 0000 0000 0000 0000 00"), (9, 4, "index", "comb", "10 0001"),
                                  (3, 0, "offset", "io", "0100")], bit_w=w, h=44, size=13.5)
    for box, role, head, lines in ((tag, "ctl", "22 位，值 0x20_0000", "和格子里存的 tag 比：\n一样，才是要找的那一行"), (idx, "comb", "6 位，值 33", "放在第 33 格，\n别的格子不用看"),
                                   (off, "io", "4 位，值 4", "这一行里的\n第 4 个字节")):
        cx = box.cx
        f.wire((cx, y + 44), "v", 144, role=role)
        ww = 214 if role == "ctl" else 122
        cx = max(cx, ww / 2 + 4) if role != "io" else 836 - ww / 2
        f.box(cx - ww / 2, 146, ww, 96, "", role=role)
        f.text(cx, 166, head, 13, f"t-{role}", weight=700)
        f.text(cx, 206, lines, 12.5, "f-ink")
    f.text(420, 268, "容量越大，index 越长；一行越长，offset 越长；剩下的都是 tag", 12.5, "f-ink2")
    return f


@fig("cache1_lookup")
def lookup():
    f = Fig(840, 372)
    # 左：地址
    f.text(82, 16, "这个周期给出的地址", 12.5, "f-ink2", weight=600)
    f.rect(12, 30, 140, 216, "f-paper", 10)
    t = f.box(24, 40, 116, 60, "tag", "22 位", role="ctl", mono=True)
    i = f.box(24, 108, 116, 60, "index", "6 位", role="comb", mono=True)
    o = f.box(24, 176, 116, 60, "字号", "2 位", role="io")
    # 中：三块存储
    v = f.reg(236, 58, 122, 58, "有效位", "64 个触发器")
    r = f.box(236, 138, 122, 58, "tag RAM", "64 × 22 位", role="mem")
    d = f.box(236, 218, 122, 72, "数据 RAM", "256 × 32 位", role="mem")
    a = f.reg(236, 312, 122, 44, "a：记下地址", size=13)
    f.wire(i.r, "h", 188, "v", v.cy, "h", v.x, role="comb")
    f.wire(i.r, "h", 188, "v", r.cy, "h", r.x, role="comb")
    f.wire(i.r, "h", 188, "v", d.y + 24, "h", d.x, role="comb")
    f.dot(188, i.cy, "comb")
    f.wire(o.r, "h", 210, "v", d.y + 50, "h", d.x, role="io")
    f.wire((82, 246), "v", a.cy, "h", a.x, role="ctl", arrow=True)
    # 时钟沿
    f.line(400, 34, 400, 366, role="seq", dash=True)
    f.text(400, 20, "时钟沿：下个周期从这里开始", 12.5, "t-seq", weight=650)
    # 右：比较
    eq = f.box(470, 148, 58, 38, "=", role="comb", size=20)
    f.wire(r.r, "h", eq.x, role="ctl")
    f.text(434, 156, "存的 tag", 11.5, "t-ctl", weight=600)
    f.wire(a.r, "h", 499, "v", eq.y2, role="ctl")
    f.text(446, 324, "要找的 tag", 11.5, "t-ctl", weight=600)
    g = f.gate("and", 596, 104, s=1.1)
    f.wire(v.r, "h", 560, "v", g["a"][1], "h", g["a"][0], role="seq")
    f.wire(eq.r, "h", 560, "v", g["b"][1], "h", g["b"][0], role="comb")
    f.wire(g["o"], "h", 700, role="ctl")
    f.box(702, g["o"][1] - 22, 122, 44, "valid：命中", role="ctl", size=13)
    f.wire((672, g["o"][1]), "v", 194, "h", 700, role="hot")
    f.dot(672, g["o"][1], "ctl")
    f.box(702, 172, 122, 44, "miss：去取", role="hot", size=13)
    f.wire(d.r, "h", 700, role="data")
    f.box(702, d.cy - 22, 122, 44, "rdata", role="data", size=13, mono=True)
    return f


@fig("cache1_assoc")
def assoc():
    f = Fig(840, 334)
    f.text(420, 20, "同样是 8 格的 cache，第 12 行可以放在哪里（绿色）", 14, "f-ink", weight=700)
    ch, top = 26, 74
    # 直接映射
    f.text(140, 48, "直接映射", 14, "f-ink", weight=700)
    for i in range(8):
        f.text(84, top + i * ch + 11, f"第 {i} 格", 12, "f-ink2", anchor="end")
        f.rect(94, top + i * ch, 104, 23, "f-mem" if i == 4 else "f-io", 4)
    f.text(146, top + 4 * ch + 11.5, "12 % 8 = 4", 12, "t-mem", weight=650, mono=True)
    # 两路
    f.text(420, 48, "两路组相联", 14, "f-ink", weight=700)
    for i in range(4):
        y = top + i * 2 * ch
        f.text(306, y + 11, f"第 {i} 组", 12, "f-ink2", anchor="end")
        for w in range(2):
            f.rect(316 + w * 108, y, 104, 23, "f-mem" if i == 0 else "f-io", 4)
    f.text(368, top + 11.5, "12 % 4 = 0", 12, "t-mem", weight=650, mono=True)
    f.text(368, top - 10, "第 0 路", 11, "f-dim")
    f.text(476, top - 10, "第 1 路", 11, "f-dim")
    # 全相联
    f.text(706, 48, "全相联", 14, "f-ink", weight=700)
    for i in range(8):
        f.rect(606 + (i % 4) * 50, top + (i // 4) * ch, 46, 23, "f-mem", 4)
    f.text(706, top + 2 * ch + 16, "只有一组，哪一格都行", 12, "f-ink2")
    y = 300
    for x, s in ((146, "查的时候比 1 个 tag"), (420, "同时比 2 个 tag"), (706, "同时比 8 个 tag")):
        f.pill(x, y, s, role="ctl", size=12.5)
    return f


@fig("cache1_fsm")
def fsm():
    f = Fig(840, 236)
    r = 42
    a = f.state(120, 122, "LOOKUP", "查", r=r, role="io", start=True)
    b = f.state(320, 122, "REQUEST", "要一行", r=r, role="ctl")
    c = f.state(530, 122, "FILL", "填进 RAM", r=r, role="mem")
    d = f.state(740, 122, "REPLAY", "再读一次", r=r, role="seq")
    f.loop(a, "命中，或者没有请求", "t", role="io")
    f.loop(b, "还没有 mem_ack", "t", role="ctl")
    f.loop(c, "来一个字，写一个字", "t", role="mem")
    f.arc(a, b, "miss", bend=0, role="hot")
    f.arc(b, c, "mem_ack", bend=0, role="ctl")
    f.arc(c, d, "整行到齐", bend=0, role="mem")
    f.wire((740, 122 + r + 3), "v", 206, "h", 120, "v", 122 + r + 4, role="seq")
    f.text(430, 220, "查同一个地址，这次一定命中", 12.5, "t-seq", weight=650)
    return f


@fig("cache1_watch")
def watch():
    f = Fig(840, 276)
    s = f.box(20, 22, 218, 208, "", role="gold")
    f.text(129, 44, "求解器随便选", 14.5, "f-ink", weight=700)
    f.text(129, 82, "处理器什么时候取、取哪里", 12.5, "f-ink")
    f.text(129, 106, "存储器多久才应答", 12.5, "f-ink")
    f.text(129, 130, "其他的字各是什么", 12.5, "f-ink")
    f.box(40, 154, 178, 56, "", role="hot")
    f.text(129, 171, "盯住一个字，之后不许变", 12, "t-hot", weight=650)
    f.text(129, 192, "地址 fa，内容 fd", 13, "f-ink", weight=700)
    c = f.box(322, 70, 170, 112, "", role="mem")
    f.text(407, 112, "cache", 16, "f-ink", weight=700)
    f.text(407, 138, "里面怎么做都行", 12, "f-ink2")
    f.wire((s.x2, 104), "h", c.x, role="ctl")
    f.text(280, 92, "取指、应答", 12, "t-ctl", weight=650)
    f.wire((s.x2, 158), "h", c.x, role="hot")
    f.text(280, 173, "送回 fa 时是 fd", 11.5, "t-hot", weight=650)
    k = f.box(584, 70, 236, 112, "", role="comb")
    f.text(702, 98, "检查", 14.5, "f-ink", weight=700)
    f.text(702, 126, "处理器要的是 fa，", 13, "f-ink")
    f.text(702, 148, "交出来的就必须是 fd", 13, "f-ink", weight=650)
    f.wire(c.r, "h", k.x, role="data")
    f.text(538, 114, "rdata", 12, "t-data", weight=650, mono=True)
    f.text(420, 254, "fa、fd 是任选的，所以对它成立，就是对每个地址、每个内容都成立", 13, "f-ink", weight=650)
    return f


@fig("cache1_early")
def early():
    f = Fig(840, 214)
    x0, w = 172, 52
    for i in range(11):
        f.text(x0 + i * w + w / 2, 18, str(i), 11.5, "f-dim")
    f.text(x0 - 12, 18, "发现 miss 之后第几个周期", 11.5, "f-dim", anchor="end")
    head = [("发现", "hot"), ("请求", "ctl"), ("等", None), ("等", None), ("等", None)]
    rows = [("等整行到齐", [("字 0", "mem"), ("字 1", "mem"), ("字 2", "mem"), ("字 3", "mem"), ("再读", "seq"), ("交货", "good")], "多等 10 个"),
            ("提前放行", [("字 0", "mem"), ("字 1", "mem"), ("字 2", "good"), ("字 3", "mem")], "多等 7 个"),
            ("关键字优先", [("字 2", "good"), ("字 3", "mem"), ("字 0", "mem"), ("字 1", "mem")], "多等 5 个")]
    for r, (name, cells, late) in enumerate(rows):
        y = 34 + r * 60
        f.text(x0 + (5 + len(cells)) * w + 10, y + 19, late, 12.5, "t-data", weight=700, anchor="start")
        f.text(x0 - 12, y + 19, name, 13.5, "f-ink", weight=700, anchor="end")
        for i, (label, role) in enumerate(head + cells):
            x = x0 + i * w
            if role is None:
                f.rect(x + 2, y, w - 4, 38, "f-paper", 4)
                f.text(x + w / 2, y + 19, label, 12, "f-dim")
            elif role == "good":
                f.box(x + 2, y, w - 4, 38, label, role="data", rx=4, size=12.5, weight=700)
            else:
                f.box(x + 2, y, w - 4, 38, label, role=role, rx=4, size=12, weight=500)
    return f


@fig("cache1_core")
def core():
    f = Fig(840, 268)
    stages = [("F1", "选地址"), ("F2", "比较 tag"), ("队列", "4 个字"), ("D", "译码"), ("X", "算地址"), ("M", "比较 tag"), ("W", "写回")]
    w, gap, x0, y = 88, 26, 26, 30
    box = {}
    for i, (name, note) in enumerate(stages):
        role = "mem" if name in ("F2", "M") else "io"
        box[name] = f.box(x0 + i * (w + gap), y, w, 52, name, note, role=role, size=14)
        if i:
            f.wire((x0 + i * (w + gap) - gap, y + 26), "h", x0 + i * (w + gap), role="data")
    ic = f.box(26, 136, 202, 52, "I-cache", "4 KB，2 路，每行 16 字节", role="mem", size=14)
    dc = f.box(482, 136, 202, 52, "D-cache", "4 KB，2 路，每行 16 字节", role="mem", size=14)
    m = f.box(26, 226, 788, 32, "总线那头的内存：latency 1、10 或 30 个周期", role="io", size=13)
    f.wire((box["F1"].cx, y + 52), "v", ic.y, role="comb")
    f.text(box["F1"].cx + 8, 108, "index", 11.5, "t-comb", weight=650, anchor="start")
    f.wire((box["F2"].cx, ic.y), "v", y + 52, role="ctl")
    f.text(box["F2"].cx + 8, 108, "tag、数据", 11.5, "t-ctl", weight=650, anchor="start")
    f.wire((box["X"].cx, y + 52), "v", dc.y, role="comb")
    f.text(box["X"].cx + 8, 108, "index", 11.5, "t-comb", weight=650, anchor="start")
    f.wire((box["M"].cx, dc.y), "v", y + 52, role="ctl")
    f.text(box["M"].cx + 8, 108, "tag、数据", 11.5, "t-ctl", weight=650, anchor="start")
    f.wire((127, m.y), "v", ic.y2, role="mem", bus=True)
    f.text(140, 207, "一次一行", 11.5, "t-mem", weight=650, anchor="start")
    f.wire((583, m.y), "v", dc.y2, role="mem", bus=True)
    f.text(596, 207, "一次一行", 11.5, "t-mem", weight=650, anchor="start")
    return f
