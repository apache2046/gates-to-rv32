"""打样、焊接与上电一章的手绘图。颜色：电源 hot，时钟和复位 seq，存储 mem，外面的世界 io，芯片 comb，表笔 data。"""
from figlib import Fig
from reg import fig


# ───────────────────────── 1 曲线的四段 ─────────────────────────
@fig("bringup_curve")
def curve():
    f = Fig(860, 350)
    x = [70, 232, 398, 560, 720]                                                # 四段的分界
    y = {"25": 268, "160": 172, "190": 152, "217": 132, "246": 110}
    names = [("升温", "gold"), ("恒温", "seq"), ("回流", "hot"), ("冷却", "data")]
    for k, (name, role) in enumerate(names):
        f.rect(x[k], 44, x[k + 1] - x[k], 224, f"f-{role}", 0, 'opacity="0.38"')
        f.text((x[k] + x[k + 1]) / 2, 28, name, 15, f"t-{role}", weight=700)
    f.line(70, 268, 736, 268, role="ink", arrow=True)
    f.text(748, 268, "时间", 12, "f-ink2", anchor="start")
    f.raw('<path d="M70,268 L232,172 L398,152 C430,132 452,110 486,110 C520,110 540,124 560,142 L700,258" class="b-none s-ink" stroke-width="3" stroke-linejoin="round"/>')
    f.line(70, y["217"], 744, y["217"], role="hot", dash=True)
    f.text(748, y["217"], "217 °C 熔化", 12, "t-hot", anchor="start")
    for t, v in (("25 °C", 268), ("160", 172), ("190", 152)):
        f.text(62, v, t, 11.5, "f-ink2", anchor="end")
    f.dot(486, 110, "hot", 4)
    f.text(486, 92, "峰值 228 – 262 °C", 12.5, "t-hot", weight=650)
    f.raw('<path d="M430,206 H548" class="b-none s-hot" stroke-width="1.5"/><path d="M430,200 v12 M548,200 v12" class="b-none s-hot" stroke-width="1.5"/>')
    f.text(489, 222, "液态 30 – 120 秒", 12, "t-hot")
    f.text(181, 253, "每秒不超过 3 °C", 12, "f-ink")
    f.text(315, 206, "全板拉平", 12, "f-ink")
    f.text(667, 152, "每秒不超过 6 °C", 12, "f-ink")
    why = [("水和溶剂慢慢走掉", "太快：锡膏溅开，陶瓷电容裂"), ("助焊剂化开氧化膜", "太短：各处冷热不匀，立碑"), ("锡熔化，沾上两边", "太凉：虚焊。太热：零件受伤"), ("凝固", "太慢：晶粒粗，焊点脆")]
    for k, (good, bad) in enumerate(why):
        cx = (x[k] + x[k + 1]) / 2
        f.text(cx, 296, good, 12.5, "f-ink", weight=600)
        f.text(cx, 330, bad.replace("：", "：\n", 1) if len(bad) < 13 else bad[:3] + "\n" + bad[3:], 11.5, "f-ink2")
    return f


