"""testbench 一章的手绘图：三个问题、测试台的结构、错误 A 为什么漏掉、随机走路、缩短、变异测试、串口回显。"""
import math

from figlib import Fig
from reg import fig


@fig("testbench_axes")
def axes():
    f = Fig(840, 262)
    cols = [("拿什么去试", "激励", "ctl", ["12 个手写的步骤", "随机，概率固定", "随机，概率也在变"]),
            ("凭什么判对错", "检查", "mem", ["每一步的期望手工算好", "参考模型：一个队列", "连 ready、valid 一起核对"]),
            ("怎么知道试够了", "度量", "gold", ["代码覆盖：哪几行跑到过", "功能覆盖：哪些情形出现过", "变异得分：改坏了抓得住吗"])]
    w, gap, x0 = 252, 24, 18
    for i, (q, name, role, items) in enumerate(cols):
        x = x0 + i * (w + gap)
        f.box(x, 14, w, 56, "", role=role, rx=12)
        f.text(x + w / 2, 33, q, 15.5, "f-ink", weight=700)
        f.text(x + w / 2, 54, name, 12.5, "f-ink2")
        for k, s in enumerate(items):
            y = 92 + k * 46
            f.box(x + 12 * k, y, w - 12 * k, 34, s, role=role, size=12.8, weight=550)
            if k:
                f.wire((x + 12 * k - 5, y - 12), "v", y + 17, "h", x + 12 * k, role=role, width=1.5, arrow=False)
    f.text(420, 244, "从上往下，每一层都在补上一层的窟窿。三个方向彼此独立：激励再多，检查松了照样漏；检查再严，没走到的地方也查不着", 12.5, "f-ink2")
    return f


@fig("testbench_arch")
def arch():
    f = Fig(840, 316)
    f.group(12, 22, 816, 250, "测试台", role="io", size=13)
    drv = f.box(34, 66, 148, 74, "", role="ctl")
    f.text(108, 88, "driver", 15, "f-ink", weight=700, mono=True)
    f.text(108, 114, "按旋钮掷骰子\n下降沿改输入", 11.5, "f-ink2")
    dut = f.box(300, 58, 190, 90, "", role="comb")
    f.text(395, 82, "DUT", 16, "f-ink", weight=700)
    f.text(395, 104, "fifo.sv", 13, "f-ink", mono=True)
    f.text(395, 126, "唯一会变成电路的部分", 11.5, "f-ink2")
    f.wire(drv.r, "h", dut.x, role="data", bus=True)
    f.text(240, 90, "in_valid", 11.5, "t-data", mono=True)
    f.text(240, 118, "out_ready", 11.5, "t-data", mono=True)
    mon = f.box(608, 66, 200, 74, "", role="data")
    f.text(708, 88, "monitor", 15, "f-ink", weight=700, mono=True)
    f.text(708, 114, "每个上升沿看两头的握手\n只看，不驱动", 11.5, "f-ink2")
    f.wire(dut.r, "h", mon.x, role="data", bus=True)
    f.text(549, 90, "out_valid", 11.5, "t-data", mono=True)
    f.text(549, 118, "out_data", 11.5, "t-data", mono=True)
    ref = f.box(140, 190, 180, 62, "", role="mem")
    f.text(230, 210, "参考模型", 14.5, "f-ink", weight=700)
    f.text(230, 233, "logic [7:0] model [$]", 11.5, "f-ink", mono=True)
    sb = f.box(396, 190, 176, 62, "", role="mem")
    f.text(484, 210, "scoreboard", 14.5, "f-ink", weight=700, mono=True)
    f.text(484, 233, "读出的 = 队首？", 12, "f-ink2")
    cov = f.box(640, 190, 168, 62, "", role="gold")
    f.text(724, 210, "功能覆盖", 14.5, "f-ink", weight=700)
    f.text(724, 233, "fifo_cov：数一数", 12, "f-ink2")
    f.wire((660, 140), "v", 168, "h", 230, "v", ref.y, role="data", width=1.7)
    f.text(338, 158, "写成功：push_back", 11.5, "t-data", anchor="middle")
    f.wire((684, 140), "v", 176, "h", 484, "v", sb.y, role="data", width=1.7)
    f.text(600, 186, "读成功", 11.5, "t-data")
    f.wire((760, 140), "v", cov.y, role="data", width=1.7)
    f.wire(ref.r, "h", sb.x, role="mem", width=1.8)
    f.text(358, 238, "pop_front", 11, "t-mem", mono=True)
    f.text(420, 294, "把 fifo.sv 换成另一种实现，测试台一个字都不用改：它只认端口上的握手", 12.5, "f-ink2")
    return f


