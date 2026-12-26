"""第一块板：按一下，加一。按键去抖以后当时钟，四位计数器，四个灯。

这个文件是整块板的描述。上半部分是原理图：器件、放在哪里、每只引脚接哪个网络、手画的线。
下半部分是电路板：外形、器件摆在哪里、线多宽、哪里铺铜。
"""
from lib import project
from lib.draw import Sheet

NAME = "count4"
SOIC16, SOT5 = "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm", "Package_TO_SOT_SMD:SOT-23-5"
BTN, LED = "Button_Switch_SMD:SW_SPST_TL3342", "LED_SMD:LED_0603_1608Metric"
HEAD = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"

LAMPS = ["Q0", "Q1", "Q2", "Q3"]                       # 从上到下四个灯，各接计数器的哪一位


# ---- 原理图 ----------------------------------------------------------------------------------
# 坐标的单位是格（2.54 mm），y 朝下。引脚在哪里，用 pins.py 查。
def schematic() -> Sheet:
    s = Sheet(NAME, "Press to count", paper="A5", date="2026-12-26")
    button(s)
    counter(s)
    lamps(s)
    supply(s)
    return s


def button(s: Sheet) -> None:
    """按键 -> 滤掉抖动 -> 施密特触发器，得到干净的时钟。"""
    s.frame("button", 4, 5, 32, 36, "按键去抖")
    s.r("R1", "10k", 12, 22.5, "+3V3", "BTN")
    s.part("SW1", "Switch:SW_Push", 12, 28, rot=90, value="COUNT", fp=BTN,
           nets={1: "GND", 2: "BTN"}, ref_at=(1.2, -0.5), value_at=(1.2, 0.5))
    s.r("R2", "1k", 16.5, 25, "BTN", "BTN_F", rot=90)
    s.c("C1", "100n", 20, 27.5, "BTN_F")
    s.part("U1", "74xGxx:74LVC1G17", 27, 25, value="74LVC1G17", fp=SOT5, ref_at=(0.4, -2.6),
           value_at=(-0.6, 2.6), nets={1: "NC", 2: "BTN_F", 3: "GND", 4: "CLK", 5: "+3V3"})
    s.wire("R1.2", "SW1.2")
    s.wire((12, 25), "R2.1")
    s.wire("R2.2", "U1.2")
    s.wire((20, 25), "C1.1")


def counter(s: Sheet) -> None:
    s.frame("counter", 32, 5, 55, 36, "计数")
    s.part("U2", "74xx:74LS163", 45, 22, value="74HC163", fp=SOIC16,
           ref_at=(1, -6.6), value_at=(1, 6.7),
           nets={1: "CLR_N", 2: "CLK", 3: "GND", 4: "GND", 5: "GND", 6: "GND", 7: "+3V3",
                 8: "GND", 9: "+3V3", 10: "+3V3", 11: "Q3", 12: "Q2", 13: "Q1", 14: "Q0",
                 15: "NC", 16: "+3V3"})
    s.wire("U1.4", "U2.2")
    s.label("CLK", 33, 25)
    for pin in (3, 4, 5, 6):                           # 置数用的四只脚不用，接地
        s.wire(f"U2.{pin}", (38, 14 + pin))
    s.wire((38, 17), (38, 20))
    s.wire((38, 17), (36, 17), (36, 18))
    s.rail("GND", 36, 18)
    for pin, y in ((9, 22), (7, 23), (10, 24)):        # 置数和两个使能，接高电平
        s.wire(f"U2.{pin}", (38, y))
    s.wire((38, 22), (38, 24))
    s.wire((38, 23), (35, 23), (35, 22.5))
    s.rail("+3V3", 35, 22.5)


