"""认符号用的一张图：原理图上常见的零件各画一个，剪成小图放进网页的表里。它不是电路，ERC 看了当然有一堆意见，不用管。

    cd ../flow && python3 -B sch.py ../sch/symbols/symbols.py && python3 -B publish.py ../sch/symbols/symbols.py --sch
"""
from lib import project
from lib.draw import Sheet

NAME = "symbols"
CLASSES, PATTERNS = [project.net_class("Default", 0.25, 0.2, 0.6, 0.3)], []
SMALL = {"ref_at": (1.2, -0.5), "value_at": (1.2, 0.5)}
W, H = 9, 9                                            # 一小格多大


def schematic() -> Sheet:
    s = Sheet(NAME, "Symbols", paper="A3", date="2026-12-26")
    cells = iter([(6 + (k % 9) * 10, 6 + (k // 9) * 10) for k in range(27)])

    def cell(name, draw):
        x, y = next(cells)
        s.view(name, x, y + 1, x + W, y + H - 1, name)
        with s.at(x, y):
            draw()

    def stubs(ref, *pins):
        """两头各接一小段线，看得出引脚在哪里。"""
        for pin, dx, dy in pins:
            x, y = s._pin(f"{ref}.{pin}")
            s.wire(f"{ref}.{pin}", (x / 2.54 - s.origin[0] + dx, y / 2.54 - s.origin[1] + dy))

    def two(ref, lib, value, name):
        s.part(ref, lib, 4, 4.5, value=value, nets={1: name + "1", 2: name + "2"}, **SMALL)
        stubs(ref, ("1", 0, -1), ("2", 0, 1))
    cell("resistor", lambda: two("R1", "Device:R", "10k", "A"))
    cell("capacitor", lambda: two("C1", "Device:C", "100n", "B"))
    cell("ferrite", lambda: two("FB1", "Device:FerriteBead", "120R", "C"))
    cell("fuse", lambda: two("F1", "Device:Polyfuse", "0.75A", "D"))

    def lamp():
        s.part("D1", "Device:LED", 4, 4.5, rot=90, value="green", nets={1: "K", 2: "A"}, ref_at=(1.6, -0.45), value_at=(1.6, 0.45))
        stubs("D1", ("2", 0, -1), ("1", 0, 1))
    cell("led", lamp)

    def button():
        s.part("SW1", "Switch:SW_Push", 4, 4.5, rot=90, value="RESET", nets={1: "S1", 2: "S2"}, **SMALL)
        stubs("SW1", ("2", 0, -0.5), ("1", 0, 0.5))
    cell("button", button)

    def transistor():
        s.part("Q1", "Transistor_FET:BSS138", 3.5, 4.5, value="BSS138", nets={1: "G", 2: "S", 3: "D"}, ref_at=(2.2, -0.5), value_at=(2.2, 0.5))
        stubs("Q1", ("1", -0.5, 0), ("2", 0, 0.5), ("3", 0, -0.5))
    cell("transistor", transistor)

    def crystal():
        s.part("Y1", "Device:Crystal", 4, 4.5, rot=90, value="12MHz", nets={1: "X1", 2: "X2"}, ref_at=(1.5, -0.5), value_at=(1.5, 0.5))
        stubs("Y1", ("1", 0, 1), ("2", 0, -1))
    cell("crystal", crystal)

    def chip():
        s.part("U5", "Regulator_Linear:TLV75533PDRV", 4.5, 4, value="TLV75533", nets={1: "OUT", 2: "NC", 3: "G1", 4: "EN", 5: "NC", 6: "IN", 7: "G1"}, ref_at=(-1.9, -2.1), show_value=False)
        stubs("U5", ("1", 0.3, 0), ("4", -0.3, 0), ("6", -0.3, 0), ("3", 0, 0.3))
    cell("chip", chip)

    def rails():
        s.rail("+3V3", 3, 4)
        s.wire((3, 4), (3, 5))
        s.rail("GND", 6, 5)
        s.wire((6, 4), (6, 5))
    cell("rails", rails)

    def flag():
        s.rail("+3V3", 3, 4)
        s.wire((3, 4), (3, 5), (6.5, 5), (6.5, 4))
        s.flag("+3V3", 6.5, 4)
    cell("flag", flag)

    def label():
        s.wire((0.7, 3.5), (5, 3.5))
        s.label("QSPI_SCK", 0.8, 3.5)
        s.wire((4, 5.5), (8.3, 5.5))
        s.label("QSPI_SCK", 8.2, 5.5, "left")
    cell("label", label)

    def joined():
        s.wire((1.5, 4.5), (7.5, 4.5))
        s.wire((4.5, 1.8), (4.5, 4.5))
    cell("joined", joined)

    def crossed():
        s.wire((1.5, 4.5), (7.5, 4.5))
        s.wire((4.5, 1.8), (4.5, 7.2))
    cell("crossed", crossed)

    def unused():
        s.part("J1", "Connector_Generic:Conn_01x03", 5.5, 4.5, value="", nets={1: "NC", 2: "NC", 3: "NC"}, show_value=False)
    cell("unused", unused)

    def gate():
        s.part("U9", "74xx:74LVC125", 4.2, 4, value="", show_value=False, ref_at=(-0.4, -1.9), nets={1: "OE", 2: "A", 3: "Y"}, unit=1)
        stubs("U9", ("2", -0.3, 0), ("3", 0.3, 0), ("1", 0, 0.8))
    cell("gate", gate)
    return s
