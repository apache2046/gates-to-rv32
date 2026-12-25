"""状态机那一章（fsm）的手绘图。"""
from figlib import Fig, tw
from reg import fig

R = 36


# ── 状态图的零件：圆圈和箭头带上 data- 属性，页面上的部件靠它们点亮当前状态和刚走过的箭头 ──
def _state(f, x, y, name, out, acc=False, r=R):
    f.raw(f'<g class="fsm-state{" acc" if acc else ""}" data-state="{name}"><circle cx="{x}" cy="{y}" r="{r}"/></g>')
    f.text(x, y - 8, name, 14, "f-ink", weight=700, mono=True)
    f.text(x, y + 11, out, 10.8, "f-ink2", mono=out.isascii())


def _edge(f, src, key, d, lx, ly, role="io", label=None, dash=False):
    cls = ' class="f-dash"' if dash else ""
    f.raw(f'<g class="fsm-edge" data-edge="{src}:{key}"><path d="{d}"{cls} marker-end="url(#ah-ink)"/></g>')
    if label != "":
        f.pill(lx, ly, label or key, role=role, size=12, mono=(label or key).isascii(), solid=True)


@fig("fsm_idea")
def idea():
    f = Fig(840, 262)
    for col, (x, title, sub) in enumerate(((20, "计数器", "下一个值永远是 q + 1"), (400, "状态机", "下一个值由“现在在哪一步”和输入一起决定"))):
        w = 340 if col == 0 else 420
        f.rect(x, 40, w, 176, "f-paper", 12)
        f.text(x + w / 2, 20, f"{title}：{sub}", 13.5, "f-ink", weight=700)
    a = f.box(70, 92, 96, 56, "+ 1", role="comb", size=17)
    r = f.reg(228, 92, 82, 56, "q", role="seq", size=15, mono=True)
    f.wire(a.r, "h", r.x, role="data")
    f.wire(r.r, "h", 336, "v", 190, "h", 46, "v", a.cy, "h", a.x, role="data")
    f.text(190, 238, "寄存器里是一个数", 12.5, "f-ink2")
    n = f.box(470, 92, 100, 56, "下一状态", "逻辑", role="comb", size=13)
    s = f.reg(612, 92, 78, 56, "state", role="seq", size=13.5, mono=True)
    o = f.box(716, 92, 62, 56, "输出", "逻辑", role="comb", size=12.5)
    f.wire(n.r, "h", s.x, role="data")
    f.wire(s.r, "h", o.x, role="data")
    f.dot(702, 120, "data")
    f.wire((702, 120), "v", 190, "h", 448, "v", 134, "h", n.x, role="data")
    f.wire((410, 106), "h", n.x, role="ctl")
    f.text(430, 92, "输入", 12, "t-ctl", weight=650)
    f.wire(o.r, "h", 812, role="io")
    f.text(610, 238, "寄存器里是“事情进行到哪一步了”", 12.5, "f-ink2")
    return f


