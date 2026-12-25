"""simulator 一章的手绘图：三步长出来的仿真器、日程表、环形振荡器、一个时刻放大、分区、竞争、x 的两个世界、两类仿真器、三步。"""
from figlib import Fig
from reg import fig


@fig("simulator_steps")
def steps():
    f = Fig(840, 250)
    cols = [("1", "step1.py", "日程表", "几点钟，谁变成几", "带延迟的门", "环形振荡器", "data"),
            ("2", "step2.py", "一轮一轮", "时间不动，谁变了叫醒谁", "没有延迟的组合逻辑", "二选一", "comb"),
            ("3", "minisim.py", "四个区", "先做完手头的，再写 <=", "时钟、寄存器、测试台", "计数器", "seq")]
    w, gap, x0 = 236, 40, 26
    for i, (n, name, big, sub, can, demo, role) in enumerate(cols):
        x = x0 + i * (w + gap)
        f.box(x, 44, w, 138, "", role=role, rx=12)
        f.badge(x + 24, 44, n, role=role, r=13)
        f.text(x + w / 2, 72, big, 17, "f-ink", weight=700)
        f.text(x + w / 2, 98, sub, 12.5, "f-ink2")
        f.line(x + 18, 118, x + w - 18, 118, role=role, width=1)
        f.text(x + w / 2, 138, "能跑：" + can, 12.5, "f-ink")
        f.text(x + w / 2, 162, demo, 13.5, f"t-{role}", weight=700)
        f.text(x + w / 2, 204, name, 13, "f-ink", mono=True, weight=700)
        if i < 2:
            f.wire((x + w + 4, 113), "h", x + w + gap - 4, width=2)
    f.text(420, 18, "同一个仿真器，三步长出来", 14, "f-ink", weight=700)
    f.text(420, 234, "每一步都拿 Icarus 的波形逐点核对", 12.5, "f-ink2")
    return f


@fig("simulator_loop")
def loop():
    f = Fig(840, 330)
    f.text(196, 20, "日程表（按时间排好）", 14, "f-ink", weight=700)
    rows = [("时刻", "信号", "变成"), ("11", "a", "0"), ("—", "—", "—"), ("—", "—", "—")]
    f.grid(96, 38, [rows[0], [(v, "gold") for v in rows[1]], ["12", "b", "1"], ["…", "…", "…"]], [70, 65, 65], rh=32, size=13.5, mono=True)
    f.text(196, 190, "黄色：最早的一条，轮到它了", 12, "f-ink2")
    f.badge(330, 62, "1", role="gold")
    f.text(350, 62, "取出来，时间直接跳到 11", 13, "f-ink", anchor="start", weight=600)
    f.wire((296, 86), "h", 516, role="gold", width=2)
    a = f.box(520, 58, 124, 56, "a：1 → 0", role="data", size=15, mono=True)
    f.badge(520, 58, "2", role="data")
    f.text(660, 74, "改值，记进波形", 13, "f-ink", anchor="start", weight=600)
    f.text(660, 96, "要是没变，到此为止", 12, "f-ink2", anchor="start")
    f.wire(a.b, "v", 172, role="data", width=2)
    f.badge(606, 144, "3", role="comb")
    f.text(626, 144, "叫醒读 a 的门", 13, "f-ink", anchor="start", weight=600)
    g = f.gate("not", 556, 176, s=1.15, role="comb")
    f.text(640, 194, "b = ~a", 13.5, "t-comb", anchor="start", mono=True, weight=700)
    f.text(640, 216, "算出 1，延迟 1 ns", 12, "f-ink2", anchor="start")
    f.wire((g["o"][0] - 26, 218), "v", 268, "h", 60, "v", 118, "h", 92, role="comb", width=2)
    f.badge(330, 268, "4", role="comb")
    f.text(350, 252, "记下新的一条：12 时，b 变成 1", 13, "f-ink", anchor="start", weight=600)
    f.text(420, 312, "整个仿真器就是这四步转圈，直到日程表空了，或者到了规定的时间", 12.5, "f-ink2")
    return f


