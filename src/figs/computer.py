"""computer 一章的图。"""
from __future__ import annotations

from pathlib import Path

from figlib import Fig
from reg import fig

FONT = Path(__file__).resolve().parents[2] / "computer/rtl/font.hex"


def glyph(ch: str) -> list[int]:
    rows = [int(v, 16) for v in FONT.read_text(encoding="utf-8").split()]
    return rows[ord(ch) * 16:ord(ch) * 16 + 16]


@fig("computer_two")
def two():
    """一颗芯片里住着两台机器"""
    f = Fig(850, 400)
    f.group(214, 34, 420, 336, "芯片：FPGA，或者自己的", role="io")
    f.group(232, 66, 184, 288, "电脑", role="comb")
    f.group(438, 66, 180, 288, "终端：另一台机器", role="mem")
    cpu = f.box(262, 92, 124, 48, "处理器", "RV32", role="comb")
    bus = f.box(262, 170, 124, 34, "总线", role="io")
    uart = f.box(262, 234, 124, 42, "串口", role="ctl")
    rest = f.box(262, 298, 124, 42, "灯、键、声音", "SPI、时钟", role="io", size=13)
    f.wire(cpu.b, "v", bus.y, both=True)
    f.wire(bus.b, "v", uart.y, both=True)
    f.wire((bus.x, bus.cy), "h", 246, "v", rest.cy, "h", rest.x, both=True)
    ears = f.box(468, 234, 120, 42, "收一个字节", role="ctl", size=13)
    brain = f.box(468, 170, 120, 40, "大脑", "认转义序列", role="ctl", size=13)
    cells = f.box(468, 116, 120, 34, "字符内存", role="mem", size=13)
    dots = f.box(468, 80, 120, 24, "字库、扫描", role="seq", size=12)
    f.wire(uart.r, "h", ears.x, role="data")
    f.text(427, 225, "TX", 12, "t-data", weight=700)
    f.wire(ears.t, "v", brain.y2, role="data")
    f.wire(brain.t, "v", cells.y2, role="data")
    f.wire(cells.t, "v", dots.y2, role="data")
    kbd = f.box(468, 298, 120, 42, "键盘接收器", role="ctl", size=13)
    f.wire((kbd.x, kbd.cy), "h", 427, "v", 264, "h", uart.x2, role="gold")
    f.text(412, 288, "RX", 12, "t-gold", weight=700, anchor="end")
    # 外面的东西
    mem = f.box(20, 86, 150, 62, "flash 和 PSRAM", "程序和内存", role="mem")
    card = f.box(20, 178, 150, 46, "存储卡", role="mem")
    usb = f.box(20, 254, 150, 62, "USB 线那头的电脑", "控制台、烧写", role="io", size=13)
    f.wire(mem.r, "h", 200, "v", bus.cy - 6, "h", bus.x, both=True)
    f.wire(card.r, "h", 200, "v", bus.cy + 7, "h", bus.x, both=True)
    f.wire((uart.x, uart.cy), "h", 186, "v", usb.cy, "h", usb.x2, both=True, role="data")
    vga = f.box(690, 70, 140, 46, "显示器", "VGA，8 根线", role="io")
    keys = f.box(690, 296, 140, 46, "键盘", "PS/2，两根线", role="io")
    f.wire(dots.r, "h", vga.x, role="data")
    f.wire(keys.l, "h", kbd.x2, role="gold")
    f.text(425, 388, "两台机器之间只有两根串口线。处理器不知道有屏幕，也不知道有键盘", 13, "f-ink2")
    return f


