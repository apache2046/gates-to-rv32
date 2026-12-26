"""自己画的第一张图：给任何一颗 3.3 V 芯片用的复位小板。

三只脚的插针 J1 接到别的板子上：3.3 V、地、复位线。上电以后复位芯片把线拉低 240 ms，按一下按键也会拉低；线低的时候红灯亮。
在 pcb/sch 里 make draw 画出来（要 KiCad 10），make sim-reset 仿真（不要 KiCad）。BUG=名字 故意画错一处：
    flag 没有放电源旗子    typo 一个网络名少打了下划线    lamp 灯画反了    pull 忘了上拉电阻

坐标的单位是格（2.54 mm），y 朝下。每只引脚接哪个网络写在 nets 里；wire 画线，没有画线的引脚自动写上网络名。
"""
import os

from lib import project
from lib.draw import Sheet

NAME = "reset"
CLASSES, PATTERNS = [project.net_class("Default", 0.25, 0.2, 0.6, 0.3)], []        # 画电路板才用得上，这里不管
BUG = os.environ.get("BUG", "")
BUTTON, LED = "Button_Switch_SMD:SW_SPST_TL3342", "LED_SMD:LED_0603_1608Metric"  # 封装：板子上的焊盘长什么样


def beside(dx, dy):
    """位号和值写在零件旁边的什么地方。"""
    return {"ref_at": (dx, -dy), "value_at": (dx, dy)}


def schematic() -> Sheet:
    s = Sheet(NAME, "Reset button for a 3.3 V chip", paper="A5", date="2026-12-26")
    s.frame("reset", 4, 2, 50, 23, "复位小板")
    # 插针：电从这里进来。ERC 不知道外面有没有接电源，要用 PWR_FLAG 告诉它
    s.part("J1", "Connector_Generic:Conn_01x03", 9, 14, mirror="y", value="TO THE CHIP",
           fp="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
           nets={1: "+3V3", 2: "GND", 3: "RSTN" if BUG == "typo" else "RST_N"})
    s.wire("J1.1", (15, 13), (15, 11))
    s.rail("+3V3", 15, 11)
    s.wire("J1.2", (15, 14), (15, 18))
    s.rail("GND", 15, 18)
    if BUG != "flag":
        s.wire((15, 11.5), (19, 11.5), (19, 11))
        s.flag("+3V3", 19, 11)
        s.wire((15, 17.5), (19, 17.5), (19, 18))
        s.flag("GND", 19, 18, down=True)
    # 复位芯片，和它的去耦电容
    s.part("U1", "small_computer:APX803S-SA", 28, 14, value="APX803S-29SA",
           nets={1: "GND", 2: "RST_N", 3: "+3V3"}, **beside(0.6, 2.7))
    s.c("C1", "100n", 23, 9, "+3V3")
    # 复位线：从 U1 一直画到右边，写上名字；按键挂在中间
    s.wire("U1.2", (46, 14))
    s.label("RST_N", 46, 14, "left")
    s.part("SW1", "Switch:SW_Push", 37, 17, rot=90, value="RESET", fp=BUTTON,
           nets={1: "GND", 2: "RST_N"}, **beside(1.2, 0.5))
    s.wire((37, 14), "SW1.2")
    # 上拉电阻
    if BUG != "pull":
        s.r("R1", "10k", 33, 10, "+3V3", "RST_N")
        s.wire((33, 14), "R1.2")
    # 红灯：线低的时候，电从 3.3 V 经过 1 kΩ 和灯流进复位芯片，不到 2 mA
    k, a = ("LED_A", "RST_N") if BUG == "lamp" else ("RST_N", "LED_A")
    s.r("R2", "1k", 41, 6.5, "+3V3", "LED_A")
    s.part("D1", "Device:LED", 41, 11, rot=270 if BUG == "lamp" else 90, value="red", fp=LED,
           nets={1: k, 2: a}, **beside(1.6, 0.45))
    s.wire("R2.2", "D1.1" if BUG == "lamp" else "D1.2")
    s.wire("D1.2" if BUG == "lamp" else "D1.1", (41, 14))
    return s