@fig("simulator_ring")
def ring():
    f = Fig(840, 196)
    n = f.gate("nand", 210, 62, s=1.35)
    i1 = f.gate("not", 370, 62, s=1.35)
    i2 = f.gate("not", 530, 62, s=1.35)
    f.wire((110, n["a"][1]), "h", n["a"][0], role="ctl", width=1.9)
    f.text(98, n["a"][1], "en", 14.5, "t-ctl", mono=True, weight=700, anchor="end")
    f.wire(n["o"], "h", i1["a"][0], role="data", width=1.9)
    f.wire(i1["o"], "h", i2["a"][0], role="data", width=1.9)
    f.wire(i2["o"], "h", 668, role="data", width=1.9, arrow=False)
    f.wire((640, i2["o"][1]), "v", 146, "h", 160, "v", n["b"][1], "h", n["b"][0], role="data", width=1.9)
    f.dot(640, i2["o"][1], "data", r=4)
    for x, s in ((321, "a"), (481, "b"), (616, "c")):
        f.text(x, 70, s, 14.5, "t-data", mono=True, weight=700)
    for g in (n, i1, i2):
        f.text(g["box"].cx, 48, "1 ns", 12, "f-ink2")
    f.text(400, 164, "绕一圈要 3 ns，而且正好取反一次；绕两圈才回到原来的值", 12.5, "f-ink2")
    f.text(420, 184, "en 为 0 时与非门固定输出 1，环停住；en 变成 1，它就自己振荡起来", 12.5, "f-ink2")
    return f


@fig("simulator_delta")
def delta():
    f = Fig(840, 330)
    f.wire((60, 46), "h", 800, role="ink", width=1.6)
    for x, s in ((90, "0"), (250, "10"), (770, "20")):
        f.line(x, 40, x, 52, role="ink", width=1.6)
        f.text(x, 28, s + " ns", 12.5, "f-ink", weight=650)
    f.raw('<path d="M250,54 L96,92 M250,54 L744,92" class="b-none s-gold" stroke-width="1.4" stroke-dasharray="5 4"/>')
    f.rect(96, 92, 648, 190, "f-gold", 12, 'stroke-width="1.3" opacity=".5"')
    f.text(420, 110, "把 10 ns 这一刻放大：时间没有动，事情分成一轮一轮地做", 13, "f-ink", weight=700)
    cols = [("第 1 轮", "s = 0", ["1", "0", "0", "1", "1"]), ("第 2 轮", "算 q、ns", ["0", "1", "0", "0", "1"]), ("第 3 轮", "算 y、p", ["0", "1", "1", "0", "0"]), ("第 4 轮", "算 y", ["0", "1", "1", "0", "1"])]
    names = ["s", "ns", "p", "q", "y"]
    val = {"第 1 轮": {"s": "0", "ns": "0", "p": "0", "q": "1", "y": "1"}, "第 2 轮": {"s": "0", "ns": "1", "p": "0", "q": "0", "y": "1"},
           "第 3 轮": {"s": "0", "ns": "1", "p": "1", "q": "0", "y": "0"}, "第 4 轮": {"s": "0", "ns": "1", "p": "1", "q": "0", "y": "1"}}
    new = {"第 1 轮": {"s"}, "第 2 轮": {"ns", "q"}, "第 3 轮": {"p", "y"}, "第 4 轮": {"y"}}
    for j, nme in enumerate(names):
        f.text(166, 166 + j * 22, nme, 13.5, "f-ink", mono=True, weight=700, anchor="end")
    for i, (t, what, _) in enumerate(cols):
        x = 184 + i * 140
        f.text(x + 50, 132, t, 12.5, "f-ink", weight=700)
        f.text(x + 50, 148, what, 11.5, "f-ink2")
        for j, nme in enumerate(names):
            v = val[t][nme]
            role = "hot" if nme == "y" and v == "0" else "data" if nme in new[t] else "io"
            f.raw(f'<rect x="{x}" y="{156 + j * 22}" width="100" height="20" rx="4" class="f-{role}" stroke-width="{1.6 if nme in new[t] else 0.8}"/>')
            f.text(x + 50, 166 + j * 22, v, 13, "f-ink", mono=True, weight=700 if nme in new[t] else 500)
        if i < 3:
            f.wire((x + 106, 210), "h", x + 136, role="gold", width=1.8)
    f.text(420, 302, "粗框是这一轮刚改的值。y 在第 3 轮掉到 0，第 4 轮又回到 1，波形文件里什么也看不到", 12.5, "f-ink2")
    f.text(420, 321, "因为波形只按时刻记账，每个时刻只记最后的值", 12.5, "f-ink2")
    return f