def _ring(f, cx, cy, r, n, wr, rd, filled):
    """一圈 n 格的环，filled 是存着数据的格子；wr / rd 标在外圈。"""
    for i in range(n):
        a0, a1 = -math.pi / 2 + 2 * math.pi * i / n, -math.pi / 2 + 2 * math.pi * (i + 1) / n
        r2 = r * 0.56
        p = [(cx + r * math.cos(a0), cy + r * math.sin(a0)), (cx + r * math.cos(a1), cy + r * math.sin(a1)),
             (cx + r2 * math.cos(a1), cy + r2 * math.sin(a1)), (cx + r2 * math.cos(a0), cy + r2 * math.sin(a0))]
        f.raw(f'<path d="M{p[0][0]:.1f},{p[0][1]:.1f} A{r},{r} 0 0 1 {p[1][0]:.1f},{p[1][1]:.1f} L{p[2][0]:.1f},{p[2][1]:.1f} '
              f'A{r2:.1f},{r2:.1f} 0 0 0 {p[3][0]:.1f},{p[3][1]:.1f} Z" class="f-{"mem" if i in filled else "paper"}" stroke-width="1.4"/>')
        m = (a0 + a1) / 2
        f.text(cx + r * 0.78 * math.cos(m), cy + r * 0.78 * math.sin(m), str(i), 12, "f-ink", mono=True)


@fig("testbench_lap")
def lap():
    f = Fig(840, 318)
    f.text(420, 16, "深度 4，两次都是满的：写指针比读指针多走了整整 4 步", 13.5, "f-ink", weight=700)
    for col, (title, wr, rd, res, role, note) in enumerate((
            ("读指针在第 0 圈（偶数圈）", "1 00", "0 00", "判为满", "mem", "12 个固定步骤只到过这一种"),
            ("读指针在第 1 圈（奇数圈）", "0 00", "1 00", "没有判为满", "hot", "第 5 个数盖掉了第 1 个"))):
        x = 24 + col * 412
        f.group(x, 40, 380, 226, title, role="io", size=13)
        _ring(f, x + 96, 152, 66, 4, 0, 0, {0, 1, 2, 3})
        f.text(x + 96, 244, "4 格都存着数据", 12, "f-ink2")
        for k, (name, bits, rr) in enumerate((("wr_ptr", wr, "seq"), ("rd_ptr", rd, "seq"))):
            y = 74 + k * 40
            f.text(x + 194, y + 15, name, 13, "f-ink", mono=True, weight=700, anchor="start")
            f.cells(x + 256, y, [(bits[0], "hot" if col else "gold"), (bits[2], rr), (bits[3], rr)], cw=28, h=30, size=14)
        f.text(x + 270, 162, "最高位", 11, "f-ink2")
        f.text(x + 282, 190, f"{bits_eval(wr, rd)}", 12, "f-ink", mono=True)
        f.pill(x + 282, 214, res, role=role, size=13)
        f.text(x + 282, 244, note, 12, "f-ink2")
    f.text(420, 288, "错误 A 的条件：地址相同，而且 wr_ptr 最高位是 1、rd_ptr 最高位是 0。它只认得左边这一种满", 12.5, "f-ink2")
    f.text(420, 307, "正确的条件是“两个最高位不同”，左右两种都认得", 12.5, "f-ink2")
    return f


def bits_eval(wr, rd):
    return f"{wr[0]} && !{rd[0]} = {int(wr[0] == '1' and rd[0] == '0')}"