@fig("fsm_seq101")
def seq101():
    f = Fig(840, 292)
    xs = {"IDLE": 140, "S1": 330, "S10": 520, "S101": 710}
    y = 176
    f.text(420, 18, "圆圈是状态，箭头是“来了这一位之后去哪里”，箭头上的数字是输入 din", 12.5, "f-ink2")
    _edge(f, "IDLE", "1", f"M{xs['IDLE'] + R},{y} H{xs['S1'] - R - 3}", 235, y - 14, "ctl")
    _edge(f, "S1", "0", f"M{xs['S1'] + R},{y} H{xs['S10'] - R - 3}", 425, y - 14)
    _edge(f, "S10", "1", f"M{xs['S10'] + R},{y} H{xs['S101'] - R - 3}", 615, y - 14, "ctl")
    for s, bit, role in (("IDLE", "0", "io"), ("S1", "1", "ctl")):
        x = xs[s]
        _edge(f, s, bit, f"M{x - 16},{y - 32} C{x - 46},{y - 98} {x + 46},{y - 98} {x + 17},{y - 34}", x, y - 94, role)
    _edge(f, "S10", "0", f"M{xs['S10'] - 20},{y + 30} Q330,{y + 152} {xs['IDLE'] + 22},{y + 31}", 330, y + 101)
    _edge(f, "S101", "0", f"M{xs['S101'] - 24},{y + 27} Q615,{y + 86} {xs['S10'] + 26},{y + 27}", 615, y + 67)
    _edge(f, "S101", "1", f"M{xs['S101'] - 14},{y - 33} Q520,{y - 152} {xs['S1'] + 30},{y - 23}", 552, y - 107, "ctl")
    for name, acc in (("IDLE", False), ("S1", False), ("S10", False), ("S101", True)):
        _state(f, xs[name], y, name, "hit=1" if acc else "hit=0", acc)
    f.wire((44, y), "h", xs["IDLE"] - R - 3, role="seq")
    f.text(62, y - 12, "rst", 12, "t-seq", mono=True, weight=700)
    for name, note in (("IDLE", "什么都没凑出来"), ("S1", "最近一位是 1"), ("S101", "最近三位是 1 0 1")):
        f.text(xs[name], y + 56, note, 11.5, "f-ink2")
    f.text(xs["S10"], y - 50, "最近两位是 1 0", 11.5, "f-ink2")
    return f


def _marked(f, x, y, parts, size=15):
    """一行文字，其中几段垫上角色色。parts：(文字, 角色或 None)。"""
    for s, role in parts:
        w = tw(s, size) * (1.03 if role else 1.0)
        if role:
            f.rect(x - 1, y - 13, w + 4, 26, f"f-{role}", 5, 'stroke-width="1.1"')
            f.text(x + 1 + w / 2, y, s, size, "f-ink", weight=650)
            x += w + 5
        else:
            f.text(x, y, s, size, "f-ink", anchor="start")
            x += w
    return x


@fig("fsm_words")
def words():
    f = Fig(840, 300)
    f.rect(20, 14, 800, 128, "f-paper", 12)
    _marked(f, 44, 42, [("一瓶饮料 1.5 元。投币口认得两种硬币，", None), ("投进一枚 5 角", "ctl"), ("或者", None), ("投进一枚 1 元", "ctl"), ("，对应的信号高", None)])
    _marked(f, 44, 78, [("一个周期。机器要记着", None), ("这位顾客已经投了多少", "seq"), ("。够 1.5 元就", None), ("掉出一瓶", "mem"), ("，多投的 5 角", None), ("找回来", "mem"), ("。", None)])
    _marked(f, 44, 114, [("掉货和找零的信号各高一个周期，然后等下一位顾客。", None)])
    cols = [(130, "ctl", "① 圈出事件：输入", "coin5　coin10", "谁会来打扰它"),
            (420, "seq", "② 问“要记住什么”：状态", "欠顾客 0 / 5 / 10 / 15 / 20 角", "过去的事，只留下这一个数"),
            (710, "mem", "③ 圈出动作：输出", "vend　change", "它要对外面做什么")]
    for x, role, head, mid, sub in cols:
        w = 236 if role != "seq" else 290
        f.box(x - w / 2 + (0 if role != "seq" else 0), 186, w, 84, "", role=role)
        f.text(x, 206, head, 13.5, f"t-{role}", weight=700)
        f.text(x, 230, mid, 13, "f-ink", weight=650, mono=mid.replace("　", "").isascii())
        f.text(x, 252, sub, 11.8, "f-ink2")
        f.wire((x, 144), "v", 183, role=role)
    f.text(420, 289, "三样东西都从那段话里来，一个字的代码也不用写", 12, "f-ink2")
    return f


