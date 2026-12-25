"""《分支预测》一章的手绘图。位数、表的大小都和 cpu/sys/rtl/bpred.sv 的默认参数一致。"""
from figlib import Fig
from reg import fig


@fig("bpred_where")
def where():
    f = Fig(840, 292)
    names = [("F1", "下一个地址", "seq"), ("F2", "字到手", "seq"), ("队列", "", "io"), ("D", "译码", "comb"), ("X", "算", "comb"), ("M", "真相大白", "hot")]
    x, boxes = 20, []
    for name, sub, role in names:
        w = 92 if name == "队列" else 118
        boxes.append(f.box(x, 104, w, 54, name, sub, role=role, size=15))
        x += w + 22
    for a, b in zip(boxes, boxes[1:]):
        f.wire(a.r, "h", b.x)
    p = f.box(20, 214, 258, 54, "预测器", "一周期查表：跳不跳，跳到哪里", role="mem", size=15)
    f.wire((60, 158), "v", 214, role="mem")
    f.wire((218, 214), "v", 184, "h", 100, "v", 158, role="mem", width=2)
    f.text(292, 196, "猜对：下一个周期就从新地址取，0 个空档", 12, "t-mem", anchor="start", weight=650)
    d, m = boxes[3], boxes[5]
    f.wire(d.t, "v", 74, "h", 92, "v", 104, role="ctl", dash=True)
    f.text(300, 62, "静态预测：看见指令才猜，空 1 个周期", 12, "t-ctl", weight=650)
    f.wire(m.t, "v", 30, "h", 60, "v", 104, role="hot", width=2)
    f.text(420, 18, "猜错：从 M 段改向，空 3 个周期", 12.5, "t-hot", weight=700)
    f.wire(m.b, "v", 241, "h", p.x2, role="hot")
    f.text(560, 258, "告诉预测器真正去了哪里：更新表；猜错了，还要恢复现场", 12, "f-ink2")
    return f


@fig("bpred_fsm")
def fsm():
    f = Fig(840, 250)
    f.rect(70, 20, 340, 190, "f-io", 16, 'opacity=".55"')
    f.rect(430, 20, 340, 190, "f-mem", 16, 'opacity=".55"')
    f.text(86, 38, "猜不跳", 13.5, "f-ink2", anchor="start", weight=700)
    f.text(754, 38, "猜跳", 13.5, "t-mem", anchor="end", weight=700)
    s = [f.state(x, 118, str(k), "", r=28, role=("io", "io", "mem", "mem")[k], start=False) for k, x in enumerate((150, 330, 510, 690))]
    for a, b in zip(s, s[1:]):
        f.arc(a, b, "T", bend=0.3, role="seq", size=13)
        f.arc(b, a, "N", bend=0.3, role="io", size=13)
    f.loop(s[0], "N", at="l", role="io", size=13)
    f.loop(s[3], "T", at="r", role="seq", size=13)
    f.text(420, 232, "从 3 到“猜不跳”，要连着错两次。循环出去那一次只让它从 3 退到 2，下次进来还是猜跳", 13, "f-ink", weight=600)
    return f


