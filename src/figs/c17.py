"""第 17、21 章的手绘图：芯片的一生、一个单元的几种视图、后端流程。"""
from figlib import Fig
from reg import fig


@fig("c17_life")
def life():
    f = Fig(800, 330)
    stages = [("立项", "为什么做", "gold"), ("定义", "做成什么样", "gold"), ("前端", "设计与验证", "comb"), ("后端", "物理设计", "ctl"),
              ("制造", "代工厂", "io"), ("封装测试", "封测厂", "io"), ("量产", "出货", "mem")]
    outs = ["MRD、PRD", "规格书\n架构、微架构", "RTL、网表\n验证报告", "版图\n（GDSII）", "晶圆", "成品芯片", ""]
    gates = ["立项评审", "规格冻结", "RTL 冻结", "流片\nTape-out", "回片", "点亮\n样片验证"]
    w, pitch, x0, y = 96, 111, 16, 70
    bs = []
    for k, (name, sub, role) in enumerate(stages):
        b = f.box(x0 + pitch * k, y, w, 52, name, sub, role=role, size=13.5)
        bs.append(b)
        if outs[k]:
            f.text(b.cx, y + 78, outs[k], 11, "f-ink2")
    f.text(8, y + 78, "产出", 10.5, "f-dim", anchor="start", weight=700)
    for k, (a, b) in enumerate(zip(bs, bs[1:])):
        f.wire(a.r, "h", b.x, role="ink")
        gx = (a.x2 + b.x) / 2
        f.line(gx, 34, gx, y + 22, role="hot", width=1.2, dash=True)
        f.text(gx, 22, gates[k], 10.5, "t-hot", weight=700)
    # which part this book covers
    f.brace(bs[2].x, bs[2].x2, 172, "第 0 – 15 章，第 18 – 20 章", up=False, role="comb")
    f.brace(bs[3].x, bs[3].x2, 172, "第 16、21 章（一部分）", up=False, role="ctl")
    # cost of a fix
    yb = 250
    f.raw(f'<path d="M{bs[0].x},{yb + 22} L{bs[-1].x2},{yb + 22} L{bs[-1].x2},{yb - 14} Z" class="f-hot" stroke-width="1" opacity=".5"/>')
    f.text(8, yb - 22, "这时候发现一处错，要付出什么", 11, "t-hot", anchor="start", weight=700)
    costs = ["改一行文档", "改规格，重新评审", "改 RTL，重跑回归", "重做一部分后端", "重新流片：\n几个月 + 一套光罩", "", "召回"]
    for k, c in enumerate(costs):
        if c:
            f.text(bs[k].cx, yb + 46, c, 10.5, "f-ink2")
    f.text(400, 318, "越往右，改动越贵。所以芯片项目把大量力气花在左边：需求写清楚，规格评审，流片之前把验证做完。", 11.5, "f-ink2")
    return f


@fig("c17_views")
def views():
    f = Fig(800, 292)
    cell = f.box(330, 96, 140, 70, "一个标准单元", "比如两输入与非门", role="comb", size=14)
    items = [("Liberty  .lib", "多大、多快、多费电、什么功能", "综合、时序分析", 40, 22, "ctl"),
             ("LEF  .lef", "外形多大、引脚在哪里", "布局布线", 40, 178, "ctl"),
             ("Verilog  .v", "行为模型", "门级仿真", 310, 204, "ctl"),
             ("SPICE  .spice", "里面的晶体管怎么连", "电路仿真、LVS", 570, 22, "ctl"),
             ("GDSII  .gds", "每一层上的每一个图形", "最终交给代工厂", 570, 178, "ctl")]
    for name, what, who, x, y, role in items:
        b = f.box(x, y, 190, 52, role="paper", rx=8)
        f.text(b.x + 12, b.y + 16, name, 12.5, "f-ink", anchor="start", mono=True, weight=700)
        f.text(b.x + 12, b.y + 36, what.replace("\n", "，"), 10.5, "f-ink2", anchor="start")
        f.text(b.cx, b.y2 + 12, "给 " + who + " 用", 10.5, f"t-{role}", weight=650)
        if b.cx < 300:
            f.wire((cell.x, cell.cy + (-14 if y < 100 else 14)), "h", 280, "v", b.cy, "h", b.x2, role="ink", width=1.3)
        elif b.cx > 500:
            f.wire((cell.x2, cell.cy + (-14 if y < 100 else 14)), "h", 520, "v", b.cy, "h", b.x, role="ink", width=1.3)
        else:
            f.wire(cell.b, "v", b.y, role="ink", width=1.3)
    f.text(400, 48, "同一个单元，五份文件，\n各说它的一个侧面", 12, "f-ink", weight=650)
    return f


