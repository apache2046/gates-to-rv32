"""handsoc 一章的手绘图。"""
from figlib import Fig
from reg import fig


# ───────────────────────── 一轮做哪几件事 ─────────────────────────
@fig("handsoc_loop")
def loop():
    f = Fig(860, 316)
    steps = [("起草", "工具的全局摆放，\n只要坐标", "io"), ("种时钟树", "门控单元\n就是树叶", "ctl"), ("搜索", "三千万步，\n线最短", "mem"), ("挑大小", "最小的，边沿\n不慢于 1.0 ns", "comb")]
    more = [("修 setup", "工具出主意，\n坐标不许动", "io"), ("加权", "余量少的线\n算得重一些", "ctl"), ("补 hold", "差多少\n补多少", "comb"), ("两样检查", "证明等价，再\n和 RTL 并排跑", "hot")]

    def step(x, y, title, sub, role):
        f.box(x, y, 156, 84, role=role)
        f.text(x + 78, y + 21, title, 14, "f-ink", weight=650)
        f.text(x + 78, y + 54, sub, 11.5, "f-ink2")

    for k, (a, b, r) in enumerate(steps):
        step(18 + 210 * k, 30, a, b, r)
        if k:
            f.wire((18 + 210 * k - 54, 72), "h", 18 + 210 * k, role="data", width=2)
    f.wire((804, 72), "h", 836, "v", 152, "h", 96, "v", 186, role="data", width=2)
    for k, (a, b, r) in enumerate(more):
        step(18 + 210 * k, 186, a, b, r)
        if k:
            f.wire((18 + 210 * k - 54, 228), "h", 18 + 210 * k, role="data", width=2)
    f.text(430, 298, "每一件以后都再搜索一遍，把刚加进去的单元挪到最顺的地方", 12.5, "f-ink2")
    return f