# ───────────────────────── 2 三个挡位 ─────────────────────────
@fig("bringup_meter")
def meter():
    f = Fig(860, 256)
    cases = [("直流电压挡", "hot", "板子自己有电", "表里只有一只 10 MΩ 的电阻，\n旁观，几乎不碰这块板", "10 MΩ", "V"),
             ("电阻挡", "data", "板子必须断电", "表送出一点点电流，看两头几伏。\n电压很低，芯片里的二极管不会通", "小电流", "Ω"),
             ("二极管挡", "seq", "板子必须断电", "表送 1 mA，最多给到 3 V。\n二极管通了，读出它的压降", "1 mA", "D")]
    for k, (name, role, when, what, inside, kind) in enumerate(cases):
        x = 4 + 288 * k
        f.rect(x, 4, 276, 248, "f-paper", 10)
        f.text(x + 138, 26, name, 15.5, weight=700)
        f.pill(x + 138, 52, when, role="hot" if kind == "V" else "io", size=11.5)
        m = f.rect(x + 20, 76, 104, 92, f"f-{role}", 9, 'stroke-width="1.5"')
        f.text(x + 72, 94, "表", 12.5, "f-ink2")
        if kind == "V":
            f.rect(x + 62, 108, 20, 40, "f-box", 2, 'stroke-width="1.4"')
            f.text(x + 92, 128, "10\nMΩ", 11.5, "f-ink2", anchor="start")
            f.line(x + 72, 108, x + 72, 102, role="ink")
            f.line(x + 72, 148, x + 72, 154, role="ink")
        else:
            f.raw(f'<circle cx="{x + 72}" cy="128" r="17" class="f-box" stroke-width="1.5"/>')
            f.wire((x + 72, 139), "v", 117, role=role, width=2)
            f.text(x + 95, 128, inside, 11, "f-ink2", anchor="start") if kind == "D" else f.text(x + 72, 156, inside, 11, "f-ink2")
        b = f.box(x + 182, 76, 80, 92, "板子", None, role="comb", size=14)
        f.line(m.x2, 94, b.x, 94, role="hot", width=2.4)
        f.line(m.x2, 150, b.x, 150, role="ink", width=2.4)
        f.text(x + 153, 84, "红", 11, "t-hot")
        f.text(x + 153, 162, "黑", 11, "f-ink")
        f.text(x + 138, 222, what, 12.5, "f-ink", lh=1.6)
    return f


# ───────────────────────── 3 从旁边溜进来的电 ─────────────────────────
@fig("bringup_ghost")
def ghost():
    f = Fig(860, 274)
    f.line(40, 40, 800, 40, role="hot", width=4)
    f.text(40, 20, "+3V3 的铜", 13, "t-hot", anchor="start", weight=650)
    chip = f.rect(250, 92, 420, 172, "f-comb", 12, 'stroke-width="1.6"')
    f.text(chip.x2 - 14, 246, "计数器 U2", 14, "f-ink2", anchor="end", weight=650)
    f.line(290, 134, 640, 134, role="hot", width=3)                                 # 芯片里面的电源
    f.text(304, 156, "芯片里面的电源：低半伏", 13, "t-hot", anchor="start", weight=650)
    # 16 号脚：没有焊上
    f.line(330, 40, 330, 58, role="hot", width=2.4)
    f.raw('<path d="M320,58 h20 M320,76 h20" class="b-none s-ink" stroke-width="2.4"/>')
    f.line(330, 76, 330, 134, role="hot", width=2.4)
    f.text(316, 67, "没有焊上", 12, "t-hot", anchor="end", weight=650)
    f.text(338, 86, "16", 11.5, "f-ink2", anchor="start")
    # 7、9、10 号脚：直接接在电源上的输入，经过保护二极管
    for px, n in ((500, "7"), (560, "9"), (620, "10")):
        f.line(px, 40, px, 196, role="hot", width=2)
        f.text(px + 6, 86, n, 11.5, "f-ink2", anchor="start")
        f.raw(f'<path d="M{px},196 h-26 v-18" class="b-none s-hot" stroke-width="2"/>')
        f.raw(f'<path d="M{px - 34},178 h16 l-8,-13 z" class="b-hot"/><path d="M{px - 34},164 h16" class="b-none s-hot" stroke-width="2.2"/>')
        f.wire((px - 26, 164), "v", 137, role="hot", width=2)
    f.text(700, 178, "三只输入脚本来就\n接在电源上，电从\n保护二极管溜进去", 12.5, "f-ink", anchor="start", lh=1.5)
    f.line(690, 178, 604, 178, role="io", width=1)
    f.text(60, 150, "该走的路断了", 13, "f-ink", anchor="start", weight=650)
    f.text(60, 172, "16 号脚浮在焊盘上", 12, "f-ink2", anchor="start")
    f.text(60, 190, "头发丝那么远", 12, "f-ink2", anchor="start")
    f.line(290, 134, 290, 210, role="hot", width=1.6)
    f.box(262, 210, 116, 34, "计数电路", None, role="seq", size=13)
    f.text(392, 228, "照样在数", 12.5, "t-mem", anchor="start", weight=650)
    return f