@fig("simulator_regions")
def regions():
    f = Fig(860, 396)
    f.group(14, 26, 832, 324, "时刻 T：时间停在这里，直到每个区都空", role="io", size=13)
    pre = f.box(30, 70, 104, 250, "", role="io")
    f.text(82, 92, "preponed", 12.5, "f-ink", mono=True, weight=700)
    f.text(82, 122, "什么都还没变", 11.5, "f-ink2")
    f.text(82, 160, "并发断言\n在这里采样", 12, "f-ink")
    act = f.box(168, 70, 200, 156, "", role="comb")
    f.text(268, 92, "active", 14, "f-ink", mono=True, weight=700)
    f.text(268, 116, "先跑谁，标准没有规定", 12, "t-hot", weight=650)
    f.text(268, 142, "= 赋值，assign", 12, "f-ink")
    f.text(268, 162, "算 <= 的右边", 12, "f-ink")
    f.text(268, 182, "$display", 12, "f-ink", mono=True)
    f.text(268, 204, "读到的寄存器都是旧值", 11.5, "f-ink2")
    ina = f.box(168, 262, 200, 58, "", role="ctl")
    f.text(268, 281, "inactive", 13.5, "f-ink", mono=True, weight=700)
    f.text(268, 302, "等 #0 的进程", 12, "f-ink")
    nba = f.box(410, 70, 128, 250, "", role="seq")
    f.text(474, 92, "NBA", 14, "f-ink", mono=True, weight=700)
    f.text(474, 126, "<= 的写入\n一起生效", 12.5, "f-ink")
    f.text(474, 176, "寄存器换成新值", 11.5, "f-ink2")
    f.text(474, 194, "又会叫醒别人", 11.5, "f-ink2")
    rea = f.box(574, 70, 118, 250, "", role="io")
    f.text(633, 92, "observed", 12.5, "f-ink", mono=True, weight=700)
    f.text(633, 116, "断言判对错", 12, "f-ink")
    f.line(588, 152, 678, 152, role="io", width=1)
    f.text(633, 176, "reactive", 12.5, "f-ink", mono=True, weight=700)
    f.text(633, 208, "断言的 else\nprogram 块", 12, "f-ink")
    pos = f.box(728, 70, 104, 250, "", role="mem")
    f.text(780, 92, "postponed", 12.5, "f-ink", mono=True, weight=700)
    f.text(780, 122, "什么都不再变", 11.5, "f-ink2")
    f.text(780, 154, "$strobe", 12, "f-ink", mono=True)
    f.text(780, 176, "$monitor", 12, "f-ink", mono=True)
    f.text(780, 204, "记波形", 12, "f-ink")
    f.wire((pre.x2, 148), "h", act.x, role="ink", width=1.8)
    f.wire((238, act.y2), "v", ina.y, role="ink", width=1.8)
    f.wire((298, ina.y), "v", act.y2, role="ink", width=1.8)
    f.text(230, 244, "空了", 11, "f-ink2", anchor="end")
    f.text(306, 244, "搬回来", 11, "f-ink2", anchor="start")
    f.wire((act.x2, 126), "h", nba.x, role="ink", width=1.8)
    f.text(389, 112, "空了", 11, "f-ink2")
    f.wire((nba.x, 200), "h", act.x2, role="hot", width=1.8)
    f.text(389, 216, "有新事", 11, "t-hot")
    f.wire((nba.x2, 148), "h", rea.x, role="ink", width=1.8)
    f.wire((rea.x2, 148), "h", pos.x, role="ink", width=1.8)
    f.wire((rea.cx, rea.y2), "v", 336, "h", 150, "v", 212, "h", act.x, role="hot", width=1.4, dash=True)
    f.wire((pos.cx, pos.y2), "v", 372, "h", 806, role="ink", width=1.8)
    f.text(720, 378, "时间往前走", 12.5, "f-ink", weight=650, anchor="end")
    f.text(30, 378, "红线：做完后面的区，又冒出新的事，就回到 active 再转一圈", 12.5, "f-ink2", anchor="start")
    return f


