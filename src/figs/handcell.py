"""“自己画一个单元”的手绘图。带数字的图和真的版图由 src/gens/handcell.py 从运行结果画。"""
from figlib import Fig
from reg import fig


@fig("handcell_way")
def way():
    """从一行字到一整块电路，每一步由谁来判。"""
    f = Fig(860, 250)
    steps = [("棍棒图", "一行字", "ctl"), ("版图", "摆好，再布线", "comb"), ("延迟表", "ngspice 量", "mem"), ("交给工具", ".lib .lef .gds", "data"), ("整块电路", "布局布线", "seq")]
    w, gap, y = 136, 38, 44
    for k, (a, b, role) in enumerate(steps):
        x = 14 + k * (w + gap)
        f.box(x, y, w, 58, a, b, role=role)
        if k:
            f.wire((x - gap, y + 29), "h", x - 3, role="io")
    checks = [(0, "开关模型：\n是想要的功能吗"), (1, "DRC、LVS、\n和邻居挨着"), (2, "先量库里的单元；\n工艺角、失配"), (3, "静态时序和仿真，\n两边对得上"), (4, "证明、仿真、\n签核")]
    f.text(14, 18, "每一步都有自己的检查，后面的检查替不了前面的", 13.5, "f-ink", weight=650, anchor="start")
    for k, s in checks:
        x = 14 + k * (w + gap) + w / 2
        f.wire((x, y + 58), "v", 150, role="hot", arrow=False, dash=True)
        f.note(x, 176, s, role="hot", w=148)
    f.text(430, 232, "上面一行是做，下面一行是查", 12, "f-ink2")
    return f


@fig("handcell_bit")
def bit():
    """一个字的一位：存储、写入、一个读口。"""
    f = Fig(860, 322)
    f.text(14, 18, "写：D、DN 一对相反的数据线，各经过一只 N 管", 13, "f-ink", weight=650, anchor="start")
    f.text(520, 18, "读：存储节点只接栅极", 13, "f-ink", weight=650, anchor="start")
    # 存储：两个反相器咬成环
    a = f.gate("not", 214, 96, 1.25, role="mem")
    f.raw('<path d="M272,188 L214,209 L272,230 Z" class="f-mem" stroke-width="1.5" stroke-linejoin="round"/><circle cx="208" cy="209" r="4.5" class="f-mem" stroke-width="1.5"/>')
    left, right = 172, 316
    f.wire((left, 160), "v", a["a"][1], "h", a["a"][0], arrow=False, role="mem", radius=0)
    f.wire(a["o"], "h", right, "v", 209, "h", 272, arrow=False, role="mem", radius=0)
    f.wire((203, 209), "h", left, "v", 160, arrow=False, role="mem", radius=0)
    f.text(left + 14, 142, "m", 14, "t-mem", weight=700, mono=True)
    f.text(right - 14, 142, "q", 14, "t-mem", weight=700, mono=True)
    # 写入管：横放
    for x0, x1, name, node in ((40, left, "D", "l"), (448, right, "DN", "r")):
        mid = (x0 + x1) / 2
        s = 1 if x1 > x0 else -1
        f.raw(f'<path d="M{x0},160 H{mid - 14 * s} V150 H{mid + 14 * s} V160 H{x1}" class="b-none s-comb" stroke-width="1.9"/><path d="M{mid - 14},144 H{mid + 14}" class="b-none s-comb" stroke-width="2.4"/>')
        f.wire((mid, 144), "v", 52, arrow=False, role="hot")
        f.text(x0 - 6 * s, 178, name, 14, "t-data", weight=700, mono=True, anchor="start" if s > 0 else "end")
        f.dot(x1, 160, "mem")
    f.wire((106, 52), "h", 382, arrow=False, role="hot")
    f.text(244, 40, "W：这个字的写脉冲", 12.5, "t-hot", weight=650)
    # 读口：三态反相器
    f.wire((right, 209), "v", 270, "h", 552, arrow=False, role="mem", dash=True)
    x = 640
    p1, p2, n1, n2 = f.fet("p", x, 80, 0.9), f.fet("p", x, 127, 0.9), f.fet("n", x, 192, 0.9), f.fet("n", x, 239, 0.9)
    f.raw(f'<path d="M{x - 14},56 H{x + 14} M{x - 14},263 H{x + 14}" class="b-none s-io" stroke-width="2.2"/>')
    f.text(x + 22, 56, "电源", 11.5, "f-ink2", anchor="start")
    f.text(x + 22, 263, "地", 11.5, "f-ink2", anchor="start")
    f.wire((552, 270), "v", 80, "h", p1["g"][0], arrow=False, role="mem", dash=True)
    f.wire((552, 239), "h", n2["g"][0], arrow=False, role="mem", dash=True)
    f.dot(552, 239, "mem")
    f.text(p2["g"][0] - 6, 127, "RBN", 12.5, "t-ctl", weight=700, mono=True, anchor="end")
    f.text(n1["g"][0] - 6, 192, "RB", 12.5, "t-ctl", weight=700, mono=True, anchor="end")
    f.wire((x, 150), "v", 169, arrow=False, role="comb")
    f.wire((x, 160), "h", 760, role="data")
    f.dot(x, 160, "comb")
    f.text(768, 160, "位线 ZB", 13, "t-data", weight=650, anchor="start")
    f.text(768, 178, "八个字合用", 11.5, "f-ink2", anchor="start")
    f.text(430, 308, "另一个读口一模一样，栅极接在 m 上。一个字一位 14 只管子：存储 4，写 2，两个读口各 4。", 12.5, "f-ink2")
    return f