@fig("fsm_vending")
def vending():
    f = Fig(840, 408)
    P = {"S0": (118, 214), "S5": (352, 122), "S10": (352, 306), "S15": (636, 122), "S20": (636, 306)}
    f.text(420, 16, "箭头上是这个周期投进来的硬币（角），“无”是没有投。橙色圆圈里正在出货", 12.5, "f-ink2")
    E = [  # 起点 输入 路径 标签位置 虚线
        ("S0", "5", "M150,196 L317,136", (232, 158), False), ("S0", "10", "M150,232 L317,292", (232, 270), False),
        ("S5", "5", "M352,159 V267", (352, 212), False), ("S5", "10", "M389,122 H597", (470, 122), False),
        ("S10", "10", "M389,306 H597", (470, 306), False), ("S10", "5", "M384,286 L606,145", (452, 243), False),
        ("S15", "5", "M606,101 Q494,48 384,101", (494, 74), True), ("S15", "10", "M622,157 Q560,250 390,296", (590, 204), True),
        ("S20", "5", "M619,273 Q560,190 388,132", (590, 240), True), ("S20", "10", "M606,327 Q494,380 384,328", (494, 354), True),
        ("S15", "0", "M628,86 C590,4 150,10 124,175", (232, 62), False), ("S20", "0", "M628,342 C590,424 150,420 124,253", (232, 368), False)]
    for s, k, d, (lx, ly), dash in E:
        lab = "无" if k == "0" else k
        _edge(f, s, k, d, lx, ly, role={"0": "io", "5": "ctl", "10": "comb"}[k], label=lab, dash=dash)
    for s, dx, dy in (("S0", -58, -46), ("S5", -58, -40), ("S10", -58, 40)):
        x, y = P[s]
        if s == "S0":
            d = f"M{x - 32},{y + 18} C{x - 88},{y + 58} {x - 60},{y + 92} {x - 14},{y + 36}"
            lab = (x - 62, y + 62)
        elif s == "S5":
            d = f"M{x - 34},{y - 12} C{x - 92},{y - 44} {x - 56},{y - 84} {x - 16},{y - 35}"
            lab = (x - 64, y - 56)
        else:
            d = f"M{x - 16},{y + 33} C{x - 56},{y + 84} {x - 92},{y + 44} {x - 36},{y + 12}"
            lab = (x - 64, y + 56)
        _edge(f, s, "0", d, *lab, role="io", label="无")
    for s, (x, y) in P.items():
        acc = s in ("S15", "S20")
        out = {"S15": "出货", "S20": "出货+找零"}.get(s, f"欠 {s[1:]} 角")
        _state(f, x, y, s, out, acc)
    f.wire((26, 214), "h", 118 - R - 3, role="seq")
    f.text(42, 202, "rst", 12, "t-seq", mono=True, weight=700)
    f.text(690, 208, "四条虚线最容易漏：", 12.5, "t-hot", anchor="start", weight=700)
    f.text(690, 228, "出货的那个周期，", 12, "f-ink2", anchor="start")
    f.text(690, 246, "下一位已经在投币", 12, "f-ink2", anchor="start")
    return f


@fig("fsm_moore_mealy")
def moore_mealy():
    f = Fig(840, 262)
    for col, (title, mealy) in enumerate((("Moore：输出只看状态", False), ("Mealy：输出还看此刻的输入", True))):
        x = 16 + col * 420
        f.text(x + 194, 20, title, 14.5, "f-ink", weight=700)
        nxt = f.box(x + 64, 78, 100, 56, "下一状态", "逻辑", role="comb", size=13)
        reg = f.reg(x + 204, 78, 70, 56, "状态", role="seq", size=13)
        out = f.box(x + 312, 78, 70, 56, "输出", "逻辑", role="comb", size=13)
        f.wire(nxt.r, "h", reg.x, role="data")
        f.wire(reg.r, "h", out.x, role="data")
        f.wire(out.b, "v", 176, role="data")
        f.text(out.cx + 12, 168, "输出", 12, "f-ink2", anchor="start")
        f.dot(x + 292, 106, "data")
        f.wire((x + 292, 106), "v", 164, "h", x + 44, "v", 120, "h", nxt.x, role="data")
        f.text(x + 4, 92, "输入", 12.5, "f-ink", weight=650, anchor="start")
        f.wire((x + 34, 92), "h", nxt.x, role="ctl")
        if mealy:
            f.dot(x + 50, 92, "hot")
            f.wire((x + 50, 92), "v", 60, "h", out.cx, "v", out.y, role="hot", width=2.2)
            f.text(x + 190, 48, "多出来的这根线", 11.5, "t-hot", weight=650)
        lines = (("输入要先变成状态，才影响输出：晚一个周期，", "但输入上的毛刺进不到输出") if not mealy
                 else ("输入一变输出就变：早一个周期，状态也更少，", "但输入上的毛刺会原样漏到输出"))
        f.text(x + 194, 208, lines[0], 12.5, "f-ink2")
        f.text(x + 194, 228, lines[1], 12.5, "f-ink2")
    f.line(420, 10, 420, 250, role="line", width=1.2, dash=True)
    return f


