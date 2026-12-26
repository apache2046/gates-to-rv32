"""小电脑的核心：QFN-48 的 FPGA、flash、PSRAM、三路电源、复位、晶振，其余引脚全部引到排针上。四层板。

它是整块电脑板（pcb/g1）的练习题：最密的一块就在这里。
FPGA 每只引脚接什么，直接读 computer/pins.csv：全书只有这一张引脚表。
"""
import csv

from lib import kicad, project
from lib.draw import Sheet

NAME = "core"
PINS = kicad.FLOW.parents[1] / "computer" / "pins.csv"
C0805, SOT23 = "Capacitor_SMD:C_0805_2012Metric", "Package_TO_SOT_SMD:SOT-23"
HEAD = "Connector_PinHeader_2.54mm:PinHeader_{}_P2.54mm_Vertical"
BTN, LED = "Button_Switch_SMD:SW_SPST_TL3342", "LED_SMD:LED_0603_1608Metric"
RGB = "LED_SMD:LED_RGB_Wuerth-PLCC4_3.2x2.8mm_150141M173100"
# 排针 J2 从 1 号脚起，依次是
OUTSIDE = """
    GND +3V3 VGA_R1 VGA_R0 VGA_G1 VGA_G0 VGA_B1 VGA_B0 VGA_HS VGA_VS
    EXT5 EXT4 EXT3 EXT2 EXT1 EXT0 PS2_DAT AUDIO SD_MISO PS2_CLK SD_MOSI SD_SCK GND SD_CS_N
    UART_TX UART_RX BTN_A_N BTN_RIGHT_N BTN_LEFT_N BTN_DOWN_N BTN_UP_N GND""".split()


def fpga_nets() -> dict[str, str]:
    with open(PINS, encoding="utf-8") as f:
        return {r["pin"]: r["net"] for r in csv.DictReader(f)}


# ---- 原理图 ----------------------------------------------------------------------------------
def schematic() -> Sheet:
    s = Sheet(NAME, "Core of the small computer", paper="A3", date="2026-12-26")
    chip = {"lib_id": "FPGA_Lattice:ICE40UP5K-SG48ITR", "value": "ICE40UP5K-SG48I",
            "nets": fpga_nets()}
    supply(s)
    fpga_power(s, chip)
    s.frame("fpga_pins", 63, 4, 98, 84, "芯片的三排引脚")
    s.part("U1", x=86, y=20, unit=1, **chip)
    s.part("U1", x=86, y=47, unit=2, **chip)
    s.part("U1", x=86, y=74, unit=3, ref_at=(-3, 6.7), value_at=(-3, 7.7), **chip)
    memory(s)
    clock_reset(s)
    s.frame("headers", 4, 60, 62, 113, "其余引脚全部引出；右边是给外接编程器的")
    s.part("J2", "Connector_Generic:Conn_02x16_Odd_Even", 21, 86, value="IO",
           fp=HEAD.format("2x16"), nets={i + 1: n for i, n in enumerate(OUTSIDE)})
    s.part("J3", "Connector_Generic:Conn_02x04_Odd_Even", 47, 80, value="PROG",
           fp=HEAD.format("2x04"), nets={
               1: "+3V3", 2: "DONE", 3: "FLASH_CS_N", 4: "RST_N",
               5: "QSPI_IO0", 6: "QSPI_SCK", 7: "QSPI_IO1", 8: "GND"})
    return s