@fig("c17_backend")
def backend():
    f = Fig(800, 300)
    steps = [("布图规划", "Floorplan"), ("布局", "Placement"), ("时钟树综合", "CTS"), ("布线", "Routing"), ("签核", "Sign-off")]
    notes = ["芯片多大，存储器和\n引脚放哪，电源怎么走", "每个标准单元\n摆进一排排的“行”里", "时钟从一个引脚出发，\n尽量同时到达每个触发器", "用金属线把引脚\n一根根连起来", "时序、DRC、LVS\n全部通过才能交"]
    pw, ph, pitch, x0, y0 = 132, 110, 156, 16, 56
    for k, ((name, en), note) in enumerate(zip(steps, notes)):
        x = x0 + pitch * k
        f.text(x + pw / 2, 26, name, 13, "f-ink", weight=700)
        f.text(x + pw / 2, 42, en, 10.5, "f-ink2", mono=True)
        f.rect(x, y0, pw, ph, "f-paper", 6, 'stroke-width="1.4"')
        if k < 4:
            f.wire((x + pw, y0 + ph / 2), "h", x + pitch, role="ink")
        # the same little die in every panel, with more of it filled in each time
        f.rect(x + 8, y0 + 8, 44, 34, "f-mem", 3, 'stroke-width="1.1"')                      # a memory macro
        f.text(x + 30, y0 + 25, "SRAM", 8.5, "t-mem", weight=700)
        rows = [y0 + 52 + 14 * r for r in range(4)]
        for ry in rows:
            f.line(x + 8, ry + 10, x + pw - 8, ry + 10, role="line", width=1)
        if k >= 1:
            import random
            rnd = random.Random(7)
            for ry in rows:
                cx = x + 10
                while cx < x + pw - 22:
                    cw = rnd.choice([8, 10, 14, 18])
                    ff = rnd.random() < .28
                    f.rect(cx, ry + 1, cw, 8, "f-seq" if ff else "f-comb", 1.5, 'stroke-width=".8"')
                    cx += cw + rnd.choice([2, 3, 6])
            for cx in (x + 62, x + 84, x + 106):
                f.rect(cx, y0 + 12, 12, 8, "f-comb", 1.5, 'stroke-width=".8"')
                f.rect(cx + 2, y0 + 28, 14, 8, "f-seq", 1.5, 'stroke-width=".8"')
        if k == 2:
            f.raw(f'<path d="M{x + pw / 2},{y0 + ph} V{y0 + 78} M{x + 30},{y0 + 78} H{x + pw - 30} M{x + 30},{y0 + 78} V{y0 + 58} M{x + pw - 30},{y0 + 78} V{y0 + 58} '
                  f'M{x + 18},{y0 + 58} H{x + 44} M{x + pw - 44},{y0 + 58} H{x + pw - 18}" class="b-none s-hot" stroke-width="1.8" stroke-linecap="round"/>')
        if k >= 3:
            f.raw(f'<path d="M{x + 16},{y0 + 60} V{y0 + 48} H{x + 70} V{y0 + 32} M{x + 40},{y0 + 74} H{x + 96} V{y0 + 20} M{x + 22},{y0 + 88} H{x + 118} V{y0 + 62} '
                  f'M{x + 60},{y0 + 102} V{y0 + 90} H{x + 110} M{x + 52},{y0 + 30} H{x + 62}" class="b-none s-ctl" stroke-width="1.1" stroke-linecap="round" opacity=".85"/>')
        if k == 4:
            f.raw(f'<path d="M{x + pw - 34},{y0 + 22} l8,9 l16,-18" class="b-none s-mem" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>')
        f.text(x + pw / 2, y0 + ph + 26, note, 10.5, "f-ink2")
    f.text(400, 232, "蓝色：组合逻辑单元　橙色：触发器　红色：时钟树　紫色：信号连线", 10.5, "f-ink2")
    f.wire((x0 + pitch * 4 + pw / 2, 248), "v", 268, "h", x0 + pitch + pw / 2, "v", 250, role="hot", dash=True, width=1.4)
    f.text(400, 284, "签核不过：回到前面某一步改（时序差一点 → 换单元、挪位置；差得多 → 回去改 RTL）。这个圈要转很多遍。", 11, "t-hot", weight=650)
    return f
