"""小电脑 G1 的原理图：一张 A2 图纸，十二个框，一个框一块功能，一个函数画一个框。

坐标的单位是格（2.54 mm），y 朝下，从框的左上角算起；框放在图纸的哪里，写在最后的 schematic() 里。
芯片（U1）每只引脚接什么，直接读 computer/pins.csv，全书只有这一张引脚表。
数值来自各个器件的数据手册，要紧的在旁边写了理由。
"""
import csv

from lib import kicad
from lib.draw import Sheet

PINS = kicad.FLOW.parents[1] / "computer" / "pins.csv"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
BUTTON, LED = "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", "LED_SMD:LED_0603_1608Metric"
HEAD = "Connector_PinHeader_2.54mm:PinHeader_{}_P2.54mm_Vertical"
TP = "TestPoint:TestPoint_Pad_D1.5mm"
SMALL = {"ref_at": (1.2, -0.5), "value_at": (1.2, 0.5)}        # 竖着的小器件：位号和值写在右边


def chip() -> dict:
    """U1 有四个单元，画在两个框里，参数一样。"""
    with open(PINS, encoding="utf-8") as f:
        nets = {r["pin"]: r["net"] for r in csv.DictReader(f)}
    nets["15"] = "SCK_U1"                              # 出了引脚先过电阻 R50，后面才是 QSPI_SCK
    return {"lib_id": "FPGA_Lattice:ICE40UP5K-SG48ITR", "value": "ICE40UP5K-SG48I", "nets": nets}


def test_points(s: Sheet, items, x, y, step, rot, **kw) -> None:
    """一排测试点：板上的一块圆焊盘，给表笔用。不用买器件。"""
    for i, (ref, net) in enumerate(items):
        s.part(ref, "Connector:TestPoint", x + i * step, y, rot=rot, value="TestPoint", fp=TP,
               nets={1: net}, bom=False, show_value=False, **kw)