def supply(s: Sheet) -> None:
    """上排：5 V 变 1.2 V。下排：5 V 变 3.3 V，再经过开关；1.2 V 到了，开关才接通，而且慢慢接通。"""
    s.frame("supply", 4, 4, 62, 27, "电源")
    s.part("J1", "Connector:Conn_01x02_Pin", 9, 11, value="5V", fp=HEAD.format("1x02"),
           nets={1: "+5V", 2: "GND"}, ref_at=(0, -0.9), value_at=(0, 2))
    s.wire("J1.1", (17, 11))
    s.wire("J1.2", (17, 12), (17, 13.5))
    s.wire((14, 12), (14, 13.5))
    s.rail("+5V", 14, 11)
    s.rail("GND", 14, 13.5)
    s.flag("+5V", 17, 11)
    s.flag("GND", 17, 13.5, down=True)
    s.part("U6", "Regulator_Linear:TLV75712PDBV", 30, 12,
           nets={1: "+5V", 2: "GND", 3: "+5V", 4: "NC", 5: "+1V2"})
    s.c("C1", "4.7u", 23, 13.5, "+5V", fp=C0805)       # USB 规定：5 V 上的电容一共不超过 10 µF
    s.c("C2", "4.7u", 37, 13.5, "+1V2")
    s.wire("U6.1", (23, 11), "C1.1")
    s.wire("U6.3", (25, 12), (25, 11))
    s.rail("+5V", 23, 11)
    s.wire("U6.5", (37, 11), "C2.1")
    s.rail("+1V2", 37, 11)
    s.part("U5", "Regulator_Linear:TLV75533PDRV", 30, 22,
           nets={1: "+3V3_IN", 2: "NC", 3: "GND", 4: "+5V", 5: "NC", 6: "+5V", 7: "GND"})
    s.c("C3", "1u", 23, 23.5, "+5V")
    s.c("C19", "1u", 36, 23.5, "+3V3_IN")
    s.wire("U5.6", (23, 21), "C3.1")
    s.wire("U5.4", (25, 22), (25, 21))
    s.rail("+5V", 23, 21)
    s.part("U8", "Power_Management:TPS22917DBV", 48, 22,
           nets={1: "+3V3_IN", 2: "GND", 3: "+1V2", 4: "CT", 5: "NC", 6: "+3V3"})
    s.wire("U5.1", "U8.1")
    s.wire((36, 21), "C19.1")
    s.label("+3V3_IN", 36.5, 21)
    s.c("C20", "1n", 40, 22, "+3V3_IN", "CT", lib="Device:C_Small", ref_at=(-0.8, -0.45, "left"),
        value_at=(-0.8, 0.45, "left"))
    s.wire((40, 21), "C20.1")
    s.wire("U8.4", (42, 22), (42, 23), "C20.2")
    s.wire("U8.3", (43, 23), (43, 26), (41, 26))
    s.rail("+1V2", 41, 26)
    s.c("C4", "10u", 57, 23.5, "+3V3", fp=C0805)
    s.wire("U8.6", (57, 21), "C4.1")
    s.rail("+3V3", 57, 21)
    s.text("数据手册的两条要求：\n先有 1.2 V，后有 3.3 V；\n每毫秒最多升 10 V（1 nF：1.9 V）", 42, 9)


def fpga_power(s: Sheet, chip: dict) -> None:
    s.frame("fpga_power", 4, 28, 62, 59, "芯片的电源脚：每只一个 100 nF，每种电压再加 4.7 µF")
    s.part("U1", x=12, y=42, unit=4, ref_at=(2.4, 1), value_at=(2.4, 2), **chip)
    s.wire("U1.5", (12, 36))
    s.rail("+1V2", 12, 36)
    s.wire("U1.24", (11, 37), (8, 37), (8, 36))
    s.rail("+3V3", 8, 36)
    s.wire("U1.29", (13, 37), (23, 37))                # 锁相环的电源：100 Ω 和电容把噪声挡在外面
    s.c("C5", "100n", 19, 39.5, "+1V2_PLL")
    s.c("C6", "4.7u", 23, 39.5, "+1V2_PLL")
    s.wire((19, 37), "C5.1")
    s.wire((23, 37), "C6.1")
    s.r("R1", "100", 26.5, 37, "+1V2_PLL", "+1V2", rot=90)
    s.wire((23, 37), "R1.1")
    s.wire("R1.2", (30, 37), (30, 36))
    s.rail("+1V2", 30, 36)
    s.label("+1V2_PLL", 14, 37)
    s.caps([("C7", "100n"), ("C8", "100n"), ("C9", "4.7u")], 38, 39.5, "+1V2")
    s.caps([("C10", "100n"), ("C11", "100n"), ("C12", "100n"), ("C13", "100n"), ("C14", "4.7u"),
            ("C15", "4.7u")], 10, 53, "+3V3")


def memory(s: Sheet) -> None:
    s.frame("memory", 99, 4, 161, 40, "flash 和 PSRAM 共用五根线，片选各一根")
    bus = {2: "QSPI_IO1", 3: "QSPI_IO2", 4: "GND", 5: "QSPI_IO0", 6: "QSPI_SCK", 7: "QSPI_IO3",
           8: "+3V3"}
    s.part("U2", "Memory_Flash:W25Q128JVS", 116, 16, value="W25Q128JVSIQ",
           nets={1: "FLASH_CS_N", **bus})
    s.part("U3", "Memory_RAM:APS6404L-3SQRx-SN", 138, 16, value="APS6404L-3SQR-SN",
           nets={1: "PSRAM_CS_N", **bus})
    s.caps([("C16", "100n"), ("C17", "100n")], 150, 16, "+3V3")
    pull_ups = (("R2", "FLASH_CS_N"), ("R3", "PSRAM_CS_N"), ("R4", "QSPI_SCK"),
                ("R5", "QSPI_IO2"), ("R6", "QSPI_IO3"))
    for i, (ref, net) in enumerate(pull_ups):
        x = 104 + 11 * i
        s.r(ref, "10k", x, 31, "+3V3", net)
        s.wire(f"{ref}.2", (x, 34), (x + 7, 34))
        s.label(net, x + 7, 34, "left")