@fig("testbench_walk")
def walk():
    f = Fig(840, 250)
    x0, dx, y = 48, 46.5, 118
    for k in range(17):
        x = x0 + k * dx
        role = "hot" if k == 16 else "data" if k <= 6 else "io"
        f.raw(f'<rect x="{x - 17}" y="{y - 17}" width="34" height="34" rx="8" class="f-{role}" stroke-width="{1.8 if k in (3, 16) else 1.1}"/>')
        f.text(x, y, str(k), 13.5, "f-ink", mono=True, weight=700 if k in (3, 16) else 500)
    cx = x0 + 3 * dx
    f.wire((cx + 6, y - 20), "v", y - 46, "h", cx + dx, "v", y - 20, role="data", width=1.8)
    f.text(cx + dx / 2 + 2, y - 58, "加 1：0.5 × 0.25 = 12.5 %", 12, "t-data", anchor="start", weight=650)
    f.wire((cx - 6, y + 20), "v", y + 48, "h", cx - dx, "v", y + 20, role="ctl", width=2.6)
    f.text(cx - dx / 2, y + 62, "减 1：0.75 × 0.5 = 37.5 %", 12, "t-ctl", weight=650)
    f.brace(x0 - 17, x0 + 6 * dx + 17, y - 82, "种子 1 跑 2000 个周期，最远只到 6", up=True, role="data", size=12.5)
    f.text(x0 + 16 * dx, y + 36, "满", 13, "t-hot", weight=700)
    f.text(x0 + 11.4 * dx, y + 62, "往回走的机会是往前的三倍，走到 16 平均要一亿多个周期", 12.5, "f-ink2")
    f.text(420, 224, "队列里的个数像在一条 17 格的路上走。写 50 %、读 75 %：每个周期往右一格的机会小，往左一格的机会大", 12.5, "f-ink2")
    return f


@fig("testbench_shrink")
def shrink():
    f = Fig(840, 272)
    x0, full = 188, 600
    f.text(420, 10, "中间几步是示意，最后一行是真的", 12, "f-ink2")
    rows = [("原来的失败", 145, [(0, 145, "io")], "145 个周期"),
            ("删掉前一半", 145, [(0, 72, "none"), (72, 145, "io")], "不错了：放回去"),
            ("段短一半再试", 145, [(0, 36, "none"), (36, 145, "io")], "还是错：真的删掉"),
            ("段越来越短", 145, [(36, 50, "io"), (62, 66, "io"), (88, 97, "io"), (120, 126, "io"), (138, 145, "io")], "一直试到一次只删一个")]
    for i, (name, total, segs, note) in enumerate(rows):
        y = 26 + i * 42
        f.text(x0 - 14, y + 11, name, 13, "f-ink", anchor="end", weight=600)
        for a, b, role in segs:
            if role == "none":
                f.raw(f'<rect x="{x0 + a / total * full * 0.76:.1f}" y="{y}" width="{(b - a) / total * full * 0.76:.1f}" height="22" rx="4" class="b-none s-hot" stroke-width="1.2" stroke-dasharray="4 4"/>')
            else:
                f.raw(f'<rect x="{x0 + a / total * full * 0.76:.1f}" y="{y}" width="{(b - a) / total * full * 0.76:.1f}" height="22" rx="4" class="f-data" stroke-width="1.1"/>')
        f.text(x0 + full * 0.76 + 16, y + 11, note, 12.2, "t-hot" if "不错了" in note else "f-ink2", anchor="start")
    y = 200
    f.text(x0 - 14, y + 14, "剩下 10 个周期", 13, "f-ink", anchor="end", weight=700)
    seq = [("写", "data")] + [("写读", "ctl")] * 4 + [("写", "data")] * 4 + [("读", "comb")]
    f.cells(x0, y, seq, cw=45.6, h=30, size=12.5, mono=False)
    f.text(420, 254, "失败缩短之后，自己就会说话：先让读指针走完一圈，再写满，再多写一个", 12.8, "f-ink2")
    return f