@fig("handcell_columns")
def columns():
    """一个字的栅极排成八列，左右对称。"""
    f = Fig(860, 236)
    cols = [("RBN", "RB", "ctl"), ("q", "q", "mem"), ("q", "q", "mem"), (None, "W", "hot"), (None, "W", "hot"), ("m", "m", "mem"), ("m", "m", "mem"), ("RAN", "RA", "ctl")]
    x0, dx = 128, 84
    f.text(14, 72, "P 管", 13, "f-ink", weight=650, anchor="start")
    f.text(14, 162, "N 管", 13, "f-ink", weight=650, anchor="start")
    f.rect(x0 - 44, 54, 4 * dx - 88, 36, "f-gold", 4)
    f.rect(x0 + 5 * dx - 40, 54, 3 * dx - 4, 36, "f-gold", 4)
    f.rect(x0 - 44, 146, 4 * dx + 2, 32, "f-seq", 4)
    f.rect(x0 + 4 * dx - 40, 146, 4 * dx, 32, "f-seq", 4)
    for k, (p, n, role) in enumerate(cols):
        x = x0 + k * dx
        if p == n:
            f.rect(x - 7, 42, 14, 148, f"b-{role}", 3, 'opacity=".72"')
            f.text(x, 206, n, 13, f"t-{role}", weight=700, mono=True)
        else:
            if p:
                f.rect(x - 7, 42, 14, 60, f"b-{role}", 3, 'opacity=".72"')
                f.text(x, 30, p, 13, f"t-{role}", weight=700, mono=True)
            f.rect(x - 7, 134, 14, 56, f"b-{role}", 3, 'opacity=".72"')
            f.text(x, 206, n, 13, f"t-{role}", weight=700, mono=True)
    f.text(x0 + 3.5 * dx, 72, "空出来的 P 区：\n给 m、q 两根线交叉", 12, "f-ink2", lh=1.4)
    for x, s in ((x0 - 0.5 * dx + 2, "ZB"), (x0 + 7.5 * dx - 2, "ZA")):
        f.text(x, 118, s, 13, "t-data", weight=700, mono=True)
    f.text(x0 + 3.5 * dx + 2, 118, "D ‖ DN", 13, "t-data", weight=700, mono=True)
    f.text(430, 228, "两头的位线接触和左右邻居合用；W 只要正的一相", 12.5, "f-ink2")
    return f