# ---- 电源 ------------------------------------------------------------------------------------
def supply(s: Sheet) -> None:
    s.frame("supply", 0, 0, 76, 50, "电源：从 USB 插座到 3.3 V")
    pins = {"A5": "CC1", "B5": "CC2", "A8": "NC", "B8": "NC", "SH": "GND"}
    pins.update({p: "GND" for p in ("A1", "A12", "B1", "B12")},
                **{p: "VBUS" for p in ("A4", "A9", "B4", "B9")})
    pins.update(A6="USB_DP", B6="USB_DP", A7="USB_DM", B7="USB_DM")
    s.part("J1", "Connector:USB_C_Receptacle_USB2.0_16P", 8, 14, value="USB-C", nets=pins,
           fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12")
    s.wire("J1.A7", (16, 13), (16, 14))                # 插头正反都能插：D+、D− 在插座里各有两只脚
    s.wire("J1.B7", (19.5, 14))
    s.wire("J1.A6", (19.5, 15))
    s.wire("J1.B6", (16, 16), (16, 15))
    s.label("USB_DM", 19.5, 14, "left")
    s.label("USB_DP", 19.5, 15, "left")
    s.wire((8, 23), (10, 23), (10, 24))
    s.flag("GND", 10, 24, down=True)
    # 两个 5.1 kΩ 各接一只 CC 脚：告诉对方“我要 5 V”。只用一个，有一半的线不供电
    s.r("R1", "5.1k", 25, 12.5, "CC1", "GND")
    s.r("R2", "5.1k", 21, 13.5, "CC2", "GND")
    s.wire("J1.A5", (25, 10), "R1.1")
    s.wire("J1.B5", (21, 11), "R2.1")
    # 保护、保险丝
    s.part("U10", "Power_Protection:USBLC6-2SC6", 37, 14, ref_at=(1.4, -1.9), value_at=(1.4, 2.7),
           nets={1: "USB_DM", 2: "GND", 3: "USB_DP", 4: "USB_DP", 5: "VBUS", 6: "USB_DM"})
    s.r("F1", "0.75A", 43, 8, "VBUS", "+5V", rot=90, lib="Device:Polyfuse",
        fp="Fuse:Fuse_1206_3216Metric_Pad1.42x1.75mm_HandSolder")
    s.wire("J1.A4", "F1.1")
    s.flag("VBUS", 18, 8)
    s.label("VBUS", 22, 8)
    s.wire("U10.5", (37, 8))
    s.c("C1", "100n", 29.5, 10.5, "VBUS")
    s.wire((29.5, 8), "C1.1")
    s.wire("F1.2", (50, 8))
    s.rail("+5V", 47, 8)
    s.flag("+5V", 50, 8)
    test_points(s, [("TP1", "+5V"), ("TP2", "+3V3_IN"), ("TP3", "+3V3"), ("TP4", "+1V2")],
                55, 9, 4, 180, ref_at=(0.7, 1.3))
    test_points(s, [("TP5", "GND"), ("TP6", "GND")], 70.5, 9, 3, 0, ref_at=(0.7, -1.3))

    # 5 V -> 1.2 V
    s.part("U6", "Regulator_Linear:TLV75712PDBV", 22, 27,
           nets={1: "+5V", 2: "GND", 3: "+5V", 4: "NC", 5: "+1V2"})
    s.c("C2", "4.7u", 15, 28.5, "+5V", fp=C0805)
    s.c("C3", "4.7u", 29, 28.5, "+1V2")
    s.wire("U6.1", (15, 26), "C2.1")
    s.wire("U6.3", (17, 27), (17, 26))
    s.rail("+5V", 15, 26)
    s.wire("U6.5", (29, 26), "C3.1")
    s.rail("+1V2", 29, 26)
    s.text("USB 规定：5 V 上的电容不超过 10 µF（4.7 + 1 + 0.1 + 0.1）。\n"
           "芯片规定：先有 1.2 V，后有 3.3 V；每毫秒最多升 10 V。\n"
           "所以 3.3 V 经过开关 U8：1.2 V 到了才接通，C6 让它慢慢升。", 37, 23)

    # 5 V -> 3.3 V，一直有电，给 USB 桥；再经过开关，给其余的一切
    s.part("U5", "Regulator_Linear:TLV75533PDRV", 22, 41,
           nets={1: "+3V3_IN", 2: "NC", 3: "GND", 4: "+5V", 5: "NC", 6: "+5V", 7: "GND"})
    s.c("C4", "1u", 15, 42.5, "+5V")
    s.c("C5", "1u", 28, 42.5, "+3V3_IN")
    s.wire("U5.6", (15, 40), "C4.1")
    s.wire("U5.4", (17, 41), (17, 40))
    s.rail("+5V", 15, 40)
    s.part("U8", "Power_Management:TPS22917DBV", 40, 41,
           nets={1: "+3V3_IN", 2: "GND", 3: "+1V2", 4: "CT", 5: "NC", 6: "+3V3"})
    s.wire("U5.1", "U8.1")
    s.wire((28, 40), "C5.1")
    s.rail("+3V3_IN", 30, 40)
    s.c("C6", "1n", 32, 41, "+3V3_IN", "CT", lib="Device:C_Small", ref_at=(-0.8, -0.45, "left"),
        value_at=(-0.8, 0.45, "left"))
    s.wire((32, 40), "C6.1")
    s.wire("U8.4", (34, 41), (34, 42), "C6.2")
    s.wire("U8.3", (35, 42), (35, 45), (33, 45))
    s.rail("+1V2", 33, 45)
    s.c("C7", "10u", 49, 42.5, "+3V3", fp=C0805)
    s.wire("U8.6", (49, 40), "C7.1")
    s.rail("+3V3", 49, 40)
    s.r("R3", "1k", 60, 38.5, "+3V3", "PWR_A")
    s.part("D2", "Device:LED", 60, 43, rot=90, value="green", fp=LED, nets={1: "GND", 2: "PWR_A"},
           ref_at=(1.6, -0.45), value_at=(1.6, 0.45))
    s.wire("R3.2", "D2.2")
    s.view("supply_socket", 0, 2, 28, 26, "USB-C 插座", hide=(13, 23.5, 28, 26))
    s.view("supply_protect", 28, 5, 52, 19, "保护和保险丝")
    s.view("supply_1v2", 12, 22.5, 33, 34, "5 V 变成 1.2 V")
    s.view("supply_3v3", 12, 36.5, 54, 48, "5 V 变成 3.3 V，再经过开关")


def chip_power(s: Sheet) -> None:
    s.frame("chip_power", 0, 0, 62, 32, "芯片的电源脚：每只一个 100 nF，每种电压再加 4.7 µF")
    s.part("U1", x=8, y=14, unit=4, ref_at=(2.4, 1), value_at=(2.4, 2), **chip())
    s.wire("U1.5", (8, 8))
    s.rail("+1V2", 8, 8)
    s.wire("U1.24", (7, 9), (4, 9), (4, 8))
    s.rail("+3V3", 4, 8)
    s.wire("U1.29", (9, 9), (19, 9))                   # 锁相环的电源：100 Ω 和电容把噪声挡在外面
    s.c("C8", "100n", 15, 11.5, "+1V2_PLL")
    s.c("C9", "4.7u", 19, 11.5, "+1V2_PLL")
    s.wire((15, 9), "C8.1")
    s.wire((19, 9), "C9.1")
    s.r("R4", "100", 22.5, 9, "+1V2_PLL", "+1V2", rot=90)
    s.wire((19, 9), "R4.1")
    s.wire("R4.2", (26, 9), (26, 8))
    s.rail("+1V2", 26, 8)
    s.label("+1V2_PLL", 10, 9)
    s.caps([("C10", "100n"), ("C11", "100n"), ("C12", "4.7u")], 34, 11.5, "+1V2")
    s.caps([("C13", "100n"), ("C14", "100n"), ("C15", "100n"), ("C16", "100n"), ("C17", "4.7u"),
            ("C18", "4.7u")], 6, 25, "+3V3")


def chip_pins(s: Sheet) -> None:
    s.frame("chip_pins", 0, 0, 36, 83, "芯片的三排引脚")
    s.part("U1", x=24, y=16, unit=1, **chip())
    s.part("U1", x=24, y=43, unit=2, **chip())
    s.part("U1", x=24, y=70, unit=3, ref_at=(-3, 6.7), value_at=(-3, 7.7), **chip())


# ---- 存储 ------------------------------------------------------------------------------------
def memory(s: Sheet) -> None:
    s.frame("memory", 0, 0, 62, 43, "flash 和 PSRAM 共用五根线，片选各一根")
    bus = {2: "QSPI_IO1", 3: "QSPI_IO2", 4: "GND", 5: "QSPI_IO0", 6: "QSPI_SCK", 7: "QSPI_IO3",
           8: "+3V3"}
    s.part("U2", "Memory_Flash:W25Q128JVS", 17, 12, value="W25Q128JVSIQ",
           nets={1: "FLASH_CS_N", **bus},
           fp="Package_SO:SOIC-8_5.3x5.3mm_P1.27mm")
    s.part("U3", "Memory_RAM:APS6404L-3SQRx-SN", 39, 12, value="APS6404L-3SQR-SN",
           nets={1: "PSRAM_CS_N", **bus})
    s.caps([("C19", "100n"), ("C20", "1u")], 52, 9, "+3V3")
    # 时钟线在源头串一个电阻。FPGA 的输出太快，没有它，PSRAM 那一头冲过头 0.7 – 0.8 V，手册只许 0.5 V（见 pcb/si）
    s.r("R50", "10", 53, 18, "SCK_U1", "QSPI_SCK", rot=90)
    s.text("紧靠 U1；换成自己的芯片时焊 0 Ω", 47, 21)
    pull_ups = (("R5", "FLASH_CS_N"), ("R6", "PSRAM_CS_N"), ("R7", "QSPI_SCK"), ("R8", "QSPI_IO2"),
                ("R9", "QSPI_IO3"))
    for i, (ref, net) in enumerate(pull_ups):          # IO0、IO1 不能上拉：PSRAM 上电时要看到低电平
        x = 5 + 11 * i
        s.r(ref, "10k", x, 27, "+3V3", net)
        s.wire(f"{ref}.2", (x, 30), (x + 7, 30))
        s.label(net, x + 7, 30, "left")
    test_points(s, [("TP7", "QSPI_SCK"), ("TP8", "FLASH_CS_N"), ("TP9", "PSRAM_CS_N")], 10, 36, 15,
                270,
                ref_at=(1.9, 0))
    test_points(s, [("TP10", "QSPI_IO0"), ("TP11", "QSPI_IO1"), ("TP12", "QSPI_IO2"),
                    ("TP13", "QSPI_IO3")],
                10, 40, 15, 270, ref_at=(1.9, 0))
    s.view("memory_chips", 3, 3, 47.8, 20, "flash 和 PSRAM")
    s.view("memory_clock", 46, 14.5, 62, 22, "时钟线的源端电阻")
    s.view("memory_pulls", 3, 21.5, 57, 32, "上拉电阻")


# ---- USB 桥 ----------------------------------------------------------------------------------
UNUSED = (22, 26, 27, 28, 29, 30, 32, 33, 34, 36, 40, 41, 43, 44, 45, 46, 48, 52, 53, 54, 55, 57,
          58, 59, 60,
          61, 62, 63)                                  # FT2232HL 不用的脚；没有接 EEPROM，它就用出厂的设置


def bridge(s: Sheet) -> None:
    s.frame("bridge", 0, 0, 110, 58, "USB 桥：通道 B 是控制台，通道 A 烧写 flash；中间隔着 U9，只有复位的时候接通")
    nets = {n: "NC" for n in UNUSED}
    nets.update({n: "GND" for n in (1, 5, 10, 11, 13, 15, 25, 35, 47, 51)})
    nets.update({n: "+3V3_IN" for n in (20, 31, 42, 50, 56)}, **{})
    nets.update({n: "VCORE" for n in (12, 37, 49, 64)})
    nets.update({2: "OSCI", 3: "OSCO", 4: "VPHY", 6: "USB_REF", 7: "USB_DM", 8: "USB_DP", 9: "VPLL",
                 14: "USB_RST_N", 16: "A_SCK", 17: "A_MOSI", 18: "A_D2", 19: "A_TMS", 21: "A_CS_N",
                 23: "DONE", 24: "RST_N", 38: "B_TXD", 39: "B_RXD"})
    s.part("U4", "Interface_USB:FT2232HL", 31, 31, nets=nets)
    # 上面：照数据手册的图，两只模拟电源脚各经过一个磁珠
    for ref, y, net, x in (("FB1", 4, "VPLL", 27), ("FB2", 8, "VPHY", 26)):
        s.part(ref, "Device:FerriteBead", 13, y, rot=90, value="120R", nets={1: "+3V3_IN", 2: net},
               fp="Inductor_SMD:L_0603_1608Metric")
        s.wire(f"{ref}.1", (9, y))
        s.rail("+3V3_IN", 9, y)
        s.wire(f"{ref}.2", (x, y), f"U4.{9 if net == 'VPLL' else 4}")
        s.label(net, 17, y)
        s.flag(net, 23, y)                             # 磁珠后面的电也是从 +3V3_IN 来的，ERC 看不出
    for pin, x in ((12, 29), (37, 30), (64, 31), (20, 33), (31, 34), (42, 35), (56, 36)):
        s.wire(f"U4.{pin}", (x, 7.5))
    s.wire((29, 7.5), (31, 7.5))
    s.wire((30, 7.5), (30, 4.5))
    s.label("VCORE", 30, 4.5, "down")
    s.wire((33, 7.5), (36, 7.5))
    s.rail("+3V3_IN", 34.5, 7.5)
    # 左边
    s.c("C21", "4.7u", 12, 16.5, "VCORE")              # 它自己的 1.8 V：手册要求至少 3.3 µF
    s.wire("U4.49", (12, 14), "C21.1")
    s.label("VCORE", 13, 14)
    s.r("R10", "12k 1%", 5, 27.5, "USB_REF", "GND")
    s.wire("U4.6", (5, 25), "R10.1")
    s.r("R11", "1k", 15.5, 27, "+3V3_IN", "USB_RST_N", rot=90)
    s.wire("R11.2", "U4.14")
    s.rail("+3V3_IN", 14, 27, "left")
    s.done.add(("R11", "1"))
    s.part("Y2", "Device:Crystal_GND24", 15, 45, rot=270, value="12MHz", ref_at=(1.9, -0.5),
           value_at=(1.9, 0.5), fp="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm_HandSoldering",
           nets={1: "OSCI", 3: "OSCO", 2: "GND", 4: "GND"})
    s.wire("U4.2", (15, 43), "Y2.1")
    s.wire("U4.3", (15, 47), "Y2.3")
    s.c("C33", "33p", 10, 43, "GND", "OSCI", rot=90)
    s.c("C34", "33p", 10, 47, "GND", "OSCO", rot=90)
    s.wire("C33.2", (15, 43))
    s.wire("C34.2", (15, 47))
    s.wire("C33.1", (6, 43), (6, 48))
    s.wire("C34.1", (6, 47))
    s.wire("Y2.2", (6, 45))
    s.done.add(("Y2", "4"))
    s.rail("GND", 6, 48)
    for pin, x in ((10, 25), (1, 27), (5, 28), (11, 29), (15, 30), (25, 31), (35, 32), (47, 33),
                   (51, 34)):
        s.wire(f"U4.{pin}", (x, 54))
    s.wire((25, 54), (34, 54))
    s.rail("GND", 30, 54)
    # 右边：通道 A 的四根线，各过一路缓冲
    gate = {"lib_id": "74xx:74LVC125", "value": "SN74LVC125APWR",
            "fp": "Package_SO:TSSOP-14_4.4x5mm_P0.65mm", "ref_at": (-0.4, -1.9),
            "show_value": False,
            "nets": {1: "RST_N", 2: "A_SCK", 3: "QSPI_SCK", 4: "RST_N", 5: "A_MOSI", 6: "QSPI_IO0",
                     7: "GND", 8: "FLASH_CS_N", 9: "A_CS_N", 10: "RST_N", 11: "A_MISO",
                     12: "QSPI_IO1",
                     13: "RST_N", 14: "+3V3"}}
    for unit, y, oe, mirror in ((1, 12, 1, ""), (2, 17, 4, ""), (4, 22, 13, "y"),
                                (3, 28.5, 10, "")):
        s.part("U9", x=68, y=y, unit=unit, mirror=mirror, **gate)
        s.wire(f"U9.{oe}", (72, y + 2.5))
        s.label("RST_N", 72, y + 2.5, "left")
    s.wire("U4.16", "U9.2")
    s.label("A_SCK", 57, 12)
    s.wire("U4.17", (53, 13), (53, 17), "U9.5")
    s.label("A_MOSI", 57, 17)
    s.r("R13", "1k", 55, 22, "A_D2", "A_MISO", rot=90)
    s.wire("U4.18", (51, 14), (51, 22), "R13.1")
    s.wire("R13.2", "U9.11")
    s.label("A_MISO", 58, 22)
    s.wire("U4.21", (49, 16), (49, 28.5), "U9.9")
    s.label("A_CS_N", 50, 28.5)
    s.r("R14", "10k", 61, 26, "+3V3_IN", "A_CS_N")
    s.wire("R14.2", (61, 28.5))
    # 通道 B：1 kΩ 串在线里，因为桥比芯片先有电
    s.r("R12", "1k", 48, 33.5, "B_RXD", "UART_TX", rot=90)
    s.r("R16", "1k", 48, 30, "B_TXD", "UART_RX", rot=90)
    s.wire("U4.38", "R16.1")
    s.wire("R16.2", (54, 30))
    s.label("UART_RX", 54, 30, "left")
    s.wire("U4.39", (45, 31), (45, 33.5), "R12.1")
    s.wire("R12.2", (54, 33.5))
    s.label("UART_TX", 54, 33.5, "left")
    # 去耦
    s.caps([("C25", "100n"), ("C26", "100n"), ("C27", "100n"), ("C28", "100n"), ("C29", "4.7u")],
           60, 40, "+3V3_IN")
    s.caps([("C22", "100n"), ("C23", "100n"), ("C24", "100n")], 87, 40, "VCORE")
    s.caps([("C30", "4.7u"), ("C31", "100n")], 60, 50, "VPLL")
    s.caps([("C32", "4.7u"), ("C35", "100n")], 73, 50, "VPHY")
    s.part("U9", x=91, y=50, unit=5, **{**gate, "ref_at": (2.3, -0.5), "value_at": (2.3, 0.5),
                                        "show_value": True})
    s.caps([("C36", "100n")], 103, 50, "+3V3")
    s.r("R15", "10k", 84, 47.5, "+3V3", "UART_RX")
    s.wire("R15.2", (84, 51), (80.5, 51))
    s.label("UART_RX", 80.5, 51)
    s.view("bridge_supply", 0, 1.5, 40, 20, "桥的电源")
    s.view("bridge_left", 0, 20, 42, 57, "USB、参考电阻、晶振")
    s.view("bridge_buffer", 38, 9.5, 82, 35, "两个通道和缓冲器")
    s.view("bridge_caps", 57, 35, 110, 57, "桥的去耦电容")


# ---- 时钟、复位、准备好了 --------------------------------------------------------------------
def clock_reset(s: Sheet) -> None:
    s.frame("clock_reset", 0, 0, 84, 24, "时钟、复位、“准备好了”")
    s.part("Y1", "Oscillator:ASE-xxxMHz", 11, 12, value="25MHz", ref_at=(1.2, -2.7),
           value_at=(1.2, 2.7),
           fp="Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm_HandSoldering",
           nets={1: "+3V3", 2: "GND", 3: "CLK_OSC", 4: "+3V3"})
    s.wire("Y1.1", (5, 12), (5, 10))
    s.rail("+3V3", 5, 10)
    s.r("R17", "33", 18.5, 12, "CLK_OSC", "CLK25", rot=90)
    s.wire("Y1.3", "R17.1")
    s.wire("R17.2", (24, 12))
    s.label("CLK25", 24, 12, "left")
    s.caps([("C37", "100n"), ("C38", "100n")], 28, 12, "+3V3")
    s.part("U7", "small_computer:APX803S-SA", 42, 13, value="APX803S-29SA", ref_at=(0.6, -2.7),
           value_at=(0.6, 2.7),
           nets={1: "GND", 2: "RST_N", 3: "+3V3"})
    s.r("R18", "10k", 48, 10, "+3V3", "RST_N")
    s.part("SW6", "Switch:SW_Push", 53, 16, rot=90, value="RESET", fp=BUTTON,
           nets={1: "GND", 2: "RST_N"}, **SMALL)
    s.wire("U7.2", (57, 13))
    s.wire((48, 13), "R18.2")
    s.wire((53, 13), "SW6.2")
    s.label("RST_N", 57, 13, "left")
    s.r("R19", "2.2k", 65, 13.5, "+3V3", "DONE")       # 数据手册的公式：10 kΩ 跟不上配置时钟
    s.r("R20", "10k", 70, 16.5, "DONE", "DONE_G", rot=90)      # 把晶体管栅极的电容和 DONE 隔开
    s.part("Q3", "Transistor_FET:BSS138", 76, 16.5, value="BSS138",
           nets={1: "DONE_G", 2: "GND", 3: "DONE_K"},
           fp="Package_TO_SOT_SMD:SOT-23", ref_at=(2.2, -0.5), value_at=(2.2, 0.5))
    s.part("D3", "Device:LED", 77, 11, rot=90, value="green", fp=LED,
           nets={1: "DONE_K", 2: "DONE_A"},
           ref_at=(1.6, -0.45), value_at=(1.6, 0.45))
    s.r("R21", "1k", 77, 6.5, "+3V3", "DONE_A")
    s.wire("R21.2", "D3.2")
    s.wire("D3.1", "Q3.3")
    s.wire("R20.2", "Q3.1")
    s.wire("R20.1", (60, 16.5))
    s.wire((65, 16.5), "R19.2")
    s.label("DONE", 60, 16.5)
    s.view("clock", 3, 5, 35, 19, "时钟")
    s.view("reset", 37, 5, 59, 22, "复位")
    s.view("done", 59, 2, 84, 22, "“准备好了”")


# ---- 插座 ------------------------------------------------------------------------------------
def vga(s: Sheet) -> None:
    s.frame("vga", 0, 0, 56, 26, "VGA：每种颜色两位，两个电阻加显示器里的 75 Ω 就是数模转换器")
    ground = {n: "GND" for n in (5, 6, 7, 8, 10, "SH")}
    s.part("J2", "Connector:DE15_Socket_HighDensity_MountingHoles", 38, 14, value="VGA",
           ref_at=(-1.5, -7.6), value_at=(1.2, -7.6),
           fp="small_computer:DSUB-15-HD_HOAUC_HYC06-HDR15B-060",
           nets={1: "VGA_RED", 2: "VGA_GREEN", 3: "VGA_BLUE", 13: "HSYNC", 14: "VSYNC",
                 4: "NC", 9: "NC", 11: "NC", 12: "NC", 15: "NC", **ground})
    refs = iter(range(22, 28))
    #   颜色  网络           插座的脚  两个电阻的行  从哪一行转弯  在哪一行进插座
    for color, name, pin, rows, turn, out in (("R", "VGA_RED", 1, (5, 8), 8, 10),
                                              ("G", "VGA_GREEN", 2, (12, 15), 12, 12),
                                              ("B", "VGA_BLUE", 3, (19, 22), 19, 14)):
        for bit, y, ohm in ((1, rows[0], "390"), (0, rows[1], "820")):
            ref = f"R{next(refs)}"
            s.r(ref, ohm, 18, y, f"VGA_{color}{bit}", name, rot=90)
            s.wire(f"{ref}.2", (22, y))
        s.wire((22, rows[0]), (22, rows[1]))
        s.wire((22, turn), (29, turn), "v", (29, out), f"J2.{pin}")
    s.label("VGA_RED", 23, 8)
    s.label("VGA_GREEN", 23, 12)
    s.label("VGA_BLUE", 23, 19)
    for pin, y in ((6, 9), (7, 11), (8, 13), (10, 17), (5, 18)):
        s.wire(f"J2.{pin}", (34, y))
    s.wire((34, 9), (34, 19))
    s.rail("GND", 34, 19)
    s.r("R28", "100", 45, 14, "HSYNC", "VGA_HS", rot=90)
    s.r("R29", "100", 45, 18, "VSYNC", "VGA_VS", rot=90)
    s.wire("J2.13", "R28.1")
    s.wire("J2.14", (42.5, 16), (42.5, 18), "R29.1")


def keyboard(s: Sheet) -> None:
    s.frame("keyboard", 0, 0, 48, 26, "键盘：线是 5 V 的，芯片只受得了 3.3 V")
    s.part("J3", "small_computer:PS2_Socket", 37, 14, value="KEYBOARD",
           nets={1: "KBD_DAT", 2: "NC", 3: "GND", 4: "+5V", 5: "KBD_CLK", 6: "NC", "SH": "GND"})
    rows = (("Q1", 9, "PS2_CLK", "KBD_CLK", "R30", "R32"), ("Q2", 19, "PS2_DAT", "KBD_DAT", "R31",
                                                            "R33"))
    for q, y, low, high, r_low, r_high in rows:
        s.part(q, "Transistor_FET:BSS138", 18, y, rot=90, mirror="y", value="BSS138",
               ref_at=(1.2, 0.6), value_at=(1.2, 1.5), fp="Package_TO_SOT_SMD:SOT-23",
               nets={1: "+3V3", 2: low, 3: high})
        s.r(r_low, "10k", 13, y - 2.5, "+3V3", low)
        s.r(r_high, "4.7k", 24, y - 2.5, "+5V", high)
        s.wire(f"{q}.2", (13, y - 1), f"{r_low}.2", (5, y - 1))
        s.wire(f"{r_high}.2", (24, y - 1))
        s.label(low, 5, y - 1)
        s.wire(f"{q}.1", (18, y + 3), (14.5, y + 3))
        s.rail("+3V3", 14.5, y + 3)
    s.wire("Q1.3", (29, 8), (29, 13), "J3.5")
    s.wire("Q2.3", (30, 18), (30, 14), "J3.1")
    s.wire("J3.4", (32, 11))
    s.rail("+5V", 32, 11)
    s.wire("J3.3", (32, 16), (32, 18))
    s.wire("J3.SH", (32, 17))
    s.rail("GND", 32, 18)
    s.caps([("C39", "100n")], 44.5, 20, "+5V")


def card(s: Sheet) -> None:
    s.frame("card", 0, 0, 53, 26, "存储卡：只用一根数据线（SPI 方式），不用的线也要上拉")
    s.part("J4", "Connector:Micro_SD_Card_Det2", 31, 15, value="microSD",
           fp="Connector_Card:microSD_HC_Molex_104031-0811",
           nets={1: "SD_DAT2", 2: "SD_CS_N", 3: "SD_MOSI", 4: "+3V3", 5: "SD_SCK", 6: "GND",
                 7: "SD_MISO", 8: "SD_DAT1",
                 9: "NC", 10: "NC", "SH": "GND"})
    for ref, pin, x, net in (("R34", 1, 18, "SD_DAT2"), ("R35", 2, 14, "SD_CS_N"),
                             ("R36", 3, 10, "SD_MOSI"),
                             ("R37", 7, 6, "SD_MISO"), ("R38", 8, 2, "SD_DAT1")):
        s.r(ref, "10k", x, 6.5, "+3V3", net)
        s.wire(f"{ref}.2", "v", f"J4.{pin}")
    s.label("SD_CS_N", 15, 12)
    s.label("SD_MOSI", 15, 13)
    s.label("SD_MISO", 15, 17)
    s.caps([("C40", "10u", C0805), ("C41", "100n")], 43, 12, "+3V3")


def sound(s: Sheet) -> None:
    s.frame("sound", 0, 0, 52, 20, "声音：把脉冲滤成波形，再隔掉直流；接音箱，不能直接推耳机")
    s.r("R39", "470", 11, 9, "AUDIO", "SND_P", rot=90)
    s.r("R40", "220", 17, 12.5, "SND_P", "GND")
    s.c("C42", "47n", 22, 12.5, "SND_P")
    s.c("C43", "10u", 28.5, 9, "SND_P", "SND_OUT", rot=90, fp=C0805)
    s.r("R41", "10k", 33, 12.5, "SND_OUT", "GND")
    s.wire("R39.2", "C43.1")
    s.wire((17, 9), "R40.1")
    s.wire((22, 9), "C42.1")
    s.part("J5", "Connector_Audio:AudioJack4", 45, 7, mirror="y", value="LINE OUT",
           ref_at=(1.3, -2), value_at=(1.3, 3.8),
           fp="small_computer:Jack_3.5mm_SHOUHAN_PJ-320D",
           nets={"T": "SND_OUT", "R1": "SND_OUT", "R2": "GND", "S": "GND"})
    s.wire("C43.2", "J5.T")
    s.wire("J5.R1", (42, 8), (42, 9))
    s.wire((33, 9), "R41.1")
    s.wire("J5.R2", (42, 7), (42, 6))
    s.wire("J5.S", (38.5, 6))
    s.rail("GND", 38.5, 6)


# ---- 按键和灯、扩展口 ------------------------------------------------------------------------
def buttons(s: Sheet) -> None:
    s.frame("buttons", 0, 0, 76, 23, "五个按键，一个三色灯")
    for i, (key, word) in enumerate((("UP", "上"), ("DOWN", "下"), ("LEFT", "左"), ("RIGHT", "右"),
                                     ("A", "A"))):
        x, net = 4 + 10.5 * i, f"BTN_{key}_N"
        s.r(f"R{42 + i}", "10k", x, 7.5, "+3V3", net)
        s.part(f"SW{1 + i}", "Switch:SW_Push", x, 14, rot=90, value=word, fp=BUTTON,
               nets={1: "GND", 2: net}, **SMALL)
        s.c(f"C{44 + i}", "100n", x + 3.5, 14, net)
        s.wire(f"R{42 + i}.2", f"SW{1 + i}.2")
        s.wire((x, 10.5), (x + 9.5, 10.5))
        s.wire((x + 3.5, 10.5), f"C{44 + i}.1")
        s.label(net, x + 9.5, 10.5, "left")
    s.part("D1", "small_computer:XL-5050RGBC", 69, 13, value="RGB", ref_at=(-3, -3.5),
           value_at=(-3, 3.6),
           nets={1: "LED_B", 2: "LED_R", 3: "LED_G", 4: "+3V3", 5: "+3V3", 6: "+3V3"})
    for ref, ohm, y, k, pin in (("R47", "100", 11, "B", 1), ("R48", "470", 13, "R", 2),
                                ("R49", "100", 15, "G", 3)):
        s.r(ref, ohm, 62.5, y, f"LED_{k}_N", f"LED_{k}", rot=90, ref_at=(-1.7, -0.7),
            value_at=(0.3, -0.7))
        s.wire(f"{ref}.2", f"D1.{pin}")
    for pin, y in ((6, 11), (5, 13), (4, 15)):
        s.wire(f"D1.{pin}", (74, y))
    s.wire((74, 15), (74, 10))
    s.rail("+3V3", 74, 10)
    s.view("button", 2.5, 3, 14, 20, "一个按键", hide=(12.7, 11.2, 14, 20))
    s.view("rgb", 56, 6, 76, 18, "三色灯")


def expansion(s: Sheet) -> None:
    s.frame("expansion", 0, 0, 76, 24, "扩展口、外接编程器、调试用的跳线")
    two = {"lib_id": "Connector_Generic:Conn_02x04_Odd_Even", "fp": HEAD.format("2x04")}
    s.part("J6", x=13, y=9, value="EXT", nets={1: "+3V3", 2: "GND", 3: "EXT0", 4: "EXT1", 5: "EXT2",
                                               6: "EXT3",
                                               7: "EXT4", 8: "EXT5"}, **two)
    s.part("J7", x=36, y=9, value="PROG", nets={1: "+3V3", 2: "DONE", 3: "FLASH_CS_N", 4: "RST_N",
                                                5: "QSPI_IO0",
                                                6: "QSPI_SCK", 7: "QSPI_IO1", 8: "GND"}, **two)
    s.part("J8", x=61, y=9, value="JTAG", nets={1: "A_SCK", 2: "EXT0", 3: "A_MOSI", 4: "EXT2",
                                                5: "A_MISO", 6: "EXT3",
                                                7: "A_TMS", 8: "EXT1"}, **two)
    s.text("四个跳线帽插上，USB 桥就能通过 EXT0 – 3\n调试芯片里的处理器（JTAG）；平时拔掉。", 51, 14)
    s.view("headers", 2, 5, 73, 13.5, "三个排针")
    for i in range(4):
        s.part(f"H{i + 1}", "Mechanical:MountingHole", 8 + 9 * i, 19, value="M3", bom=False,
               fp="MountingHole:MountingHole_3.2mm_M3")


def schematic() -> Sheet:
    s = Sheet("g1", "G1, the computer of the book", paper="A2", date="2026-12-26",
              rails={"+3V3_IN": "power:+3V3"})
    places = {supply: (4, 4), chip_power: (4, 55), buttons: (4, 88), expansion: (4, 112),
              chip_pins: (81, 4), bridge: (118, 4), vga: (118, 63), card: (175, 63),
              memory: (81, 90), clock_reset: (144, 90),
              keyboard: (144, 115), sound: (81, 134)}
    for draw, (x, y) in places.items():
        with s.at(x, y):
            draw(s)
    return s