@fig("testbench_mutant")
def mutant():
    f = Fig(840, 268)
    f.box(20, 92, 118, 60, "", role="comb")
    f.text(79, 112, "fifo.sv", 14, "f-ink", mono=True, weight=700)
    f.text(79, 134, "已经通过测试", 11.5, "f-ink2")
    for k in range(4):
        f.raw(f'<rect x="{206 + k * 7}" y="{84 + k * 7}" width="112" height="56" rx="8" class="f-hot" stroke-width="1.2"/>')
    f.text(283, 124, "163 份", 15, "f-ink", weight=700)
    f.text(283, 144, "各改坏一处", 11.5, "f-ink2")
    f.wire((138, 122), "h", 202, role="hot", width=1.9)
    f.text(170, 106, "脚本", 11.5, "f-ink2")
    t = f.box(404, 92, 110, 60, "", role="mem")
    f.text(459, 112, "测试台", 14.5, "f-ink", weight=700)
    f.text(459, 134, "跑一遍", 11.5, "f-ink2")
    f.wire((342, 122), "h", t.x, role="hot", width=1.9)
    ok = f.box(610, 22, 212, 52, "", role="mem")
    f.text(716, 40, "FAIL：抓住了", 14, "f-ink", weight=700)
    f.text(716, 60, "算测试台得一分", 11.5, "f-ink2")
    f.wire((t.x2, 108), "h", 560, "v", ok.cy, "h", ok.x, role="mem", width=1.9)
    al = f.box(610, 104, 212, 40, "PASS：活下来了", role="gold", size=14)
    f.wire((t.x2, 124), "h", al.x, role="gold", width=1.9)
    a = f.box(486, 190, 160, 50, "", role="hot")
    f.text(566, 207, "测试台的漏洞", 13.5, "f-ink", weight=700)
    f.text(566, 226, "补激励，或者补检查", 11.5, "f-ink2")
    b = f.box(664, 190, 160, 50, "", role="io")
    f.text(744, 207, "等价变异体", 13.5, "f-ink", weight=700)
    f.text(744, 226, "改了也看不出来，不算", 11.5, "f-ink2")
    f.wire((676, al.y2), "v", 166, "h", a.cx, "v", a.y, role="hot", width=1.7)
    f.wire((744, al.y2), "v", b.y, role="io", width=1.7)
    f.text(600, 166 - 9, "求解器来判断", 11.5, "f-ink2")
    f.text(224, 214, "得分 = 抓住的 ÷（全部 − 等价的）", 14, "f-ink", weight=650)
    f.text(224, 238, "这个分数打的是测试台，不是设计", 12.5, "f-ink2")
    return f


@fig("testbench_echo")
def echo():
    f = Fig(840, 318)
    f.group(196, 26, 448, 148, "echo.sv", role="io", size=13)
    rx = f.box(216, 72, 112, 60, "uart_rx", "接收器", role="ctl", mono=True, size=13.5)
    q = f.box(366, 72, 108, 60, "fifo", "深度 4", role="mem", mono=True, size=13.5)
    tx = f.box(512, 72, 112, 60, "uart_tx", "发送器", role="ctl", mono=True, size=13.5)
    f.wire(rx.r, "h", q.x, role="data", bus=True)
    f.wire(q.r, "h", tx.x, role="data", bus=True)
    f.text(347, 60, "可能丢", 11.5, "t-hot", weight=650)
    f.text(493, 60, "不会丢", 11.5, "t-mem", weight=650)
    f.wire((rx.cx, rx.y2), "v", 154, "h", 690, role="hot", width=1.5)
    f.text(696, 154, "overflow", 12, "t-hot", anchor="start", mono=True)
    drv = f.box(18, 72, 116, 60, "driver", "一位一位地发", role="ctl", mono=True, size=13.5)
    mon = f.box(706, 72, 116, 60, "monitor", "一位一位地收", role="data", mono=True, size=13.5)
    f.wire(drv.r, "h", rx.x, role="data", width=1.9)
    f.text(160, 90, "rx", 13, "t-data", mono=True, weight=700)
    f.wire(tx.r, "h", mon.x, role="data", width=1.9)
    f.text(674, 90, "tx", 13, "t-data", mono=True, weight=700)
    sb = f.box(300, 214, 240, 58, "", role="mem")
    f.text(420, 233, "scoreboard", 14.5, "f-ink", mono=True, weight=700)
    f.text(420, 255, "发出去的排队，收回来的对队首", 12, "f-ink2")
    f.wire(drv.b, "v", sb.cy, "h", sb.x, role="data", width=1.7)
    f.wire(mon.b, "v", sb.cy, "h", sb.x2, role="data", width=1.7)
    f.text(188, 233, "发了什么", 12, "t-data")
    f.text(652, 233, "收到什么", 12, "t-data")
    f.text(420, 300, "测试台扮演线那头的设备，只碰 rx 和 tx。里面三个模块换成别的写法，它一样能用", 12.5, "f-ink2")
    return f