@fig("bpred_btb")
def btb():
    f = Fig(840, 372)
    f.text(20, 14, "F1 的 pc", 13, "f-ink", anchor="start", weight=700)
    b = f.bits(100, 30, [(31, 10, "tag：22 位", "gold"), (9, 2, "第几项：8 位", "data"), (1, 0, "00", "io")], bit_w=22.5, h=34)
    top, rh = 124, 30
    rows = [["有效", "tag", "类别", "目标"], ["0", "", "", ""], ["1", "0x200000", "分支", "0x80000124"], ["1", "0x200000", "返回", "（用返回地址栈）"], ["…", "", "", ""]]
    f.grid(100, top, rows, [48, 104, 60, 152], rh=rh, mono=True, size=12)
    f.text(282, 108, "BTB：256 项，记着哪里有会跳的指令、跳到哪里", 13, "t-data", weight=700)
    y = top + 2.5 * rh
    f.wire((b[1].cx, 64), "v", 88, "h", 62, "v", y, "h", 98, role="data")
    f.rect(100, top + 2 * rh, 364, rh, "b-none s-hot", 0, 'stroke-width="2.2"')
    eq = f.adder(212, 312, r=16, sym="=", role="gold")
    f.wire((200, top + 5 * rh), "v", 296, role="gold", arrow=True)
    f.wire((b[0].x + 24, 64), "v", 78, "h", 38, "v", 312, "h", 195, role="gold")
    f.text(236, 330, "一样才算数", 12, "t-gold", anchor="start", weight=650)
    # 右边：计数器
    f.text(590, 108, "计数器：1024 项，用 10 位地址查", 13, "t-mem", anchor="start", weight=700)
    f.grid(604, top, [["两位计数器"], ["1"], ["3"], ["0"], ["…"]], [120], rh=rh, mono=True, size=12)
    f.rect(604, top + 2 * rh, 120, rh, "b-none s-hot", 0, 'stroke-width="2.2"')
    f.wire((b[1].x + 40, 64), "v", 78, "h", 576, "v", y, "h", 602, role="data")
    # 汇合
    g = f.box(480, 292, 210, 44, "命中，而且该跳？", role="ctl", size=13.5)
    f.wire((228, 312), "h", 480, role="gold")
    f.wire((664, top + 5 * rh), "v", 292, role="mem")
    f.wire(g.r, "h", 716, role="ctl")
    f.text(722, 302, "是：去目标", 12.5, "t-hot", anchor="start", weight=700)
    f.text(722, 324, "否：pc + 4", 12.5, "f-ink2", anchor="start", weight=700)
    f.text(420, 358, "BTB 里没有的，就当它不是转移指令：预测器从来不看指令本身，那时指令还没取回来", 12.5, "f-ink2")
    return f


@fig("bpred_gshare")
def gshare():
    f = Fig(840, 268)
    f.text(20, 16, "同一条分支，两次来到这里，前面几次的去向不同", 13, "f-ink", anchor="start", weight=700)
    f.text(702, 40, "计数器", 12.5, "t-mem", weight=700)
    f.grid(646, 52, [["0"], ["3"], ["…"], ["1"], ["0"], ["…"]], [112], rh=32, head=False, mono=True)
    for y, hist, slot, say, role in ((60, "TNTTNTTN", 1, "猜跳", "mem"), (168, "TTNTTNTT", 4, "猜不跳", "io")):
        f.box(20, y, 150, 36, "地址（一样）", role="data", size=13)
        f.cells(200, y + 4, [(c, "seq" if c == "T" else "io") for c in hist], cw=26, h=28, size=12.5)
        f.text(304, y + 48, "最近 8 次分支的去向", 12, "f-ink2")
        x = f.gate("xor", 470, y + 1)
        f.wire((170, y + 18), "h", 184, "v", y - 10, "h", 446, "v", y + 9, "h", 474, role="data")
        f.wire((408, y + 18), "h", 440, "v", y + 27, "h", 474, role="seq")
        ry = 52 + 32 * slot + 16
        f.wire(x["o"], "h", 580, "v", ry, "h", 644, role="ctl")
        f.text(768, ry, say, 13, f"t-{role}" if role == "mem" else "f-ink2", anchor="start", weight=700)
    f.text(420, 254, "地址 xor 历史当下标：前文不同，用的就是不同的计数器，各记各的", 12.5, "f-ink", weight=600)
    return f