@fig("fsm_styles")
def styles():
    f = Fig(840, 300)
    W = 262
    cols = [("一段式", "全写在一个 always_ff 里", [("always_ff", "状态、输出、计数器一起更新", "seq", 118)], "输出来自触发器", "mem"),
            ("两段式", "时序一块，组合一块", [("always_ff", "state <= next", "seq", 50), ("always_comb", "算 next，再算输出", "comb", 58)], "输出来自组合逻辑", "hot"),
            ("三段式", "两段式再加输出寄存器", [("always_ff", "state <= next", "seq", 34), ("always_comb", "算 next", "comb", 34), ("always_ff", "输出 <= 看着 next 算", "seq", 34)], "输出来自触发器", "mem")]
    for i, (name, sub, blocks, out, role) in enumerate(cols):
        x = 14 + i * (W + 13)
        f.rect(x, 12, W, 276, "f-paper", 12)
        f.text(x + W / 2, 34, name, 15.5, "f-ink", weight=700)
        f.text(x + W / 2, 56, sub, 12, "f-ink2")
        y = 78
        for kind, what, br, h in blocks:
            f.rect(x + 16, y, W - 32, h, f"f-{br}", 7, 'stroke-width="1.4"')
            if h > 40:
                f.text(x + W / 2, y + h / 2 - 9, kind, 12.5, f"t-{br}", weight=700, mono=True)
                f.text(x + W / 2, y + h / 2 + 10, what, 12, "f-ink")
            else:
                f.text(x + 26, y + h / 2, kind, 11.5, f"t-{br}", weight=700, mono=True, anchor="start")
                f.text(x + W - 26, y + h / 2, what, 11.5, "f-ink", anchor="end")
            y += h + 10
        f.wire((x + W / 2, 206), "v", 232, role=role)
        f.pill(x + W / 2, 248, out, role=role, size=12)
        note = {"一段式": "干净；但每个输出都要提前想好", "两段式": "和状态图一一对应；可能有毛刺", "三段式": "既对应状态图，输出又干净"}[name]
        f.text(x + W / 2, 273, note, 11.8, "f-ink2")
    return f


@fig("fsm_onehot")
def onehot():
    f = Fig(840, 306)
    names = ["S0", "S5", "S10", "S15", "S20"]
    f.text(214, 20, "二进制：3 只触发器", 14.5, "f-ink", weight=700)
    f.text(626, 20, "独热：5 只触发器", 14.5, "f-ink", weight=700)
    for i, n in enumerate(names):
        y = 40 + i * 27
        hot = n == "S10"
        f.text(116, y + 12, n, 13, "t-gold" if hot else "f-ink", mono=True, weight=700, anchor="end")
        f.cells(130, y, [(c, "gold" if hot else "io") for c in format(i, "03b")], cw=30, h=24)
        f.text(516, y + 12, n, 13, "t-gold" if hot else "f-ink", mono=True, weight=700, anchor="end")
        f.cells(530, y, [(c, ("gold" if hot else "seq") if c == "1" else "io") for c in format(1 << i, "05b")], cw=30, h=24)
    f.text(214, 196, "“现在是 S10 吗？”要看全部 3 位", 12.5, "f-ink2")
    g1, g2 = f.gate("and", 210, 214, s=1.0), f.gate("and", 290, 232, s=1.0)
    inv = f.gate("not", 160, 214 + g1["a"][1] - 214 - 34 * 0.56 / 2, s=0.56)
    inv2 = f.gate("not", 160, g2["b"][1] - 34 * 0.56 / 2, s=0.56)
    for k, (gy, nm) in enumerate(((inv["a"][1], "state[2]"), (g1["b"][1], "state[1]"), (inv2["a"][1], "state[0]"))):
        f.text(86, gy, nm, 11.5, "f-ink", mono=True, weight=600)
        f.wire((122, gy), "h", inv["a"][0] if k != 1 else g1["b"][0], role="data", arrow=False)
    f.wire(inv["o"], "h", g1["a"][0], role="data", arrow=False)
    f.wire(g1["o"], "h", 274, "v", g2["a"][1], "h", g2["a"][0], role="data", arrow=False)
    f.wire(inv2["o"], "h", g2["b"][0], role="data", arrow=False)
    f.wire(g2["o"], "h", 372, role="data")
    f.text(626, 196, "“现在是 S10 吗？”只看 1 位", 12.5, "f-ink2")
    f.text(560, 238, "state[2]", 11.5, "f-ink", mono=True, weight=600)
    f.wire((596, 238), "h", 700, role="data")
    f.text(626, 270, "一根线就是答案，不用任何门", 12, "f-ink2")
    f.line(420, 10, 420, 292, role="line", width=1.2, dash=True)
    return f