@fig("computer_pixel")
def pixel():
    """一个字符怎样变成点：A，第 5 条线"""
    f = Fig(850, 330)
    g, line = glyph("A"), 5
    f.text(20, 20, "字符内存里的一格", 13, "f-ink", anchor="start", weight=650)
    f.cells(20, 36, ["0", "7", "4", "1"], cw=34, h=34, role="mem", size=15)
    f.text(54, 88, "颜色", 12, "f-ink2")
    f.text(122, 88, "字符 A", 12, "f-ink2")
    f.box(250, 30, 150, 60, "字库", "128 个字 × 16 条线", role="mem")
    f.wire((160, 53), "h", 250, role="data")
    f.text(204, 40, "41", 13, "t-data", mono=True)
    f.text(204, 82, f"第 {line} 条线", 12, "f-ink2")
    row = f"{g[line]:08b}"
    f.wire((400, 60), "h", 462, role="data")
    f.text(585, 20, f"这条线的 8 个点：{row}", 13, "f-ink", weight=650)
    f.reg(462, 36, 246, 48, role="seq")
    for k, b in enumerate(row):
        f.text(462 + 15 + k * 31, 58, b, 15, "f-ink" if b == "1" else "f-dim", mono=True, weight=700 if b == "1" else None)
    f.wire((708, 60), "h", 762, role="gold")
    f.text(735, 44, "每拍 1 个", 11.5, "t-gold")
    f.text(800, 60, "颜色 7", 13, "f-ink")
    f.text(585, 104, "移位寄存器：每个周期往左挪一位，最左边那位选字色还是底色", 12, "f-ink2")
    # 下面：放大的字形，和八个周期的分工
    x0, y0, s = 40, 126, 12
    for y, v in enumerate(g):
        for x in range(8):
            on = v >> (7 - x) & 1
            f.rect(x0 + x * s, y0 + y * s, s - 1, s - 1, ("b-data" if y == line else "b-ink") if on else "b-none s-io", rx=2)
    f.rect(x0 - 5, y0 + line * s - 2, 8 * s + 9, s + 3, "b-none s-data", rx=3)
    f.text(x0 + 8 * s + 14, y0 + line * s + 5, "←  现在扫到这条线", 12, "t-data", anchor="start")
    f.text(280, 150, "一个字宽 8 个点，也就是 8 个时钟周期。字符内存只有一个读口，", 13, "f-ink", anchor="start")
    f.text(280, 171, "这 8 个周期这样分：", 13, "f-ink", anchor="start")
    who = [("0", "读字符", "data"), ("1", "查字库", "data"), ("2", "装进去", "data"), ("3", "", "io"), ("4", "处理器", "comb"), ("5", "", "io"), ("6", "", "io"), ("7", "", "io")]
    for k, (n, t, role) in enumerate(who):
        b = f.box(280 + k * 68, 196, 62, 44, t, role=role, size=13, dash=not t)
        f.text(b.cx, 252, n, 12, "f-ink2", mono=True)
    f.text(552, 284, "处理器想直接看字符内存，等到第 4 拍，借读口用一下。画面一个点也不会少。", 12.5, "f-ink2")
    return f


@fig("computer_chips")
def chips():
    """同一个封装、两颗芯片，同一片 flash"""
    f = Fig(850, 250)
    flash = f.box(20, 92, 150, 66, "一片 flash", "同样的内容", role="mem")
    foot = f.group(330, 22, 500, 206, "同一块板上的同一个位置：QFN-48，7 × 7 毫米", role="io")
    a = f.box(360, 52, 210, 146, role="comb")
    b = f.box(596, 52, 210, 146, role="seq")
    for box, name, lines in ((a, "F：FPGA", ("RV32I，没有中断", "12.5 MHz", "片上内存 128 KB", "今天就买得到")), (b, "C：自己的芯片", ("RV32IMAC，中断、cache", "25 MHz", "内存是 8 MB 的 PSRAM", "能跑 Linux"))):
        f.text(box.cx, 74, name, 15, "f-ink", weight=700)
        for k, t in enumerate(lines):
            f.text(box.cx, 102 + k * 23, t, 13, "f-ink2")
    f.wire(flash.r, "h", foot.x, both=True, role="data")
    f.text(250, 108, "六根线", 12.5, "t-data")
    f.text(250, 144, "焊哪一颗，", 12.5, "f-ink2")
    f.text(250, 162, "软件自己看铭牌", 12.5, "f-ink2")
    return f

