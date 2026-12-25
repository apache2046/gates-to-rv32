"""第 board 章（上板与板上调试）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("board_layers")
def layers():
    f = Fig(860, 270)
    f.group(150, 20, 690, 226, "ulx3s.sv：每块板子自己的一层，只管引脚和 PLL", role="hot")
    f.group(330, 56, 490, 174, "soc_fpga.sv：装整个系统的板子共用，管复位和波特率", role="ctl")
    f.box(560, 96, 240, 112, "soc_top", "和仿真用的是同一份，一个字不改", role="comb", size=15)
    pll = f.box(176, 84, 118, 48, "PLL", "25 → 40 MHz", role="gold", size=14)
    por = f.box(352, 84, 130, 48, "上电复位", "等锁定，再数 4 096 拍", role="seq", size=13)
    f.wire((40, 108), "h", pll.x, role="data")
    f.text(74, 92, "晶振", 12.5, "f-ink", weight=700)
    f.wire(pll.r, "h", por.x, role="data")
    f.text(311, 96, "clk", 11.5, "t-data", mono=True, weight=700)
    f.wire(por.r, "h", 560, role="ctl")
    f.text(522, 94, "rst", 11.5, "t-ctl", mono=True, weight=700)
    f.wire((40, 160), "h", 560, role="data", both=True)
    f.text(74, 146, "USB 串口", 12.5, "f-ink", weight=700)
    f.wire((40, 192), "h", 560, role="data", both=True)
    f.text(74, 178, "按键、灯", 12.5, "f-ink", weight=700)
    f.text(240, 212, "低电平点亮的灯、\n按下是 0 的键，在这里反过来", 12, "t-hot")
    return f


@fig("board_load")
def load():
    f = Fig(860, 262)
    pc = f.box(20, 70, 120, 90, "电脑", "位流、程序", role="data", size=15)
    f.group(196, 26, 640, 200, "板子", role="io")
    usb = f.box(220, 70, 130, 90, "USB 芯片", "下载器 + 串口", role="ctl", size=14)
    fpga = f.box(500, 52, 160, 126, "", role="comb", size=16)
    f.text(580, 84, "FPGA", 16, "f-ink", weight=700)
    f.text(580, 116, "配置在 SRAM 里", 12, "f-ink2")
    f.text(580, 134, "断电就空了", 12, "f-ink2")
    fl = f.box(716, 70, 104, 90, "flash", "断电也在", role="mem", size=15)
    f.wire(pc.r, "h", usb.x, role="data", both=True)
    f.text(180, 100, "USB", 11.5, "t-data", weight=700)
    f.wire((usb.x2, 92), "h", fpga.x, role="hot", width=2.2)
    f.text(425, 78, "① 直接写进 SRAM，快", 12, "t-hot", weight=650)
    f.wire((usb.x2, 146), "h", fpga.x, role="data", both=True)
    f.text(425, 160, "串口：程序和打印", 12, "t-data", weight=650)
    f.wire((285, 160), "v", 204, "h", 768, "v", fl.y2, role="mem", width=2.2)
    f.text(520, 192, "② 写进 flash，慢一些", 12, "t-mem", weight=650)
    f.wire((fl.x, 100), "h", fpga.x2, role="mem", width=2.2)
    f.text(688, 88, "③ 上电时", 11.5, "t-mem", weight=650)
    f.text(430, 248, "调试的时候走 ①，写坏了拔掉重来；定下来了再走 ②，以后每次上电自己走 ③", 12.5, "f-ink2")
    return f


@fig("board_la")
def la():
    f = Fig(860, 290)
    f.text(20, 20, "一块环形的 RAM，一直在记，旧的被新的盖掉", 13, "f-ink", weight=700, anchor="start")
    x0, w = 40, 26
    for i in range(30):
        role = "io" if i < 12 else "hot" if i == 12 else "data"
        f.rect(x0 + i * w, 44, w - 3, 30, f"f-{role}", 4, 'stroke-width="1.2"')
    f.text(x0 + 12 * w + 11, 59, "T", 13, "t-hot", mono=True, weight=700)
    f.brace(x0, x0 + 12 * w - 3, 82, "触发之前", up=False, role="io", size=13)
    f.brace(x0 + 12 * w, x0 + 30 * w - 3, 82, "POST 个：从触发的那一个算起", up=False, role="data", size=13)
    f.text(x0 + 6 * w, 126, "事情是怎样走到这一步的", 12, "f-ink2")
    f.text(x0 + 21 * w, 126, "接下来发生了什么", 12, "f-ink2")
    a = f.box(40, 176, 124, 54, "32 根探头", "先寄存一拍", role="data", size=13.5)
    b = f.box(220, 176, 150, 54, "比较", "MASK、VALUE、EDGE", role="ctl", size=13.5)
    c = f.box(426, 176, 150, 54, "再记 POST 个就停", role="hot", size=13.5)
    d = f.box(632, 176, 190, 54, "软件慢慢读，串口送走", "la_dump() → la2vcd.py", role="mem", size=13.5)
    f.wire(a.r, "h", b.x, role="data")
    f.wire(b.r, "h", c.x, role="ctl")
    f.wire(c.r, "h", d.x, role="hot")
    f.text(398, 162, "成立", 12, "t-ctl", weight=650)
    f.text(430, 266, "采样用全速，从串口送走慢三万倍：RAM 在中间隔开了两种速度", 12.5, "f-ink2")
    return f


@fig("board_loader")
def loader():
    f = Fig(860, 300)
    for x, t, s in ((170, "电脑：upload.py", "data"), (690, "芯片：启动 ROM", "mem")):
        f.box(x - 100, 14, 200, 34, t, role=s, size=14)
        f.line(x, 48, x, 286, role="io", width=1.3, dash=True)
    rows = [(76, 1, "U U U U …　一直敲门", "data"), (112, 0, "boot: serial　?", "mem"), (150, 1, "四个字的头：RV32、多长、从哪里开始、校验和", "data"), (186, 1, "程序，一个字一个字", "data"), (224, 0, "ok　或者 bad checksum，再来一个 ?", "mem"), (262, 0, "程序自己的输出", "comb")]
    for y, right, t, role in rows:
        a, b = (170, 690) if right else (690, 170)
        f.wire((a, y), "h", b, role=role, width=2)
        f.text(430, y - 11, t, 12.5, f"t-{role}", weight=650)
    f.text(778, 76, "复位后等\n一百个字符的时间", 11.5, "f-ink2")
    f.text(778, 236, "跳进 RAM", 11.5, "f-ink2")
    return f
