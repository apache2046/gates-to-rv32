"""uvm 一章的手绘图：零件对照、组件树、阶段、analysis port、寄存器模型的来回、撞在同一个沿上。"""
from figlib import Fig
from reg import fig


@fig("uvm_map")
def map_():
    f = Fig(840, 372)
    f.text(140, 16, "上一章手写的", 14, "f-ink", weight=700)
    f.text(430, 16, "UVM 里的", 14, "f-ink", weight=700)
    f.text(708, 16, "多给了什么", 14, "f-ink", weight=700)
    rows = [("case (name) 挑测试", "run_test()", "名字写在命令行上，不用对照表", "io"),
            ("fail() 数错误", "`uvm_error 和报告汇总", "分轻重、分详细程度、统一计数", "io"),
            ("env.new、env.run", "组件树和 phase", "谁先造、谁先跑，大家同一套次序", "io"),
            ("vif 一层层往下传", "uvm_config_db", "上层放，下层取，中间不用经手", "io"),
            ("换一张蓝图", "factory", "任何一处 create 都能换", "gold"),
            ("generator + mailbox", "sequence + sequencer", "能嵌套，能排队，能两侧一起指挥", "ctl"),
            ("in_driver、out_driver", "uvm_driver", "多了一句 item_done：做完了", "ctl"),
            ("monitor 的两个 mailbox", "analysis port", "几个听众都行，monitor 不用改", "data"),
            ("join_any 加看门狗", "objection + set_timeout", "人人都放手才结束", "io")]
    for i, (a, b, c, role) in enumerate(rows):
        y = 32 + i * 37
        l = f.box(18, y, 244, 30, a, role=role, size=12.8, weight=600)
        r = f.box(316, y, 228, 30, b, role=role, size=12.8, weight=650)
        f.wire(l.r, "h", r.x, role=role, width=2)
        f.text(562, y + 15, c, 12.3, "f-ink2", anchor="start")
    return f


@fig("uvm_tree")
def tree():
    f = Fig(840, 292)

    def node(x, y, w, name, typ, role="io"):
        b = f.box(x, y, w, 46, "", role=role, rx=8)
        f.text(b.cx, y + 15, name, 13, "f-ink", weight=700, mono=True)
        f.text(b.cx, y + 33, typ, 11.2, "f-ink2", mono=True)
        return b
    top = node(300, 8, 160, "uvm_test_top", "base_test", "gold")
    env = node(320, 84, 120, "env", "fifo_env")
    agt = node(170, 160, 130, "agt", "fifo_agent")
    sb = node(530, 160, 140, "sb", "fifo_scoreboard", "mem")
    cov = node(692, 160, 130, "cov", "fifo_cov", "gold")
    kids = [node(6 + k * 104, 236, 98, n, t, r) for k, (n, t, r) in enumerate((("in_sqr", "sequencer", "ctl"), ("in_drv", "in_driver", "ctl"), ("out_sqr", "sequencer", "ctl"), ("out_drv", "out_driver", "ctl"), ("mon", "monitor", "data")))]
    f.wire(top.b, "v", env.y, role="io", width=1.7, arrow=False)
    for b, y in ((agt, 145), (sb, 145), (cov, 145)):
        f.wire(env.b, "v", y, "h", b.cx, "v", b.y, role="io", width=1.7, arrow=False)
    for b in kids:
        f.wire(agt.b, "v", 221, "h", b.cx, "v", b.y, role="io", width=1.7, arrow=False)
    f.text(690, 28, "每个节点的全名就是一路走下来的名字：", 12, "f-ink2")
    f.text(690, 48, "uvm_test_top.env.agt.in_drv", 12.5, "f-ink", mono=True, weight=650)
    f.text(688, 258, "sequence 和 transaction 不在树上：\n用的时候造，用完就没了", 12, "f-ink2")
    return f


@fig("uvm_phases")
def phases():
    f = Fig(840, 250)
    cells = [("build", "造零件", "从上往下", "io", 110), ("connect", "接线", "从下往上", "io", 120), ("run", "", "", "ctl", 318), ("check", "查有没有剩下的", "从下往上", "mem", 122), ("report", "打印结论", "从下往上", "mem", 112)]
    x = 14
    for name, what, how, role, w in cells:
        b = f.box(x, 44, w, 116, "", role=role, rx=10)
        f.text(b.cx, 62, name + "_phase", 13, "f-ink", weight=700, mono=True)
        if name == "run":
            f.text(b.cx, 82, "全部组件同时跑，时间在走", 12, "f-ink2")
            for k, (n, d) in enumerate((("reset", "复位"), ("main", "送激励"), ("shutdown", "收尾"))):
                s = f.box(x + 10 + k * 101, 98, 96, 48, n, d, role="ctl", size=12.5, mono=True)
        else:
            f.text(b.cx, 100, what, 12.5, "f-ink")
            f.text(b.cx, 126, how, 12, "f-ink2")
        x += w + 10
    f.wire((14, 188), "h", 826, role="seq", width=1.8)
    f.text(134, 206, "时间停在 0", 12, "f-ink2")
    f.text(423, 206, "0 ns → 最后一个 objection 放下", 12, "f-ink2")
    f.text(712, 206, "时间不再走", 12, "f-ink2")
    f.text(420, 20, "每个组件在每个阶段里各写一个函数，什么时候调用它由 UVM 安排", 13, "f-ink", weight=600)
    f.text(420, 236, "不花仿真时间的几个阶段写成 function，run 和同时进行的小阶段写成 task", 12, "f-ink2")
    return f