BITS = [("空闲", 1), ("起始位", 0)] + [(f"b{i}", int(b)) for i, b in enumerate("01001010")] + [("停止位", 1), ("空闲", 1)]


@fig("fsm_uart_frame")
def uart_frame():
    f = Fig(840, 218)
    x0, w, hi, lo = 44, 63, 62, 106
    d, y = [f"M{x0},{hi}"], hi
    for i, (name, v) in enumerate(BITS):
        x = x0 + i * w
        ny = hi if v else lo
        if ny != y:
            d.append(f"V{ny}")
        d.append(f"H{x + w}")
        y = ny
        role = "seq" if name in ("起始位", "停止位") else "io" if name == "空闲" else "data"
        if name != "空闲":
            f.rect(x + 1, 120, w - 2, 24, f"f-{role}", 5, 'stroke-width="1.2"')
            f.text(x + w / 2, 132, name, 11.5, "f-ink", weight=650, mono=name.startswith("b"))
            f.text(x + w / 2, 158, str(v), 13, "f-ink", mono=True, weight=700)
            f.line(x, 46, x, 144, role="line", width=1)
        else:
            f.text(x + w / 2, 132, name, 11.5, "f-dim")
    f.line(x0 + 11 * w, 46, x0 + 11 * w, 144, role="line", width=1)
    f.raw(f'<path d="{" ".join(d)}" class="f-wire s-data" style="stroke-width:2.4"/>')
    f.text(26, hi, "1", 12, "f-dim", mono=True)
    f.text(26, lo, "0", 12, "f-dim", mono=True)
    f.text(x0 + 6 * w, 20, "发送字节 0x52（字符 R，二进制 0101_0010）：从最低位 b0 开始发", 13.5, "f-ink", weight=650)
    f.brace(x0 + w, x0 + 2 * w, 176, "每一位都是 CLKS_PER_BIT 个时钟周期", up=False, role="seq", size=12)
    f.text(x0 + 8.6 * w, 198, "下降沿说“开始了”；停止位让线回到 1，好让下一帧又能掉下来", 12, "f-ink2")
    return f


