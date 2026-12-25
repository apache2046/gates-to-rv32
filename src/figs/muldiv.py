"""《乘、除与小数》（muldiv）的手绘图。"""
from figlib import Fig
from reg import fig


# ───────────────────────── 乘法 ─────────────────────────
@fig("muldiv_rows")
def rows():
    """13 × 11 的竖式：四行部分积。"""
    f = Fig(840, 330)
    a, b, n = 13, 11, 4
    cw, h, x0 = 44, 30, 250                                     # 8 列，最右一列是第 0 位
    X = lambda bit: x0 + (7 - bit) * cw                         # noqa: E731

    def put(y, value, bits, shift=0, role="data"):
        for k in range(bits):
            v = value >> k & 1
            f.cells(X(k + shift), y, [(str(v), role if v else "io")], cw=cw, h=h, size=15)

    f.text(X(7) - 20, 35, "a = 13", 13.5, "f-ink", anchor="end", weight=700)
    f.text(X(7) - 20, 71, "× b = 11", 13.5, "f-ink", anchor="end", weight=700)
    put(20, a, n)
    put(56, b, n, role="ctl")
    f.line(X(7) - 6, 98, X(0) + cw + 6, 98, role="ink", width=1.4)
    total = 0
    for i in range(n):
        y, on = 110 + i * 38, b >> i & 1
        row = a if on else 0
        put(y, row, n, i)
        for k in range(i):
            f.text(X(k) + cw / 2, y + h / 2, "0", 13, "f-dim", mono=True)
        f.text(X(7) - 20, y + h / 2, f"b[{i}] = {on}", 13, "t-ctl" if on else "f-dim", anchor="end", mono=True, weight=700)
        f.text(X(0) + cw + 26, y + h / 2, f"13 × {on} × {1 << i} = {row << i}", 13, "f-ink2", anchor="start", mono=False)
        total += row << i
    assert total == a * b == 143
    f.line(X(7) - 6, 268, X(0) + cw + 6, 268, role="ink", width=1.4)
    put(280, total, 8, role="mem")
    f.text(X(7) - 20, 295, "加起来", 13.5, "f-ink", anchor="end", weight=700)
    f.text(X(0) + cw + 26, 295, "143", 14, "t-mem", anchor="start", weight=700)
    return f


def wallace(n: int = 8) -> list:
    """按行压：每三行一组，凑不满三行的直接下去（csa_tree.sv 就是这样做的）。
    返回每一层的 (点, 圈, 全加器数, 半加器数, 行数)；点是 (列, 行, 角色)，圈是 (列, 首行, 末行, 角色)。"""
    rows, out = [set(range(i, i + n)) for i in range(n)], []
    while len(rows) > 2:
        dots_, rings, nxt, fa, ha = [], [], [], 0, 0
        whole = len(rows) // 3 * 3
        for g in range(0, whole, 3):
            total, carry = set(), set()
            for col in range(2 * n):
                have = [g + k for k in range(3) if col in rows[g + k]]
                role = {3: "comb", 2: "gold"}.get(len(have), "io")
                dots_ += [(col, y, role) for y in have]
                if have:
                    total.add(col)
                if len(have) > 1:
                    carry.add(col + 1)
                    rings.append((col, have[0], have[-1], role))
                fa, ha = fa + (len(have) == 3), ha + (len(have) == 2)
            nxt += [total, carry]
        dots_ += [(col, y, "io") for y in range(whole, len(rows)) for col in rows[y]]
        out.append((dots_, rings, fa, ha, len(rows)))
        rows = nxt + rows[whole:]
    out.append(([(col, y, "io") for y, r in enumerate(rows) for col in r], [], 0, 0, 2))
    return out