@fig("bpred_repair")
def repair():
    f = Fig(840, 300)
    f.text(20, 14, "历史（最右边是最新的一次）", 13, "f-ink", anchor="start", weight=700)
    rows = [("第 1 条分支 猜 T", "NTNT", "T", "对", "io"), ("第 2 条分支 猜 N", "TNTT", "N", "错，其实是 T", "hot"), ("错路上的分支 猜 T", "NTTN", "T", "根本不该执行", "dim"), ("错路上的分支 猜 T", "TTNT", "T", "根本不该执行", "dim")]
    f.text(360, 42, "猜的时候，历史是", 12, "f-ink2", weight=650)
    f.text(560, 42, "猜了就记上", 12, "f-ink2", weight=650)
    for i, (name, hist, g, say, role) in enumerate(rows):
        y = 60 + i * 38
        f.text(20, y + 14, name, 13, "f-ink" if role != "dim" else "f-dim", anchor="start", weight=650)
        f.cells(300, y, [(c, "seq" if c == "T" else "io") for c in hist], cw=30, h=28)
        f.wire((424, y + 14), "h", 536)
        f.cells(540, y, [(g, "hot" if role == "hot" else "mem")], cw=36, h=28)
        f.text(600, y + 14, say, 12.5, "t-hot" if role == "hot" else "f-ink2", anchor="start", weight=650)
    f.rect(296, 94, 128, 36, "b-none s-hot", 7, 'stroke-width="2.4"')
    f.text(262, 176, "跟着指令走到 M", 12, "t-hot", anchor="end", weight=700)
    f.wire((296, 112), "h", 272, "v", 238, "h", 536, role="hot", width=2)
    f.text(262, 238, "第 2 条走到 M 段，发现猜错", 13, "t-hot", anchor="end", weight=700)
    f.cells(540, 224, [(c, "seq" if c == "T" else "io") for c in "NTT"] + [("T", "mem")], cw=30, h=28)
    f.text(670, 238, "旧值左移，补上真的 T", 12.5, "f-ink", anchor="start", weight=650)
    f.text(420, 284, "后面两条记上的东西一起消失。不恢复的话，它们会一直留在历史里，把后面的下标全部带歪", 12.5, "f-ink2")
    return f


@fig("bpred_tage")
def tage():
    f = Fig(840, 312)
    f.group(12, 22, 400, 278, "TAGE：历史有长有短，听最长的那个", role="mem", size=13)
    for i, (n, say, hit) in enumerate((("0", "只看地址", True), ("4", "最近 4 次", True), ("16", "最近 16 次", True), ("64", "最近 64 次", False))):
        y = 54 + i * 50
        f.box(34, y, 150, 36, say, role="data", size=13)
        f.wire((184, y + 18), "h", 214)
        f.box(214, y, 74, 36, "表", role="mem" if hit else "io", size=13)
        f.text(302, y + 18, "对上了" if i in (1, 2) else "兜底" if i == 0 else "没有对上", 12.5, "t-mem" if hit else "f-dim", anchor="start", weight=650)
    f.rect(210, 150, 82, 44, "b-none s-hot", 7, 'stroke-width="2.4"')
    f.text(212, 268, "对上的里面历史最长的一张说了算", 12.5, "t-hot", weight=700)
    f.group(428, 22, 400, 278, "感知机：给每一位历史一个权重", role="ctl", size=13)
    hist, w = "TNTN", (-3, 7, -2, 5, -6)                      # 第一个权重配的是常数 1：这条分支自己的偏心
    f.text(446, 72, "历史", 12.5, "f-ink2", anchor="start", weight=650)
    f.text(446, 132, "权重", 12.5, "f-ink2", anchor="start", weight=650)
    f.cells(500, 56, [("1", "gold")] + [("+1" if c == "T" else "−1", "seq" if c == "T" else "io") for c in hist], cw=48, h=32, gap=12)
    f.cells(500, 116, [(f"{v:+d}".replace("-", "−") if v else "0", "ctl") for v in w], cw=48, h=32, gap=12)
    for i in range(5):
        cx = 524 + i * 60
        f.wire((cx, 88), "v", 116, arrow=False)
        f.wire((cx, 148), "v", 188, role="ctl")
    s = f.box(500, 188, 288, 38, "乘起来，全加在一起", role="ctl", size=13.5)
    f.wire(s.b, "v", 250, role="ctl")
    total = w[0] + sum((1 if c == "T" else -1) * v for c, v in zip(hist, w[1:]))
    f.text(644, 268, f"−3 + 7 + 2 + 5 + 6 = {total}，不是负数：猜跳", 13, "t-hot", weight=700)
    return f