@fig("uvm_analysis")
def analysis():
    f = Fig(840, 214)
    m = f.box(40, 70, 170, 66, "fifo_monitor", "ap.write(b)", role="data", size=14.5, mono=True)
    f.raw(f'<path d="M{m.x2 + 2},{m.cy} l13,-13 l13,13 l-13,13 z" class="f-data" stroke-width="1.5"/>')
    f.text(m.x2 + 15, m.cy + 28, "ap", 13, "t-data", mono=True, weight=700)
    for k, (name, what, role, dash) in enumerate((("fifo_scoreboard", "write：比对", "mem", False), ("fifo_cov", "write：采样", "gold", False), ("latency_sub", "write：你在练习里写", "ctl", True))):
        b = f.box(470, 14 + k * 66, 230, 50, name, what, role=role, size=14, mono=True, dash=dash)
        f.wire((m.x2 + 29, m.cy), "h", 370, "v", b.cy, "h", b.x, role="data", width=1.9, dash=dash)
    f.text(300, 86, "一次 write", 12, "t-data", weight=650)
    f.text(774, 40, "依次调用\n每一个听众", 12, "f-ink2")
    f.text(125, 160, "它不知道有几个听众，\n也不知道是谁", 12, "f-ink2")
    return f


@fig("uvm_regpath")
def regpath():
    f = Fig(840, 282)
    s = f.box(14, 24, 176, 54, "sequence", "regs.load.write(st, 20)", role="ctl", size=14)
    f.group(226, 14, 250, 180, "寄存器模型 tmr_regs", role="gold", size=12.5)
    mp = f.box(244, 34, 214, 40, "地址表：load 在 0x04", role="gold", size=12.8, weight=600)
    mi = f.box(244, 134, 214, 44, "镜像值：load = 0014", role="gold", size=12.8, weight=600)
    ad = f.box(510, 28, 112, 52, "adapter", "翻译成 bus_item", role="ctl", size=13.5)
    dr = f.box(656, 28, 170, 52, "sequencer、driver", "照常发出去", role="ctl", size=13.5)
    dut = f.box(686, 122, 110, 60, "DUT", "tmr.sv", role="comb", size=15)
    mo = f.box(656, 218, 170, 48, "monitor", "看见总线上写了什么", role="data", size=13.5)
    pr = f.box(420, 218, 170, 48, "predictor", "记下现在应当是几", role="mem", size=13.5)
    f.wire(s.r, "h", mp.x, role="ctl", width=2)
    f.wire(mp.r, "h", ad.x, role="ctl", width=2)
    f.wire(ad.r, "h", dr.x, role="ctl", width=2)
    f.wire(dr.b, "v", dut.y, role="data", bus=True)
    f.wire(dut.b, "v", mo.y, role="data", bus=True)
    f.wire(mo.l, "h", pr.x2, role="data", width=2)
    f.wire(pr.l, "h", mi.cx, "v", mi.y2, role="mem", width=2)
    f.text(106, 120, "以后再说\n“读出来和镜像比”，\n就知道该是多少", 12, "f-ink2")
    f.text(106, 240, "镜像不是照着发出去的更新，\n是照着总线上真正发生的更新", 12, "f-ink2")
    return f


@fig("uvm_race")
def race():
    f = Fig(840, 268)
    x, c = 230, 62
    f.wave(x, 14, "p" * 9, cell=c, h=22, role="seq", name="clk")
    f.wave(x, 52, "======...", cell=c, h=22, role="data", name="COUNT", labels=["4", "3", "2", "1", "0", "0"])
    f.wave(x, 90, "000010000", cell=c, h=20, role="data", name="数到头 hit_zero")
    f.wave(x, 128, "000010000", cell=c, h=20, role="ctl", name="软件写 1 清标志")
    f.wave(x, 174, "000001111", cell=c, h=20, role="mem", name="DONE，正确的")
    f.wave(x, 212, "000000000", cell=c, h=20, role="hot", name="DONE，错误 5")
    f.line(x + 5 * c, 6, x + 5 * c, 240, role="gold", width=2, dash=True)
    f.text(x + 5 * c, 254, "这个沿上，硬件要置 1，软件要清 0", 12.5, "t-gold", weight=650)
    return f