@fig("simulator_race")
def race():
    f = Fig(840, 296)
    for col, (title, first, second, see, got, role) in enumerate((
            ("先跑计数器", ("计数器", "看 en：0", "seq"), ("测试台", "en = 1", "ctl"), "计数器看到的是改之前的值", "这个沿不加", "io"),
            ("先跑测试台", ("测试台", "en = 1", "ctl"), ("计数器", "看 en：1", "seq"), "计数器看到的是改之后的值", "这个沿加 1", "hot"))):
        x = 24 + col * 412
        f.group(x, 28, 380, 208, title, role="io", size=13.5)
        f.text(x + 190, 58, "同一个上升沿，同一个 active 区", 12, "f-ink2")
        for k, (who, what, r) in enumerate((first, second)):
            bx = x + 30 + k * 176
            f.box(bx, 82, 144, 64, "", role=r)
            f.badge(bx, 82, str(k + 1), role=r)
            f.text(bx + 72, 102, who, 13.5, "f-ink", weight=700)
            f.text(bx + 72, 126, what, 13, "f-ink", mono=True, weight=600)
        f.wire((x + 176, 114), "h", x + 204, role="ink", width=1.8)
        f.text(x + 190, 176, see, 13, "f-ink")
        f.pill(x + 190, 208, got, role=role, size=13)
    f.text(420, 262, "两种次序都符合标准。en 从 1 变回 0 的那个沿也是一样，所以高一个周期可能被数 0 次、1 次或者 2 次", 12.5, "f-ink2")
    f.text(420, 282, "谁先谁后由仿真器自己定，所以换一个仿真器，结果就可能不同", 12.5, "f-ink2")
    return f


@fig("simulator_worlds")
def worlds():
    f = Fig(840, 350)
    f.text(420, 20, "mode 没有复位。真实的芯片上电后，它不是 0 就是 1", 14, "f-ink", weight=700)
    f.box(60, 44, 330, 66, "", role="mem")
    f.text(225, 66, "这颗芯片：mode = 0", 13.5, "f-ink", weight=700)
    f.text(225, 90, "每个周期加 1，5 个周期后 q = 5", 12.5, "f-ink2")
    f.box(450, 44, 330, 66, "", role="hot")
    f.text(615, 66, "那颗芯片：mode = 1", 13.5, "f-ink", weight=700)
    f.text(615, 90, "每个周期加 2，5 个周期后 q = 10", 12.5, "f-ink2")
    left, right, w = 60, 450, 330
    f.text(420, 132, "三种仿真各看见哪一种", 13, "f-ink", weight=650)

    def patch(x, y, w, role, name, how):
        f.raw(f'<rect x="{x}" y="{y}" width="{w}" height="54" rx="9" class="f-{role}" stroke-width="1.4" stroke-dasharray="6 4"/>')
        f.text(x + w / 2, y + 17, name, 13.5, "f-ink", weight=700)
        f.text(x + w / 2, y + 38, how, 12, "f-ink2")
    patch(left, 150, w, "mem", "RTL 仿真", "if (x) 走 else，只看见左边")
    f.text(right + 10, 177, "PASS：错误被藏起来了", 13, "t-hot", anchor="start", weight=700)
    patch(left, 216, 2 * w + 60, "gold", "门级仿真", "两种都有可能，所以 q 全是 x。FAIL：抓到了")
    patch(left, 282, w, "mem", "Verilator 随机初值，种子 4", "这一次落在左边：PASS")
    patch(right, 282, w, "hot", "Verilator 随机初值，种子 1、2、3", "落在右边：FAIL，抓到了")
    return f


