"""《毕业设计与继续学习的路》（capstone）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("capstone_map")
def topics():
    """十一个题目（加一个备选），按方向和时间摆开"""
    f = Fig(860, 449)
    x0, cw = 112, 182
    cols = ["两三周", "一个月上下", "两个月", "一个学期"]
    lanes = [("A", "设计", 126, "comb"), ("B", "验证", 50, "gold"), ("C", "系统", 50, "mem"), ("D", "后端", 50, "seq"), ("E", "应用", 50, "data"), ("F", "电路板", 50, "ctl")]
    put = {
        "A": [(1, 0, "SDRAM 控制器", False), (1, 1, "L2 cache", False), (1, 2, "以太网 MAC（备选）", True), (2, 1, "F 扩展", False), (3, 1, "Sv32 MMU", False)],
        "B": [(0, 0, "riscv-formal 全过", False), (1, 0, "UVM 验证环境", False)],
        "C": [(0, 0, "RT-Thread / Zephyr", False), (3, 0, "双核 + MSI", False)],
        "D": [(1, 0, "做成一颗芯片", False)],
        "E": [(2, 0, "语言模型的矩阵引擎", False)],
        "F": [(1, 0, "把 G1 做出来", False)],
    }
    for k, t in enumerate(cols):
        f.text(x0 + k * cw + cw / 2, 18, t, 12.5, "f-ink2", weight=650)
    y = 34
    for key, zh, h, role in lanes:
        f.rect(12, y, 836, h, "f-io", 8)
        f.text(40, y + h / 2, key, 17, f"t-{role}", weight=800)
        f.text(78, y + h / 2, zh, 13, "f-ink", weight=650)
        for col, row, name, dash in put[key]:
            bx, by = x0 + col * cw + 8, y + 9 + row * 37
            f.box(bx, by, cw - 16, 32, name, role=role, size=12.5, dash=dash, rx=7)
        y += h + 7
    return f


@fig("capstone_plan")
def plan():
    """六周的计划：每个周末都有能演示的东西"""
    f = Fig(860, 262)
    weeks = [("第 1 周", "需求一页\n测试台先红", "ctl", "报告里写着\n缺什么"), ("第 2 周", "最窄的一条路\n从头通到尾", "hot", "一个用例\nPASS"),
             ("第 3 周", "加宽", "comb", "一半用例\nPASS"), ("第 4 周", "加宽", "comb", "全部用例\nPASS"),
             ("第 5 周", "考它：随机\n故意改坏", "gold", "改坏的\n都抓住了"), ("第 6 周", "量、写、讲", "data", "一张表\n一份说明")]
    w, gap = 122, 18
    prev = None
    for k, (t, what, role, demo) in enumerate(weeks):
        x = 20 + k * (w + gap)
        f.text(x + w / 2, 20, t, 12.5, "f-ink2", weight=650)
        b = f.box(x, 38, w, 70, what, role=role, size=13)
        if prev:
            f.wire(prev.r, "h", b.x)
        prev = b
        f.wire(b.b, "v", 150, role=role, dash=True)
        f.rect(x, 150, w, 56, "f-io", 8)
        f.text(x + w / 2, 178, demo, 12, "f-ink")
    f.text(430, 236, "下面一排：这个周末能给别人看什么。哪一周填不出来，说明那一周的事太大，要再切小", 12, "f-ink2")
    return f


@fig("capstone_roads")
def roads():
    """五条路，每条三步"""
    f = Fig(860, 402)
    rows = [("设计", "comb", ["挑 Ibex 的一个模块\n照文档自己重写一遍", "做完 A 类的一题\n放进整个系统", "给一个上游项目\n提一次有用的改动"]),
            ("验证", "gold", ["做完 B 类的一题", "把一份覆盖率计划\n从头收敛到底", "给公开的验证环境\n补一类测试"]),
            ("后端", "seq", ["拿自己的设计\n换一套流程再走一遍", "带上 SRAM\n每个 corner 都收敛", "交出去，等芯片回来\n自己点亮它"]),
            ("架构", "ctl", ["跟完一门\n体系结构课", "在模拟器里写一个\n预测器或预取器", "重现一篇论文里的\n一张图"]),
            ("固件", "mem", ["移植一个 RTOS", "OpenSBI 和引导程序\n跑在自己的核上", "给自己的外设\n写 Linux 驱动"])]
    f.box(14, 158, 118, 66, "一颗自己的核\n启动了 Linux", role="hot", size=13)
    f.text(73, 144, "你在这里", 13, "t-hot", weight=750)
    for i, (name, role, steps) in enumerate(rows):
        y = 14 + i * 77
        cy = y + 29
        f.wire((132, 191), "h", 156, "v", cy, "h", 182, role=role)
        f.text(204, cy, name, 14, f"t-{role}", weight=750)
        x, prev = 230, None
        for s in steps:
            b = f.box(x, y, 184, 58, s, role=role, size=12.5)
            if prev:
                f.wire(prev.r, "h", b.x, role=role)
            prev = b
            x += 208
    return f


@fig("capstone_req")
def requirement():
    """一条能检查的需求，拆成四块"""
    f = Fig(860, 176)
    parts = [("连续读 1 MiB，", 168, "comb", "条件", "什么情形下"), ("带宽不低于", 118, "io", "量什么", "看得见的一个量"),
             ("峰值的 70 %。", 142, "hot", "数字", "多少算过"), ("怎样检查：make bench，打印每个周期几个字节", 372, "gold", "办法", "一条命令，谁来跑都一样")]
    x = 30
    for text, w, role, name, why in parts:
        f.rect(x, 26, w - 4, 44, f"f-{role}", 7)
        f.text(x + (w - 4) / 2, 48, text, 13.5, "f-ink", weight=600)
        cx = x + (w - 4) / 2
        f.wire((cx, 70), "v", 104, role=role if role != "io" else None, arrow=False)
        f.text(cx, 118, name, 13.5, f"t-{role}" if role != "io" else "f-ink", weight=750)
        f.text(cx, 138, why, 11.5, "f-ink2")
        x += w
    f.text(430, 164, "四块里少了哪一块，两个人就会对“做到了没有”有两种看法", 12, "f-ink2")
    return f