def clock_reset(s: Sheet) -> None:
    s.frame("clock_reset", 99, 41, 161, 84, "时钟、复位、灯")
    s.part("Y1", "Oscillator:ASE-xxxMHz", 110, 52, value="25MHz", ref_at=(1.2, -2.7),
           value_at=(1.2, 2.7), nets={1: "+3V3", 2: "GND", 3: "CLK_OSC", 4: "+3V3"})
    s.wire("Y1.1", (104, 52), (104, 50))
    s.rail("+3V3", 104, 50)
    s.r("R7", "33", 117.5, 52, "CLK_OSC", "CLK25", rot=90)
    s.wire("Y1.3", "R7.1")
    s.wire("R7.2", (123, 52))
    s.label("CLK25", 123, 52, "left")
    s.caps([("C18", "100n")], 128, 52, "+3V3")
    s.part("U7", "small_computer:APX803S-SA", 139, 53, value="APX803S-29SA", ref_at=(0.6, -2.7),
           value_at=(0.6, 2.7), nets={1: "GND", 2: "RST_N", 3: "+3V3"})
    s.r("R8", "10k", 146, 50, "+3V3", "RST_N")
    s.part("SW1", "Switch:SW_Push", 151, 56, rot=90, value="RESET", fp=BTN,
           nets={1: "GND", 2: "RST_N"}, ref_at=(1.2, -0.5), value_at=(1.2, 0.5))
    s.wire("U7.2", (155, 53))
    s.wire((146, 53), "R8.2")
    s.wire((151, 53), "SW1.2")
    s.label("RST_N", 155, 53, "left")
    s.part("D1", "Device:LED_RGBA", 120, 71, value="RGB", fp=RGB, ref_at=(-1, -3.9),
           value_at=(-1, 3.6), nets={1: "LED_R", 2: "LED_G", 3: "LED_B", 4: "+3V3"})
    for ref, y, k, ohm, pin in (("R9", 67, "R", "470", 1), ("R10", 71, "G", "100", 2),
                                ("R11", 75, "B", "100", 3)):
        s.r(ref, ohm, 112.5, y, f"LED_{k}_N", f"LED_{k}", rot=90)
        s.wire(f"{ref}.2", (116, y), "v", f"D1.{pin}")
        s.wire(f"{ref}.1", (105, y))
        s.label(f"LED_{k}_N", 105, y)
    s.wire("D1.4", (124, 71), (124, 70))
    s.rail("+3V3", 124, 70)
    s.part("Q1", "Transistor_FET:BSS138", 145, 75, value="BSS138", fp=SOT23, ref_at=(2.2, -0.5),
           value_at=(2.2, 0.5), nets={1: "DONE_G", 2: "GND", 3: "LED_K"})
    s.part("D2", "Device:LED", 146, 69.5, rot=90, value="green", fp=LED,
           nets={1: "LED_K", 2: "LED_A"}, ref_at=(1.6, -0.45), value_at=(1.6, 0.45))
    s.r("R12", "1k", 146, 65, "+3V3", "LED_A")
    s.wire("R12.2", "D2.2")
    s.wire("D2.1", "Q1.3")
    s.r("R13", "2.2k", 134, 72, "+3V3", "DONE")        # 数据手册：上拉要跟得上配置时钟，10 kΩ 太慢
    s.r("R14", "10k", 139, 75, "DONE", "DONE_G", rot=90)        # 把晶体管栅极的电容和 DONE 隔开
    s.wire("R14.2", "Q1.1")
    s.wire("R14.1", (128, 75))
    s.wire((134, 75), "R13.2")
    s.label("DONE", 128, 75)