@fig("handcell_polarity")
def polarity():
    """输出反相的全加器怎样串起来。"""
    f = Fig(860, 214)
    y, w = 74, 104
    for k in range(4):
        x = 110 + k * 178
        odd = k % 2
        f.box(x, y, w, 62, f"第 {k} 位", "收反的，吐正的" if odd else "收正的，吐反的", role="seq" if odd else "comb")
        for j, n in enumerate("ab"):
            xi = x + 32 + 40 * j
            f.wire((xi, 26), "v", y - 2 if not odd else 42, role="data", arrow=not odd)
            if odd:
                f.raw(f'<path d="M{xi - 7},42 h14 l-7,13 Z" class="f-hot" stroke-width="1.4"/><circle cx="{xi}" cy="58" r="3" class="f-hot" stroke-width="1.4"/>')
                f.wire((xi, 61), "v", y - 2, role="data")
            f.text(xi, 16, f"{n}{k}", 12.5, "f-ink", mono=True, weight=650)
        xs = x + w / 2
        f.wire((xs, y + 62), "v", 158 if not odd else 184, role="mem", arrow=bool(odd))
        if not odd:
            f.raw(f'<path d="M{xs - 7},158 h14 l-7,13 Z" class="f-hot" stroke-width="1.4"/><circle cx="{xs}" cy="174" r="3" class="f-hot" stroke-width="1.4"/>')
            f.wire((xs, 177), "v", 188, role="mem")
        f.text(xs, 200, f"s{k}", 12.5, "f-ink", mono=True, weight=650)
        if k:
            f.text(x - 38, y + 18, "正" if not odd else "反", 13, "t-hot" if odd else "t-comb", weight=700)
        f.wire((x - 74 if k else 40, y + 31), "h", x - 3, role="ctl")
    f.wire((110 + 3 * 178 + w, y + 31), "h", 110 + 4 * 178 - 14, role="ctl")
    f.text(28, y + 31, "ci", 12.5, "f-ink", mono=True, weight=650)
    f.text(826, y + 31, "c4", 12.5, "f-ink", mono=True, weight=650)
    return f


@fig("handcell_array")
def array():
    """寄存器堆的平面：一位一行。"""
    f = Fig(860, 292)
    x0, y0, H = 92, 62, 144
    parts = [("延迟、驱动", 74, "data"), ("bank 0", 124, "mem"), ("二选一", 52, "ctl"), ("bank 1", 124, "mem"), ("出口", 60, "seq"), ("bank 2", 124, "mem"), ("二选一", 52, "ctl"), ("bank 3", 124, "mem")]
    W = sum(w for _, w, _ in parts)
    f.box(x0, y0, W, H, "", role="io", rx=3)
    x, at = x0, []
    for n, w, role in parts:
        for r in range(6):
            f.rect(x + 2, y0 + 3 + r * 23.3, w - 4, 21, f"f-{role}", 2)
        at.append((x, w))
        f.text(x + w / 2, y0 - 12, n, 12.5, f"t-{role}", weight=650)
        x += w
    f.text(x0 - 10, y0 + 14, "第 31 位", 12, "f-ink2", anchor="end")
    f.text(x0 - 10, y0 + H - 14, "第 0 位", 12, "f-ink2", anchor="end")
    f.box(x0, y0 + H + 6, W, 30, "地址译码，32 行合用的选择线和写脉冲的驱动", role="seq", rx=3, size=12.5)
    for k in (1, 3, 5, 7):
        for q in (0.3, 0.7):
            f.wire((at[k][0] + at[k][1] * q, y0 + H + 6), "v", y0 + 5, role="hot")
    y = y0 + 3 + 2 * 23.3 + 10.5                                                        # 一行里的位线：从 bank 里走到旁边的二选一
    for a, b in ((at[1][0] + 10, at[2][0] + 8), (at[3][0] + 114, at[2][0] + 44), (at[5][0] + 10, at[6][0] + 8), (at[7][0] + 114, at[6][0] + 44)):
        f.wire((a, y), "h", b, role="data")
    f.text(430, 20, "蓝绿色箭头是一行里的位线，每根只有八个字长；红色箭头是选择线和写脉冲", 12.5, "f-ink2")
    f.text(430, 276, "选择线、写脉冲竖着走，一根管 32 行；数据线和位线横着走。每个 bank 八个字，两个单元。", 12.5, "f-ink2")
    return f