# ───────────────────────── 4 先后次序 ─────────────────────────
@fig("bringup_order")
def order():
    f = Fig(860, 190)
    steps = [("看", "少了、反了、\n连了的零件", "io"), ("量电阻", "断着电，每路\n电源对地", "data"), ("限流通电", "电流、三路\n电源", "hot"), ("时钟、复位", "示波器看一眼\n晶振", "seq"),
             ("USB、flash", "电脑看得见它，\nflash 会报名字", "io"), ("烧写", "位流进去，\nDONE 灯亮", "mem"), ("自检", "程序开始\n自己说话", "comb")]
    w = 106
    for k, (name, what, role) in enumerate(steps):
        x = 6 + k * 124
        b = f.box(x, 22, w, 54, name, None, role=role, size=15)
        f.badge(x + 4, 22, str(k + 1), role=role, r=10)
        f.text(x + w / 2, 108, what, 12, "f-ink2")
        if k:
            f.wire((x - 18, b.cy), "h", x - 2, role="ink")
    f.brace(6, 6 + 2 * 124 - 18, 140, "", up=False, role="data")
    f.text(115, 168, "没有通过电，\n错了也不会烧东西", 12, "f-ink")
    f.brace(6 + 2 * 124, 6 + 6 * 124 - 18, 140, "", up=False, role="hot")
    f.text(493, 168, "哪一步不对，就停在哪一步：\n后面的都要靠它", 12, "f-ink")
    f.brace(6 + 6 * 124, 6 + 7 * 124 - 18, 140, "", up=False, role="comb")
    f.text(803, 168, "板子能说话了，\n让它自己查", 12, "f-ink")
    return f


# ───────────────────────── 5 探头是一只铃 ─────────────────────────
@fig("bringup_bell")
def bell():
    f = Fig(860, 196)
    f.group(16, 20, 214, 166, "板子", role="comb")
    f.group(306, 20, 338, 166, "探头", role="data")
    f.box(40, 76, 72, 54, "信号", "沿很陡", role="comb", size=14)
    f.line(112, 60 + 28, 150, 88, role="ink", width=2)
    f.rect(150, 78, 48, 20, "f-box", 2, 'stroke-width="1.5"')
    f.text(174, 66, "驱动器和电阻", 11.5, "f-ink2")
    f.line(198, 88, 470, 88, role="data", width=2)
    f.text(268, 76, "针尖", 11.5, "f-ink2")
    f.line(470, 88, 470, 108, role="data", width=2)
    f.raw('<path d="M450,108 h40 M450,118 h40" class="b-none s-data" stroke-width="3"/>')
    f.text(500, 113, "输入电容 10 pF", 12.5, "f-ink", anchor="start", weight=600)
    f.line(470, 118, 470, 160, role="data", width=2)
    f.line(470, 160, 392, 160, role="data", width=2)
    f.raw('<path d="M392,160 a11,11 0 0 0 -22,0 a11,11 0 0 0 -22,0 a11,11 0 0 0 -22,0 a11,11 0 0 0 -22,0" class="b-none s-hot" stroke-width="2.6"/>')
    f.text(382, 134, "地线：每毫米约 1 nH", 12.5, "t-hot", weight=600)
    f.line(304, 160, 76, 160, role="ink", width=2)
    f.line(76, 160, 76, 130, role="ink", width=2)
    f.text(150, 148, "地", 11.5, "f-ink2")
    f.wire((470, 60), "h", 700, role="data")
    f.line(470, 60, 470, 88, role="data", width=2)
    f.box(704, 40, 132, 44, "屏幕", "画的是电容上的电压", role="io", size=13.5)
    f.text(770, 128, "电感和电容串在一起，\n推一下，就来回晃：\n一只铃", 12.5, "f-ink", lh=1.5)
    return f