def lamps(s: Sheet) -> None:
    s.frame("leds", 55, 5, 78, 36, "灯")
    row = (13, 17, 21, 25)
    for i, (net, y) in enumerate(zip(LAMPS, row)):
        s.r(f"R{4 + i}", "330", 61.5, y, net, f"LED{i}", rot=90)
        s.part(f"D{1 + i}", "Device:LED", 67.5, y, rot=180, value="green", fp=LED,
               nets={2: f"LED{i}", 1: "GND"})
        s.wire(f"R{4 + i}.2", f"D{1 + i}.2")
        s.wire(f"D{1 + i}.1", (72, y))
        s.label(net, 57, y)
    s.wire((72, row[0]), (72, 26))
    s.rail("GND", 72, 26)
    pin = {"Q0": 14, "Q1": 13, "Q2": 12, "Q3": 11}
    for i, (net, x) in enumerate(zip(LAMPS, (52, 53, 54, 52))):             # 先横，再竖，再横
        s.wire(f"U2.{pin[net]}", (x, 31 - pin[net]), "v", f"R{4 + i}.1")


def supply(s: Sheet) -> None:
    s.frame("supply", 4, 37, 55, 54, "清零、供电")
    s.r("R3", "10k", 12, 42.5, "+3V3", "CLR_N")
    s.part("SW2", "Switch:SW_Push", 12, 48, rot=90, value="CLEAR", fp=BTN,
           nets={1: "GND", 2: "CLR_N"}, ref_at=(1.2, -0.5), value_at=(1.2, 0.5))
    s.wire("R3.2", "SW2.2")
    s.wire((12, 45), (16, 45))
    s.label("CLR_N", 16, 45, "left")
    s.part("J1", "Connector:Conn_01x02_Pin", 24, 45, value="3.3V", fp=HEAD,
           nets={1: "+3V3", 2: "GND"}, ref_at=(0, -0.9), value_at=(0, 2))
    s.wire("J1.1", (29, 45), (29, 43))
    s.wire("J1.2", (29, 46), (29, 48))
    s.rail("+3V3", 29, 43)
    s.rail("GND", 29, 48)
    s.wire((29, 45), (32, 45))                         # 旗子告诉 ERC：电从这个插座进来
    s.flag("+3V3", 32, 45)
    s.wire((29, 46), (32, 46), (32, 48))
    s.flag("GND", 32, 48, down=True)
    s.caps([("C2", "10u", "Capacitor_SMD:C_0805_2012Metric"), ("C3", "100n"), ("C4", "100n")],
           39, 45.5, "+3V3")


# ---- 电路板 ----------------------------------------------------------------------------------
# 坐标的单位是毫米，从板子左上角算起，y 朝下。
SIZE = (42.0, 28.0)
LAYERS, STACK = 2, "2-layer 1.6 mm"
PLACE = {                                              # 位号: (x, y, 逆时针转几度)
    # 供电
    "J1": (4.0, 4.5, 0), "C2": (9.0, 5.8, 90),
    # 去抖
    "SW1": (6.5, 20.5, 0), "R1": (13.0, 19.0, 90), "R2": (15.5, 19.0, 270), "C1": (18.0, 19.0, 270),
    "U1": (15.5, 11.5, 0), "C4": (15.5, 7.6, 180),
    # 计数、清零
    "U2": (24.0, 12.0, 0), "C3": (24.0, 5.2, 180), "SW2": (35.0, 20.5, 0), "R3": (29.5, 20.5, 90),
    # 灯
    "R4": (32.5, 4.5, 0), "R5": (32.5, 7.5, 0), "R6": (32.5, 10.5, 0), "R7": (32.5, 13.5, 0),
    "D1": (37.5, 4.5, 180), "D2": (37.5, 7.5, 180), "D3": (37.5, 10.5, 180),
    "D4": (37.5, 13.5, 180),
}
CLASSES = [
    #                 名字      线宽  间距  过孔直径  孔径
    project.net_class("Default", 0.2, 0.15, 0.6, 0.3),
    project.net_class("Power", 0.4, 0.15, 0.7, 0.35),
]
PATTERNS = [("GND", "Power"), ("+3V3", "Power")]       # 哪些网络归哪一类；没有写的归 Default
ZONES = [{"net": "GND", "layer": "F.Cu"}, {"net": "GND", "layer": "B.Cu"}]
TEXTS = [("count4", 21.0, 25.6, 1.5), ("按一下 加一", 21.0, 22.8, 1.2)]