def dadda(n: int = 8) -> list:
    """按列压：每一层只压到目标高度（2, 3, 4, 6, 9 …）为止。返回值和 wallace 一样。"""
    h, goals, out = [min(i + 1, n, 2 * n - 1 - i) for i in range(2 * n - 1)] + [0], [2], []
    while goals[-1] * 3 // 2 < n:
        goals.append(goals[-1] * 3 // 2)
    while goals:
        goal, dots_, rings, nxt, fa, ha = goals.pop(), [], [], [0] * (2 * n + 1), 0, 0
        for col, bits in enumerate(h):
            more = max(0, bits + nxt[col] - goal)
            nfa, nha = more // 2, more % 2
            assert 3 * nfa + 2 * nha <= bits
            dots_ += [(col, k, "comb" if k < 3 * nfa else "gold" if k < 3 * nfa + 2 * nha else "io") for k in range(bits)]
            rings += [(col, 3 * g, 3 * g + 2, "comb") for g in range(nfa)] + [(col, 3 * nfa, 3 * nfa + 1, "gold")] * nha
            nxt[col] += bits - 2 * nfa - nha
            nxt[col + 1] += nfa + nha
            fa, ha = fa + nfa, ha + nha
        out.append((dots_, rings, fa, ha, max(h)))
        h = nxt[:2 * n]
    out.append(([(col, k, "io") for col, bits in enumerate(h) for k in range(bits)], [], 0, 0, max(h)))
    return out


@fig("muldiv_dots")
def dots():
    """8 × 8 的点图：Wallace 和 Dadda 各四层。"""
    f = Fig(840, 356)
    p, gap = 9.5, 14.0                                          # 点距、图与图之间的空
    for row, (st, head, known) in enumerate(((wallace(), "Wallace：三行一组，能压就压", (38, 15)), (dadda(), "Dadda：每一层只压到够用为止", (35, 7)))):
        nf, nh = sum(s[2] for s in st), sum(s[3] for s in st)
        assert (nf, nh) == known and [s[4] for s in st] == [8, 6, 4, 3, 2], (nf, nh, [s[4] for s in st])     # 和文献里的个数核对
        y0 = 20 + row * 168
        f.text(14, y0, head, 14, "f-ink", anchor="start", weight=700)
        f.text(826, y0, f"共 {nf} 个全加器、{nh} 个半加器", 12.5, "f-ink2", anchor="end")
        for s, (pts, rings, _, _, high) in enumerate(st):
            x0, top = 12 + s * (16 * p + gap), y0 + 32
            for col, k, role in pts:
                assert col < 16
                f.dot(x0 + (15 - col) * p + p / 2, top + k * p, role, 2.9)
            for col, k0, k1, role in rings:
                cx = x0 + (15 - col) * p + p / 2
                f.raw(f'<rect x="{cx - 4.3:g}" y="{top + k0 * p - 4.5:g}" width="8.6" height="{(k1 - k0) * p + 9:g}" rx="4.3" class="b-none s-{role}" stroke-width="1"/>')
            f.text(x0 + 8 * p, top + 8 * p + 12, f"{high} 行" if s else "8 行，64 个点", 12, "f-ink2", weight=600)
    f.dot(166, 344, "comb", 3.4)
    f.text(176, 344, "三个点：一个全加器，变成两个点", 12, "f-ink2", anchor="start")
    f.dot(396, 344, "gold", 3.4)
    f.text(406, 344, "两个点：一个半加器", 12, "f-ink2", anchor="start")
    f.dot(546, 344, "io", 3.4)
    f.text(556, 344, "直接到下一层", 12, "f-ink2", anchor="start")
    return f


BOOTH = {"000": 0, "001": 1, "010": 1, "011": 2, "100": -2, "101": -1, "110": -1, "111": 0}


def times(d: int) -> str:
    return "0" if d == 0 else f"{d:+d}a".replace("-", "−").replace("1a", "a")


@fig("muldiv_booth")
def booth():
    """110 = 01101110 的 Booth 编码，右边是编码表。"""
    f = Fig(840, 300)
    b, x0, cw = 110, 40, 44
    bits = f"{b:08b}" + "0"
    cells = f.cells(x0, 66, [(c, "gold" if k == 8 else "ctl" if c == "1" else "io") for k, c in enumerate(bits)], cw=cw, h=34, size=16)
    for k in range(9):
        f.text(cells[k].cx, 54, f"b[{7 - k}]" if k < 8 else "补 0", 10.8, "f-dim", mono=k < 8)
    f.text(x0 + 4.5 * cw, 22, "b = 110（十进制），有 5 个 1，照原来的办法要加 5 行", 13.5, "f-ink", weight=700)
    total = 0
    for i in range(4):
        left = 6 - 2 * i                                        # 这一组最高位在 cells 里的下标
        t = bits[left:left + 3]
        d = BOOTH[t]
        total += d * 4 ** i
        c = cells[left + 1].cx
        y = 116 + (i % 2) * 24
        f.raw(f'<path d="M{cells[left].x + 6:g},{y:g} v7 H{cells[left + 2].x2 - 6:g} v-7" class="b-none s-comb" stroke-width="1.5"/>')
        f.wire((c, y + 7), "v", 184, role="comb", width=1.5)
        f.box(c - 38, 188, 76, 34, times(d), role="io" if d == 0 else "comb", mono=True, size=14)
        f.text(c, 238, f"× {4 ** i}", 12, "f-ink2", mono=False)
    assert total == b
    f.text(x0 + 4.5 * cw, 270, "2 × 64 − 1 × 16 + 0 × 4 − 2 × 1 = 110：四行，其中一行是 0", 13, "f-ink", weight=600)
    keys = list(BOOTH)
    f.grid(530, 22, [["三位", "取几倍", "三位", "取几倍"]] + [[keys[k], times(BOOTH[keys[k]]), keys[k + 4], times(BOOTH[keys[k + 4]])] for k in range(4)],
           [66, 74, 66, 74], rh=34, size=14, mono=True)
    f.text(670, 216, "左边一位的分量是 −2，中间和右边都是 +1", 12.5, "f-ink2")
    f.text(670, 238, "例：三位是 110，就是 −2 + 1 + 0 = −1", 12.5, "f-ink2")
    return f


@fig("muldiv_33")
def ext33():
    """四条乘法指令共用一个 33 × 33 位有符号乘法器。"""
    f = Fig(840, 300)
    f.text(20, 34, "a", 15, "f-ink", mono=True, weight=700, anchor="start")
    f.text(20, 104, "b", 15, "f-ink", mono=True, weight=700, anchor="start")
    for y, n in ((16, "a"), (86, "b")):
        f.box(44, y, 58, 36, "第 32 位", role="gold", size=11.5, rx=4)
        f.box(102, y, 190, 36, f"{n}[31:0]", role="data", mono=True, size=13.5, rx=4)
    m = f.box(356, 22, 150, 94, "33 × 33 位", "有符号乘法器", role="comb", size=15)
    f.wire((292, 34), "h", 356, role="data", bus=True)
    f.wire((292, 104), "h", 356, role="data", bus=True)
    hi = f.box(570, 50, 124, 38, "p[63:32]", role="mem", mono=True, size=13, rx=4)
    lo = f.box(694, 50, 124, 38, "p[31:0]", role="data", mono=True, size=13, rx=4)
    f.wire(m.r, "h", hi.x, role="data", bus=True)
    f.text(hi.cx, 34, "高一半", 12, "f-ink2", weight=600)
    f.text(lo.cx, 34, "低一半", 12, "f-ink2", weight=600)
    f.grid(44, 146, [["指令", "两个数怎么读", "a 的第 32 位", "b 的第 32 位", "取哪一半"],
                     ["mul", "都行，低一半一样", "0", "0", ("低一半", "data")],
                     ["mulh", "有符号 × 有符号", ("a[31]", "gold"), ("b[31]", "gold"), ("高一半", "mem")],
                     ["mulhsu", "有符号 × 无符号", ("a[31]", "gold"), "0", ("高一半", "mem")],
                     ["mulhu", "无符号 × 无符号", "0", "0", ("高一半", "mem")]],
           [110, 200, 154, 154, 156], rh=29, size=13)
    return f


# ───────────────────────── 除法 ─────────────────────────
@fig("muldiv_chain")
def chain():
    """乘法各行同时备好；除法一步等一步。"""
    f = Fig(840, 330)
    f.text(206, 18, "乘法：每一行不用等别人", 14.5, "f-ink", weight=700)
    ys = [52 + 44 * k for k in range(4)]
    for k, y in enumerate(ys):
        b = f.box(30, y, 132, 32, f"第 {k} 行部分积", role="data", size=13)
        f.wire(b.r, "h", 218, role="data")
    tree = f.box(218, 46, 72, 176, "压缩树", role="comb", size=14)
    ad = f.box(322, 112, 56, 44, "+", role="comb", size=18)
    f.wire((tree.x2, 124), "h", ad.x, role="data")
    f.wire((tree.x2, 144), "h", ad.x, role="data")
    f.wire(ad.r, "h", 408, role="data")
    f.text(206, 254, "行数翻倍，树只多两层左右", 13, "f-ink2")
    f.line(424, 34, 424, 300, role="line", width=1.2)
    f.text(634, 18, "除法：每一步都要等上一步的余数", 14.5, "f-ink", weight=700)
    for k in range(4):
        x, y = 446 + 74 * k, 46 + 58 * k
        b = f.box(x, y, 148, 42, f"第 {k + 1} 步：得到 q[{3 - k}]", "减 b，看够不够", role="hot" if k else "comb", size=12.5)
        if k < 3:
            f.wire((b.cx + 37, b.y2), "v", y + 58, role="hot", width=2.2)
            f.text(b.cx + 47, y + 50, "余数", 11, "t-hot", anchor="start", weight=600)
    f.text(634, 300, "位数翻倍，步数翻倍，每一步的减法也更长", 13, "f-ink2")
    return f


def divide(a: int, b: int, n: int = 8, restoring: bool = True):
    """返回每一步之后的余数和商的各位。"""
    r, rs, qs = 0, [0], []
    for i in range(n - 1, -1, -1):
        cur = 2 * r + (a >> i & 1)
        if restoring:
            r = cur - b if cur >= b else cur
            qs.append(int(cur >= b))
        else:
            r = cur + b if r < 0 else cur - b
            qs.append(int(r >= 0))
        rs.append(r)
    return rs, qs


@fig("muldiv_trace")
def trace():
    """200 ÷ 7：恢复与不恢复两条余数曲线，差的总是一个 7。"""
    f = Fig(840, 346)
    a, b = 200, 7
    ra, qa = divide(a, b)
    rb, qb = divide(a, b, restoring=False)
    assert qa == qb and int("".join(map(str, qa)), 2) == a // b and ra[-1] == a % b and rb[-1] + b == a % b
    X = lambda k: 92 + 82 * k                                   # noqa: E731
    Y = lambda v: 150 - 15 * v                                  # noqa: E731
    f.line(X(0) - 10, Y(0), X(8) + 30, Y(0), role="ink", width=1.3)
    f.text(X(0) - 20, Y(0), "0", 12, "f-dim", mono=True)
    for rs, role in ((ra, "data"), (rb, "ctl")):
        pts = " ".join(f"{X(k):g},{Y(v):g}" for k, v in enumerate(rs))
        f.raw(f'<polyline points="{pts}" class="b-none s-{role}" stroke-width="2.2" stroke-linejoin="round"/>')
    for k in range(1, 9):
        if ra[k] != rb[k]:
            assert ra[k] - rb[k] == b
            f.wire((X(k), Y(ra[k]) + 7), "v", Y(rb[k]) - 8, role="gold", dash=True, width=1.4, arrow=False)
        f.dot(X(k), Y(ra[k]), "data", 4.5)
        f.text(X(k), Y(ra[k]) - 15, str(ra[k]), 13, "t-data", mono=True, weight=700)
        if ra[k] != rb[k]:
            f.dot(X(k), Y(rb[k]), "ctl", 4.5)
            f.text(X(k), Y(rb[k]) + 16, str(rb[k]).replace("-", "−"), 13, "t-ctl", mono=True, weight=700)
        f.text(X(k), 306, str(qa[k - 1]), 14, "f-ink", mono=True, weight=700)
        f.text(X(k), 284, f"第 {k} 步", 11.5, "f-dim")
    f.text(X(0) - 4, 306, "商", 13, "f-ink", weight=700)
    f.text(24, 20, "恢复余数：不够减就不减", 13, "t-data", anchor="start", weight=700)
    f.text(224, 20, "不恢复：照减，变成负数", 13, "t-ctl", anchor="start", weight=700)
    f.text(424, 20, "虚线：正好差一个 7", 13, "t-gold", anchor="start", weight=700)
    f.text(420, 332, "商是 1 的那些步，两条线重合；商是 0 的那些步，不恢复的那条欠着一个 7", 12.5, "f-ink2")
    return f


@fig("muldiv_magic")
def magic():
    """x × m ÷ 2^k 比 x ÷ 10 多出来的部分，随 x 增长；到 0.1 就会出错。"""
    f = Fig(840, 318)
    X = lambda x: 78 + x * 2.42                                 # noqa: E731
    Y = lambda e: 262 - e * 1480                                # noqa: E731
    f.line(X(0), Y(0), X(262), Y(0), role="ink", width=1.4, arrow=True)
    f.line(X(0), Y(0), X(0), Y(0.158), role="ink", width=1.4, arrow=True)
    for x in (0, 50, 100, 150, 200, 255):
        f.line(X(x), Y(0), X(x), Y(0) + 5, role="ink", width=1.2)
        f.text(X(x), Y(0) + 17, str(x), 11.5, "f-dim", mono=True)
    f.text(X(262) + 14, Y(0), "x", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.text(X(0), 16, "比真正的 x ÷ 10 多出多少", 12.5, "f-ink2", anchor="start")
    f.wire((X(0), Y(0.1)), "h", X(255), role="hot", dash=True, arrow=False, width=1.5)
    f.text(X(0) - 8, Y(0.1), "0.1", 12, "t-hot", mono=True, anchor="end", weight=700)
    f.text(X(0) - 8, Y(0), "0", 12, "f-dim", mono=True, anchor="end")
    for m, k, role, ly in ((26, 8, "gold", 0), (103, 10, "ctl", 0), (205, 11, "mem", 0)):
        slope = m / 2 ** k - 0.1
        end = min(255, 0.15 / slope)
        f.line(X(0), Y(0), X(end), Y(slope * end), role=role, width=2.4)
        wrong = next((x for x in range(256) if x * m >> k != x // 10), None)
        if wrong is not None:
            assert slope * wrong >= 0.1 > slope * (wrong - 10)
            f.dot(X(wrong), Y(slope * wrong), role, 5)
            f.text(X(wrong) + 10, Y(0.1) + 17, f"{wrong} × {m} >> {k} = {wrong * m >> k}，错了", 12.2, f"t-{role}", anchor="start", weight=650)
        else:
            f.text(X(end) + 8, Y(slope * end), f"× {m} >> {k}", 12.2, f"t-{role}", anchor="start", weight=700)
            f.text(X(150), Y(slope * 150) - 14, "到 255 都没有碰到 0.1", 12.2, f"t-{role}", weight=650)
    f.text(X(97) + 6, Y(0.152), "× 26 >> 8", 12.2, "t-gold", anchor="start", weight=700)
    f.text(X(255) + 8, Y(0.1494), "× 103 >> 10", 12.2, "t-ctl", anchor="start", weight=700)
    f.text(420, 306, "误差随 x 成比例增长。过了 0.1 之后，第一个个位是 9 的 x 就会算错", 12.5, "f-ink2")
    return f


# ───────────────────────── 定点数 ─────────────────────────
@fig("muldiv_q")
def qformat():
    """Q8.8 每一位的分量；两个 Q8.8 的积有 32 位，取中间 16 位。"""
    f = Fig(840, 316)
    cw, x0 = 46, 52
    n = 0x0340
    names = [str(2 ** k) for k in range(7, -1, -1)] + ["½", "¼", "⅛"] + [f"1/{2 ** k}" for k in range(4, 9)]
    cells = f.cells(x0, 40, [(str(n >> k & 1), "data" if n >> k & 1 else "io") for k in range(15, -1, -1)], cw=cw, h=34, size=15)
    for c, s in zip(cells, names):
        f.text(c.cx, 28, s, 11.5, "f-dim", mono=True)
    f.dot(cells[7].x2, 80, "hot", 5)
    f.text(cells[7].x2, 98, "小数点在这里，电路里并没有这个点", 12.5, "t-hot", weight=650)
    f.text(cells[7].x2, 122, "2 + 1 + ¼ = 3.25。当整数读是 832，832 ÷ 256 = 3.25", 13, "f-ink2")
    y = 188
    f.text(x0, 160, "两个 Q8.8 相乘，积有 16 位小数：", 13, "f-ink", anchor="start", weight=700)
    parts = [("full[31:24]", "hot", "整数部分装不下的"), ("full[23:16]", "data", "整数部分"), ("full[15:8]", "data", "小数部分"), ("full[7:0]", "io", "丢掉的小数")]
    bw = 184
    for k, (name, role, note) in enumerate(parts):
        b = f.box(x0 + k * bw, y, bw, 36, name, role=role, mono=True, size=13, rx=4)
        f.text(b.cx, y + 52, note, 12.5, f"t-{role}" if role != "io" else "f-ink2", weight=600)
    f.dot(x0 + 2 * bw, y + 18, "hot", 5)
    f.raw(f'<rect x="{x0 + 3 * bw + 3:g}" y="{y + 3:g}" width="16" height="30" rx="3" class="f-gold" stroke-width="1.2"/>')
    f.brace(x0 + bw + 4, x0 + 3 * bw - 4, y + 72, "留下这 16 位，又是 Q8.8", up=False, role="data", size=13)
    f.text(x0 + 3 * bw + 10, y + 80, "最高的这一位是半格", 12, "t-gold", anchor="start", weight=600)
    f.text(x0 + 3 * bw + 10, y + 98, "舍入就看它和它后面的", 12, "f-ink2", anchor="start")
    return f


@fig("muldiv_round")
def rounding():
    """丢掉两位小数，三种舍入把每个数送到哪里。"""
    f = Fig(840, 236)
    ways = (("截断", "hot", lambda v: int(v // 1), "平均偏小 0.375 格"),
            ("四舍五入", "gold", lambda v: int((v + 0.5) // 1), "平均偏大 0.125 格"),
            ("向偶舍入", "mem", lambda v: round(v), "平均不偏"))
    vals = [2 + k / 4 for k in range(8)]
    for p, (name, role, fn, note) in enumerate(ways):
        x0 = 22 + p * 276
        X = lambda v: x0 + 14 + (v - 2) * 108                   # noqa: E731, B023
        f.text(x0 + 122, 18, name, 14.5, "f-ink", weight=700)
        f.line(X(2) - 12, 62, X(4) + 14, 62, role="ink", width=1.3)
        f.line(X(2) - 12, 158, X(4) + 14, 158, role="ink", width=1.3)
        errs = []
        for v in vals:
            t, tie = fn(v), v % 1 == 0.5
            errs.append(t - v)
            f.line(X(v), 66, X(t), 153, role="ctl" if tie else "io", width=2.4 if tie else 1.3, arrow=True)
            f.dot(X(v), 62, "ctl" if tie else "ink", 4 if tie else 3)
            if v % 0.5 == 0:
                f.text(X(v), 44, f"{v:g}", 11.5, "t-ctl" if tie else "f-ink2", mono=True, weight=700 if tie else None)
        for v in (2, 3, 4):
            f.dot(X(v), 158, role, 5)
            f.text(X(v), 178, str(v), 13, "f-ink", mono=True, weight=700)
        mean = sum(errs) / len(errs)
        assert abs(mean - {"截断": -0.375, "四舍五入": 0.125, "向偶舍入": 0}[name]) < 1e-9
        f.text(x0 + 122, 202, note, 13, f"t-{role}", weight=650)
    f.text(420, 226, "紫色是“正好一半”的两个数：四舍五入把它们都往上送，向偶舍入一个往下、一个往上，正好抵消", 12.5, "f-ink2")
    return f


# ───────────────────────── 浮点数 ─────────────────────────
@fig("muldiv_fields")
def fields():
    """fp32、fp16、bf16 的位段，按比例画。"""
    f = Fig(840, 262)
    bw, x0 = 19.6, 92
    for y, name, total, e, m, note in ((34, "fp32", 32, 8, 23, ""),
                                       (112, "fp16", 16, 5, 10, "最大 65504，大约 3 位十进制有效数字"),
                                       (190, "bf16", 16, 8, 7, "范围和 fp32 一样大，只有 2 – 3 位有效数字")):
        f.text(x0 - 18, y + 20, name, 15, "f-ink", anchor="end", mono=True, weight=700)
        f.bits(x0, y, [(total - 1, total - 1, "s", "hot"), (total - 2, m, f"阶码 {e} 位", "ctl"), (m - 1, 0, f"尾数 {m} 位", "data")], total=total, bit_w=bw, h=40, size=13.5)
        if note:
            f.text(x0 + total * bw + 18, y + 20, note, 12.5, "f-ink2", anchor="start")
    f.text(x0 + 16 * bw, 246, "s 是符号位：0 正，1 负", 12, "f-ink2")
    return f


def toy(e: int, m: int) -> float:
    """6 位小浮点数（1 位符号、3 位阶码、2 位尾数，偏移 3）的值。"""
    return m / 4 * 2 ** -2 if e == 0 else (1 + m / 4) * 2 ** (e - 3)


@fig("muldiv_line")
def number_line():
    """6 位小浮点数的全部正数，画在数轴上。"""
    f = Fig(840, 288)
    vals = [(toy(e, m), e) for e in range(7) for m in range(4)]
    X = lambda v: 40 + v * 53.6                                 # noqa: E731
    f.text(24, 18, "3 位阶码、2 位尾数：0 和全部 27 个正数", 13.5, "f-ink", anchor="start", weight=700)
    f.line(X(0) - 10, 66, X(14) + 16, 66, role="ink", width=1.3, arrow=True)
    for v, e in vals:
        f.line(X(v), 56, X(v), 76, role="mem" if e == 0 else "data" if e % 2 else "ctl", width=2.2)
    for v in (0, 1, 2, 4, 8, 14):
        f.text(X(v), 92, str(v), 12, "f-ink", mono=True, weight=650)
    for a, b, s in ((1, 2, "隔 ¼"), (2, 4, "隔 ½"), (4, 8, "隔 1"), (8, 14, "隔 2")):
        f.text((X(a) + X(b)) / 2, 44, s, 12, "f-ink2", weight=600)
    Z = lambda v: 40 + v * 750                                  # noqa: E731
    f.line(X(0), 100, Z(0), 160, role="line", width=1, dash=True)
    f.line(X(1), 100, Z(1), 160, role="line", width=1, dash=True)
    f.text(420, 132, "放大 0 到 1", 13, "f-ink", weight=700)
    f.line(Z(0) - 10, 186, Z(1) + 16, 186, role="ink", width=1.3, arrow=True)
    for v, e in vals:
        if v <= 1:
            f.line(Z(v), 174, Z(v), 198, role="mem" if e == 0 else "data" if e % 2 else "ctl", width=2.6)
    for v, s in ((0, "0"), (0.25, "¼"), (0.5, "½"), (1, "1")):
        f.text(Z(v), 214, s, 13, "f-ink", mono=True, weight=650)
    f.brace(Z(0) + 3, Z(0.25) - 4, 228, "非规格化数：填平 0 旁边的空隙", up=False, role="mem", size=12.5)
    f.text((Z(0.25) + Z(0.5)) / 2, 160, "隔 1/16", 12, "f-ink2", weight=600)
    f.text((Z(0) + Z(0.25)) / 2, 160, "隔 1/16", 12, "f-ink2", weight=600)
    f.text((Z(0.5) + Z(1)) / 2, 160, "隔 ⅛", 12, "f-ink2", weight=600)
    f.text(Z(0.64), 256, "没有它们的话，¼ 往下直接就是 0", 12.5, "f-ink2")
    f.text(420, 280, "每过一个 2 的幂，间隔加倍：数越大越稀，相对误差却差不多", 12.5, "f-ink2")
    return f


@fig("muldiv_fpmul")
def fpmul():
    """3.5 × 2.5 走一遍浮点乘法的三步。"""
    f = Fig(840, 300)
    assert 1.75 * 2 * 1.25 * 2 == 8.75 == 1.09375 * 8
    f.text(24, 20, "3.5 × 2.5", 14.5, "f-ink", anchor="start", weight=700)
    for y, name, man, ex in ((40, "3.5 =", "1.11", "1"), (82, "2.5 =", "1.01", "1")):
        f.text(74, y + 17, name, 13, "f-ink", anchor="end", weight=600)
        f.box(84, y, 78, 34, man, role="data", mono=True, size=14, rx=5)
        f.text(176, y + 17, "×", 13, "f-ink2")
        f.box(190, y, 60, 34, f"2 ^ {ex}", role="ctl", mono=True, size=13, rx=5)
    s1 = f.box(300, 36, 152, 84, role="io")
    f.text(s1.cx, 54, "① 乘", 13.5, "f-ink", weight=700)
    f.text(s1.cx, 78, "尾数相乘", 12.5, "t-data", weight=600)
    f.text(s1.cx, 98, "阶码相加", 12.5, "t-ctl", weight=600)
    f.wire((250, 57), "h", 300, role="data")
    f.wire((250, 99), "h", 300, role="data")
    f.wire(s1.r, "h", 500, role="data")
    f.box(500, 60, 112, 34, "10.0011", role="hot", mono=True, size=14, rx=5)
    f.text(626, 77, "×", 13, "f-ink2")
    f.box(640, 60, 60, 34, "2 ^ 2", role="ctl", mono=True, size=13, rx=5)
    f.text(634, 112, "1.75 × 1.25 = 2.1875：小数点左边有两位，不合格式", 12.2, "t-hot", weight=600)
    s2 = f.box(66, 176, 152, 66, role="io")
    f.text(s2.cx, 194, "② 规格化", 13.5, "f-ink", weight=700)
    f.text(s2.cx, 220, "右移一位，阶码加一", 12.2, "f-ink2")
    f.wire((700, 77), "h", 800, "v", 148, "h", 30, "v", s2.cy, "h", s2.x, role="data")
    f.wire(s2.r, "h", 246, role="data")
    f.box(246, 192, 112, 34, "1.00011", role="data", mono=True, size=14, rx=5)
    f.text(371, 209, "×", 13, "f-ink2")
    f.box(384, 192, 60, 34, "2 ^ 3", role="ctl", mono=True, size=13, rx=5)
    f.wire((444, 209), "h", 478, role="data")
    s3 = f.box(478, 176, 152, 66, role="io")
    f.text(s3.cx, 194, "③ 舍入", 13.5, "f-ink", weight=700)
    f.text(s3.cx, 220, "尾数放得下，不用舍", 12.2, "f-ink2")
    f.wire(s3.r, "h", 662, role="data")
    f.text(672, 209, "8.75", 17, "t-mem", anchor="start", weight=700)
    f.text(420, 274, "符号单独算：两个符号位异或。尾数相乘就是一个普通的整数乘法器", 12.5, "f-ink2")
    return f


@fig("muldiv_fpadd")
def fpadd():
    """6.5 + 0.375：对阶、相加、规格化。"""
    f = Fig(840, 316)
    assert 6.5 + 0.375 == 6.875 == 1.71875 * 4
    cw, x0 = 30, 250
    head = "6.5 + 0.375"
    f.text(24, 20, head, 14.5, "f-ink", anchor="start", weight=700)

    def number(y, digits, exp, label, shift=0, role="data", dim=False):
        f.text(x0 - 96, y + 15, label, 13, "f-ink", anchor="end", weight=600)
        for k, c in enumerate(digits):
            r = role if c == "1" else "io"
            f.cells(x0 + (k + (0 if k == 0 else 0.35)) * cw, y, [(c, "gold" if k < shift else r)], cw=cw, h=30, size=14)
        f.dot(x0 + 1.18 * cw, y + 25, "ink", 2.4)
        f.text(x0 + 6.8 * cw, y + 15, f"× 2 ^ {exp}", 13.5, "t-ctl", anchor="start", mono=True, weight=650)

    number(44, "110100", "2", "6.5")
    number(80, "110000", "−2", "0.375")
    f.text(560, 77, "阶码差 4，不能直接加", 12.5, "t-hot", anchor="start", weight=600)
    f.text(24, 140, "① 对阶", 14, "f-ink", anchor="start", weight=700)
    number(126, "110100", "2", "")
    number(162, "000011", "2", "", shift=4)
    f.text(560, 159, "小的那个右移 4 位\n右边掉出去的位要记着，舍入时用", 12.5, "f-ink2", anchor="start")
    f.text(24, 222, "② 相加", 14, "f-ink", anchor="start", weight=700)
    f.line(x0 - 10, 200, x0 + 6.4 * cw, 200, role="ink", width=1.4)
    number(208, "110111", "2", "", role="mem")
    f.text(560, 223, "同号相加，最多多出一位\n异号相减，前面可能冒出一串 0", 12.5, "f-ink2", anchor="start")
    f.text(24, 274, "③ 规格化、舍入", 14, "f-ink", anchor="start", weight=700)
    f.text(x0, 274, "最高位已经是 1，尾数也放得下：1.10111 × 4 = 6.875", 13, "f-ink", anchor="start", weight=600)
    f.text(420, 304, "黄格子是对阶时补进来的 0", 12.2, "f-ink2")
    return f