@fig("fsm_uart_blocks")
def uart_blocks():
    f = Fig(840, 300)
    st = f.box(316, 34, 208, 66, "状态机", "IDLE → START → DATA → STOP", role="ctl", size=14.5)
    cnt = f.reg(110, 148, 160, 58, "clk_cnt", "这一位过了几个周期", role="seq", size=13.5, mono=True)
    idx = f.reg(340, 148, 160, 58, "bit_idx", "发到第几个数据位", role="seq", size=13.5, mono=True)
    shr = f.reg(110, 232, 160, 56, "shreg", "8 位，发一位右移一次", role="seq", size=13.5, mono=True)
    txr = f.reg(628, 232, 96, 56, "tx", role="seq", size=14, mono=True)
    f.wire((190, 148), "v", 118, "h", 350, "v", 100, role="comb")
    f.text(258, 106, "bit_done", 12, "t-comb", mono=True, weight=700)
    f.wire((420, 148), "v", 100, role="comb", both=True)
    f.wire((270, 260), "h", 628, role="data")
    f.text(450, 248, "shreg[0]：下一个要发的位", 12, "t-data", weight=650)
    f.wire((490, 100), "v", 128, "h", 676, "v", 232, role="ctl", dash=True)
    f.text(690, 154, "起始位发 0，停止位发 1", 12, "t-ctl", weight=650, anchor="start")
    f.wire(txr.r, "h", 786, role="data", width=2.2)
    f.text(796, 260, "tx", 14, "f-ink", mono=True, weight=700, anchor="start")
    f.text(28, 50, "valid", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((74, 50), "h", 316, role="ctl")
    f.text(28, 82, "ready", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((316, 82), "h", 74, role="ctl")
    f.text(24, 260, "data", 13, "f-ink", mono=True, weight=700, anchor="start")
    f.wire((64, 260), "h", 110, role="data", bus=True)
    f.text(196, 38, "两个都是 1 的那个沿，收下 data", 11.5, "f-ink2")
    return f


@fig("fsm_baud")
def baud():
    """按真实比例画：1 MHz 时钟、115200 波特，每位 9 个周期而不是 8.68，发送方慢 3.55%。"""
    f = Fig(840, 268)
    x0, w = 78, 67.0
    ratio = 9 / (1e6 / 115200)                      # 发送方的一位比约定的长多少
    names = ["起始"] + [f"b{i}" for i in range(8)] + ["停止"]
    f.text(420, 18, "接收方按约定的速率去看；发送方慢了 3.55%，每一位都长出一点（按比例画）", 13, "f-ink", weight=650)
    f.text(66, 62, "接收方", 12, "f-ink", anchor="end", weight=650)
    f.text(66, 80, "以为的", 12, "f-ink", anchor="end", weight=650)
    f.text(66, 172, "线上", 12, "f-ink", anchor="end", weight=650)
    f.text(66, 190, "实际的", 12, "f-ink", anchor="end", weight=650)
    for i, n in enumerate(names):
        role = "seq" if n in ("起始", "停止") else "io"
        f.rect(x0 + i * w, 56, w, 30, f"f-{role}", 4, 'stroke-width="1.1"')
        f.text(x0 + (i + .5) * w, 71, n, 11.5, "f-ink", mono=n.isascii(), weight=600)
        bx, bw = x0 + i * w * ratio, w * ratio
        if bx + bw < 838:
            f.rect(bx, 166, bw, 30, f"f-{'seq' if n in ('起始', '停止') else 'data'}", 4, 'stroke-width="1.1"')
            f.text(bx + bw / 2, 181, n, 11.5, "f-ink", mono=n.isascii(), weight=600)
        s = x0 + (i + .5) * w
        f.wire((s, 88), "v", 162, role="hot", width=1.5)
        off = (i + .5) - (i + .5) / ratio
        if i in (0, 3, 6, 9):
            f.text(s + 5, 126, f"偏 {off:.2f} 位", 11.5, "t-hot", anchor="start", weight=650)
    f.text(420, 222, "箭头是接收方采样的时刻。每过一位，偏差就多攒一点；从起始位的下降沿重新对齐，才清零", 12.5, "f-ink2")
    f.text(420, 244, "偏到 0.5 位，看到的就是隔壁那一位了。所以误差要乘以 9.5 再来看", 12.5, "f-ink2")
    return f


@fig("fsm_relay")
def relay():
    f = Fig(840, 270)
    xs = [(34, "vending", "S0 S5 S10 S15 S20", "管一瓶饮料", "ctl"), (314, "say", "IDLE SEND", "管一句话", "ctl"), (594, "uart_tx", "IDLE START DATA STOP", "管一个字节", "ctl")]
    boxes = []
    for x, name, states, what, role in xs:
        b = f.box(x, 74, 200, 92, "", role=role)
        f.text(b.cx, 96, name, 15, "f-ink", weight=700, mono=True)
        f.text(b.cx, 120, states, 11, "t-ctl", mono=True, weight=600)
        f.text(b.cx, 145, what, 12.5, "f-ink2")
        boxes.append(b)
    a, b, c = boxes
    f.wire((4, 120), "h", a.x, role="ink")
    f.text(3, 104, "硬币", 11.5, "f-ink2", anchor="start")
    f.wire((a.x2, 106), "h", b.x, role="data")
    f.text((a.x2 + b.x) / 2, 94, "vend", 11.5, "t-data", mono=True, weight=700)
    f.wire((b.x, 136), "h", a.x2, role="hot", dash=True)
    f.text((a.x2 + b.x) / 2, 152, "没有 ready", 11.5, "t-hot", weight=650)
    f.wire((b.x2, 106), "h", c.x, role="data")
    f.text((b.x2 + c.x) / 2, 94, "valid data", 11.5, "t-data", mono=True, weight=700)
    f.wire((c.x, 136), "h", b.x2, role="mem")
    f.text((b.x2 + c.x) / 2, 152, "ready", 11.5, "t-mem", mono=True, weight=700)
    f.wire(c.r, "h", 832, role="ink")
    f.text(814, 106, "tx", 12.5, "f-ink", mono=True, weight=700)
    f.text(a.cx, 48, "一次几秒", 12, "f-ink2")
    f.text(b.cx, 48, "一次 3 到 5 个字节", 12, "f-ink2")
    f.text(c.cx, 48, "一次 10 位", 12, "f-ink2")
    f.text(420, 20, "每一层只管自己那一级的“下一步”，用握手把活交给下一层", 13.5, "f-ink", weight=700)
    m1, m2 = (a.x2 + b.x) / 2, (b.x2 + c.x) / 2
    f.text(m1, 196, "say 忙的时候，vend 不会等它：", 12, "t-hot", weight=600)
    f.text(m1, 216, "这一瓶就没有报出去", 12, "t-hot", weight=600)
    f.text(m2, 196, "发送器忙，say 就举着这个字等：", 12, "t-mem", weight=600)
    f.text(m2, 216, "一个字也不会丢", 12, "t-mem", weight=600)
    f.text(420, 248, "谁能让谁等，决定了会不会丢东西", 12.5, "f-ink2")
    return f


@fig("fsm_three")
def three():
    f = Fig(840, 262)
    W = 262
    heads = [("计数器", "步子一样，只是数量多", "seq"), ("状态机", "步子各不相同，还要看条件", "ctl"), ("微程序", "步子太多：把“每一步做什么”写进表里", "mem")]
    for i, (name, sub, role) in enumerate(heads):
        x = 14 + i * (W + 13)
        f.rect(x, 12, W, 238, "f-paper", 12)
        f.text(x + W / 2, 34, name, 15, "f-ink", weight=700)
        f.text(x + W / 2, 56, sub, 11.8, "f-ink2")
    # 计数器
    r = f.reg(112, 96, 72, 48, "cnt", role="seq", mono=True, size=13)
    a = f.box(48, 102, 36, 36, "+1", role="comb", size=13)
    f.wire(a.r, "h", r.x, role="data")
    f.wire(r.r, "h", 206, "v", 166, "h", 36, "v", 120, "h", a.x, role="data")
    e = f.box(212, 74, 50, 32, "= N ?", role="comb", size=11.5)
    f.wire((206, 120), "v", 90, "h", e.x, role="data")
    f.text(145, 196, "到头了没有", 12, "f-ink2")
    f.text(145, 226, "一位占 217 个周期", 12, "f-ink")
    # 状态机
    ox = 289
    A, B, C = f.state(ox + 62, 104, "A", r=19, role="ctl"), f.state(ox + 200, 104, "B", r=19, role="ctl"), f.state(ox + 131, 172, "C", r=19, role="ctl")
    f.arc(A, B, "", bend=0.12)
    f.arc(B, C, "", bend=0.12)
    f.arc(C, A, "", bend=0.12)
    f.arc(A, C, "", bend=0.12)
    f.text(ox + 131, 226, "起始位、数据位、停止位", 12, "f-ink")
    # 微程序
    ox = 564
    pc = f.reg(ox + 20, 92, 54, 48, "μPC", role="seq", size=12.5)
    f.wire(pc.r, "h", ox + 104, role="data")
    rows = [("取指", "0001"), ("译码", "0010"), ("读内存", "1000"), ("写回", "0100")]
    for k, (nm, ctl) in enumerate(rows):
        y = 76 + k * 25
        f.rect(ox + 104, y, 140, 24, "f-mem" if k != 1 else "f-gold", 3, 'stroke-width="1.1"')
        f.text(ox + 114, y + 12, nm, 11.5, "f-ink", anchor="start")
        f.text(ox + 236, y + 12, ctl, 11.5, "f-ink", anchor="end", mono=True, weight=600)
    f.text(ox + 131, 196, "一行是一步：给谁发什么信号", 12, "f-ink2")
    f.text(ox + 131, 226, "复杂指令的老式处理器", 12, "f-ink")
    return f


@fig("fsm_i2c")
def i2c():
    f = Fig(840, 250)
    cell, x0 = 18.0, 62
    slots = ["S"] + list("1010000") + ["W", "A"] + list("10100011") + ["A", "P"]         # 地址 0x50，数据 0xA3
    cw = 38.0
    y1, y2, h = 60, 122, 26
    f.text(52, y1 + h / 2, "SCL", 13, "f-ink", mono=True, weight=700, anchor="end")
    f.text(52, y2 + h / 2, "SDA", 13, "f-ink", mono=True, weight=700, anchor="end")
    scl, sda = [f"M{x0},{y1}"], [f"M{x0},{y2}"]
    level = 1

    def go(path, x, v, y0, cur):
        path.append(f"H{x:g}")
        if v != cur:
            path.append(f"V{y0 if v else y0 + h}")
        return v
    ls = 1
    for i, s in enumerate(slots):
        x = x0 + i * cw
        q = cw / 4
        if s == "S":
            level = go(sda, x + q, 0, y2, level)
            ls = go(scl, x + 3 * q, 0, y1, ls)
            continue
        if s == "P":
            level = go(sda, x, 0, y2, level)
            ls = go(scl, x + q, 1, y1, ls)
            level = go(sda, x + 2 * q, 1, y2, level)
            continue
        v = 0 if s in ("W", "A") else int(s)
        level = go(sda, x, v, y2, level)
        ls = go(scl, x + q, 1, y1, ls)
        ls = go(scl, x + 3 * q, 0, y1, ls)
    end = x0 + len(slots) * cw
    scl.append(f"H{end:g}")
    sda.append(f"H{end:g}")
    f.raw(f'<path d="{" ".join(scl)}" class="f-wire s-seq" style="stroke-width:1.9"/>')
    f.raw(f'<path d="{" ".join(sda)}" class="f-wire s-data" style="stroke-width:2.2"/>')

    def band(a, b, text, role):
        f.rect(x0 + a * cw + 1, 164, (b - a) * cw - 2, 24, f"f-{role}", 5, 'stroke-width="1.1"')
        f.text(x0 + (a + b) / 2 * cw, 176, text, 11.5, "f-ink", weight=600)
    band(0, 1, "起始", "seq")
    band(1, 8, "7 位地址 0x50，高位先发", "data")
    band(8, 9, "写", "ctl")
    band(9, 10, "应答", "mem")
    band(10, 18, "8 位数据 0xA3，高位先发", "data")
    band(18, 19, "应答", "mem")
    band(19, 20, "停止", "seq")
    for k in (9, 18):
        f.rect(x0 + k * cw, 44, cw, 116, "f-mem", 4, 'stroke="none" opacity=".45"')
    f.text(420, 22, "向地址 0x50 写一个字节 0xA3", 13.5, "f-ink", weight=650)
    f.text(420, 212, "SDA 只在 SCL 低的时候换；SCL 高的时候 SDA 掉下去是起始，升上来是停止", 12.2, "f-ink2")
    f.text(420, 234, "两格“应答”里主机松开 SDA，由从设备拉低：拉低了就是“收到”", 12.2, "t-mem", weight=600)
    return f