# ---- 电路板 ----------------------------------------------------------------------------------
SIZE = (58.0, 45.0)
LAYERS, STACK = 4, "JLC04161H-7628"
UX, UY = 24.05, 22.05                                  # 芯片的中心：错开 0.05，所有焊盘的中心都落在 0.1 的格点上
PLACE = {
    # 电源
    "J1": (4.0, 5.0, 0), "U6": (9.5, 22.0, 0), "C1": (5.2, 22.0, 90), "C2": (13.4, 21.4, 90),
    "U5": (6.6, 14.0, 0), "C3": (3.2, 14.0, 90), "C19": (9.6, 14.0, 90),
    "U8": (12.8, 14.0, 0), "C20": (12.8, 17.2, 0), "C4": (16.6, 13.6, 90),
    # 芯片
    "U1": (UX, UY, 0), "C10": (17.0, 18.7, 180), "C7": (17.0, 21.3, 180), "C9": (16.8, 24.4, 180),
    "C8": (31.0, 21.6, 0), "C13": (31.0, 19.4, 0), "C5": (31.0, 23.8, 0), "C6": (35.2, 23.8, 0),
    "R1": (35.2, 21.6, 0), "C11": (26.2, 28.8, 270), "C12": (28.4, 28.8, 270),
    "C14": (31.4, 28.0, 90), "C15": (18.2, 28.4, 90),
    # 存储
    "U2": (17.5, 36.0, 0), "C16": (23.4, 32.4, 90), "U3": (30.5, 36.0, 0), "C17": (35.6, 33.4, 90),
    "R2": (12.6, 42.6, 0), "R3": (24.2, 38.4, 90), "R4": (17.0, 42.6, 0), "R5": (21.4, 42.6, 0),
    "R6": (25.8, 42.6, 0),
    # 时钟、复位
    "Y1": (38.5, 15.0, 180), "C18": (42.0, 15.0, 90), "R7": (34.6, 15.0, 0),
    "U7": (8.0, 30.0, 0), "R8": (12.2, 30.0, 90), "SW1": (6.5, 38.0, 0),
    # 灯
    "D1": (25.5, 5.0, 90), "R9": (22.6, 11.6, 90), "R10": (25.0, 11.6, 90), "R11": (27.4, 11.6, 90),
    "Q1": (15.0, 7.0, 0), "D2": (10.0, 4.2, 180), "R12": (10.2, 7.8, 0), "R13": (18.6, 7.0, 90),
    "R14": (15.0, 10.4, 0),
    # 排针
    "J2": (52.0, 3.5, 0), "J3": (39.5, 42.0, 90),
}
# 事先打好的过孔：芯片底部焊盘上九个，稳压器底下两个。热从这里往地平面走
VIAS = [("GND", round(UX + dx, 2), round(UY + dy, 2), 0.6, 0.3)
        for dx in (-1.6, 0, 1.6) for dy in (-1.6, 0, 1.6)]
VIAS += [("GND", 6.6, y, 0.6, 0.3) for y in (13.5, 14.5)]
CLASSES = [
    #                 名字      线宽  间距  过孔直径  孔径
    project.net_class("Default", 0.15, 0.13, 0.6, 0.3),
    project.net_class("Plane", 0.25, 0.13, 0.6, 0.3),              # 接到内层去的电源和地
    project.net_class("Power", 0.5, 0.15, 0.8, 0.4),
]
PATTERNS = [("GND", "Plane"), ("+3V3", "Plane"), ("+1V2*", "Plane"),
            ("+5V", "Power"), ("+3V3_IN", "Power")]
# 1.2 V 在电源层里占的一块，从稳压器伸到芯片和它右边的滤波
ISLAND = [(8.0, 19.9), (33.2, 19.9), (33.2, 23.0), (37.6, 23.0), (37.6, 20.4), (39.0, 20.4),
          (39.0, 25.6), (8.0, 25.6)]
PLANES = {"GND": (None, []), "+3V3": (None, [ISLAND]), "+1V2": (ISLAND, [])}
ZONES = [{"net": "GND", "layer": "In1.Cu"}, {"net": "+3V3", "layer": "In2.Cu"},
         {"net": "+1V2", "layer": "In2.Cu", "shape": ISLAND, "priority": 1},
         {"net": "GND", "layer": "F.Cu"}, {"net": "GND", "layer": "B.Cu"}]
TEXTS = [("core", 44.0, 6.0, 2.0)]
MODELS = {"U1": "Package_DFN_QFN.3dshapes/QFN-48-1EP_7x7mm_P0.5mm_EP5.15x5.15mm.step",
          "Y1": "Crystal.3dshapes/Crystal_SMD_3225-4Pin_3.2x2.5mm.step"}
