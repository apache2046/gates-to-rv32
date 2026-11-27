"""第 19 章的手绘图：静态时序分析对一条路径算的三个量。"""
from figlib import Fig
from reg import fig


@fig("c19_slack")
def slack():
    f = Fig(800, 268)
    # the path itself
    a = f.reg(40, 26, 84, 56, "起点", "触发器", role="seq", size=13)
    cells = []
    for k, (x, w) in enumerate(((176, 96), (316, 76), (436, 116))):
        cells.append(f.box(x, 32, w, 44, f"单元 {k + 1}", role="comb", size=12.5))
    b = f.reg(604, 26, 84, 56, "终点", "触发器", role="seq", size=13)
    f.wire(a.r, "h", cells[0].x, role="data")
    f.wire(cells[0].r, "h", cells[1].x, role="data")
    f.wire(cells[1].r, "h", cells[2].x, role="data")
    f.wire(cells[2].r, "h", b.x, role="data")
    # time line
    x0, x1, y = 82, 742, 150
    segs = [("时钟到输出", 80, "seq"), ("单元 1", 124, "comb"), ("单元 2", 100, "comb"), ("单元 3", 152, "comb")]
    x = x0
    for name, w, role in segs:
        f.rect(x + 1, y, w - 2, 28, f"f-{role}", 5, 'stroke-width="1.4"')
        f.text(x + w / 2, y + 14, name, 11.5, "f-ink", weight=650)
        x += w
    arrive = x
    need = x1 - 66
    f.rect(arrive + 1, y, need - arrive - 2, 28, "f-mem", 5, 'stroke-width="1.4" stroke-dasharray="5 4"')
    f.text((arrive + need) / 2, y + 14, "余量", 12, "t-mem", weight=700)
    f.rect(need + 1, y, x1 - need - 2, 28, "f-ctl", 5, 'stroke-width="1.4"')
    f.text((need + x1) / 2, y + 14, "建立", 11.5, "f-ink", weight=650)
    for xe, lab, anchor in ((x0, "发射沿", "start"), (x1, "捕获沿", "end")):
        f.line(xe, 96, xe, y + 36, role="seq", width=1.6, dash=True)
        f.raw(f'<path d="M{xe - 6},{116} L{xe},{104} L{xe + 6},{116}" class="b-none s-seq" stroke-width="1.8"/>')
        f.text(xe, 130, lab, 11.5, "t-seq", weight=650, anchor=anchor, extra=f'dx="{10 if anchor == "start" else -10}"')
    f.brace(x0, arrive, y + 40, "到达时间：数据实际什么时候到", up=False, role="comb", size=12)
    f.brace(x0, need, y + 84, "要求时间：最晚什么时候必须到 = 时钟周期 − 建立时间", up=False, role="ctl", size=12)
    f.line(arrive, y - 6, arrive, y + 46, role="comb", width=1.3, dash=True)
    f.line(need, y - 6, need, y + 90, role="ctl", width=1.3, dash=True)
    return f