@fig("simulator_two")
def two():
    f = Fig(840, 346)
    f.group(18, 28, 392, 262, "事件驱动：Icarus，还有你写的 minisim", role="comb", size=13)
    f.box(44, 58, 128, 168, "", role="gold")
    f.text(108, 78, "日程表和待办", 12.5, "f-ink", weight=700)
    for i, s in enumerate(("clk = 1", "q ← 4", "sum 重算", "…")):
        f.raw(f'<rect x="58" y="{94 + i * 31}" width="100" height="25" rx="5" class="f-paper" stroke-width="1.1"/>')
        f.text(108, 106.5 + i * 31, s, 12, "f-ink", mono=s.isascii())
    for i, (s, role) in enumerate((("进程 A", "seq"), ("进程 B", "seq"), ("进程 C", "comb"))):
        b = f.box(280, 66 + i * 54, 104, 38, s, role=role, size=13)
        f.wire((172, 108 + i * 32), "to", b.x - 2, b.cy, role="gold", width=1.5)
    f.text(214, 252, "边跑边查：谁变了，该叫醒谁", 12.5, "f-ink", weight=600)
    f.text(214, 274, "电路越忙越慢；不动的部分几乎不花时间", 12, "f-ink2")
    f.group(430, 28, 392, 262, "先编译再跑：Verilator", role="data", size=13)
    f.box(456, 58, 340, 168, "", role="data")
    f.text(474, 78, "每个上升沿调用一次：", 12.5, "f-ink", anchor="start", weight=700)
    for i, (code, note) in enumerate((("q_new = rst ? 0 : q + 1;", "先算好新值"), ("prev  = q;", "都读旧值"), ("q     = q_new;", "再换成新值"), ("sum   = q + prev;", "最后算组合逻辑"))):
        f.badge(484, 110 + i * 28, str(i + 1), role="data", r=9)
        f.text(504, 110 + i * 28, code.replace(" ", chr(160)), 12.5, "f-ink", anchor="start", mono=True)
        f.text(784, 110 + i * 28, note, 11.5, "t-data", anchor="end", weight=600)
    f.text(626, 252, "先后在编译时就排好了，运行时一口气算完", 12.5, "f-ink", weight=600)
    f.text(626, 274, "没有日程表，没有 x；编译成机器码", 12, "f-ink2")
    f.text(420, 316, "右边是 Verilator 给 count.sv 生成的 C++，只把名字改短，省掉了取低 4 位的那一步", 12.5, "f-ink2")
    f.text(420, 336, "次序要排得出来，才能这样做。组合环就排不出来", 12.5, "f-ink2")
    return f


@fig("simulator_stages")
def stages():
    f = Fig(840, 226)
    cols = [("编译", "读源文件，查语法", "syntax error", "少了分号、括号、end", "io"),
            ("展开", "例化每个模块，接线，算参数", "Unknown module type", "名字、端口、位宽、参数对不上", "ctl"),
            ("运行", "推进时间，执行进程", "FAIL · 挂住 · 没声音", "逻辑错；时钟没起来；没有结束", "data")]
    w, gap, x0 = 240, 36, 24
    for i, (name, what, err, why, role) in enumerate(cols):
        x = x0 + i * (w + gap)
        f.box(x, 22, w, 66, "", role=role)
        f.text(x + w / 2, 42, name, 16, "f-ink", weight=700)
        f.text(x + w / 2, 68, what, 12.5, "f-ink2")
        f.wire((x + w / 2, 88), "v", 118, role="hot", width=1.6)
        f.box(x, 122, w, 62, "", role="hot")
        f.text(x + w / 2, 141, err, 13, "t-hot", weight=700, mono=err.isascii())
        f.text(x + w / 2, 165, why, 12, "f-ink")
        if i < 2:
            f.wire((x + w + 3, 55), "h", x + w + gap - 3, width=2)
    f.text(420, 208, "越靠左的错越好找。最后那一种最难：程序没有报错，也没有结论", 12.5, "f-ink2")
    return f
