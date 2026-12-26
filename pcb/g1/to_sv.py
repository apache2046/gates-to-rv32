"""G1 的网表 -> 仿真用的顶层 g1_board，可以换掉 computer/tb/g1_board.sv 那份手工接的板子。

一般的办法在 flow/lib/net2sv.py，这里只管两处特别的：
1 USB-C 插座的同一种脚有好几只（插头正反都能插）：并成 J1_VBUS、J1_GND、J1_DP、J1_DM 四个端口。
2 VGA 的颜色是电压，数字仿真器不会算：接在 J2 的 1、2、3 号脚上的两个电阻，换成一个会算的模型 vga_level，
  阻值和接哪两根线都照网表。焊错一个电阻，或者两根线接反，电压就不对，显示器的模型会说出来。
"""
from pathlib import Path

from lib import kicad, net2sv

PARTS = kicad.FLOW.parents[1] / "computer" / "sim" / "parts"           # computer/ 里的器件模型
HERE = Path(__file__).resolve().parent
USB = {"A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS", "A1": "GND", "A12": "GND",
       "B1": "GND", "B12": "GND",
       "A6": "DP", "B6": "DP", "A7": "DM", "B7": "DM", "A5": "CC1", "B5": "CC2", "A8": "SBU1",
       "B8": "SBU2"}
MODELS = {                                                             # 器件的值 -> 模型
    "ICE40UP5K-SG48I": "ice40up5k_sg48", "W25Q128JVSIQ": "flash_w25q128",
    "APS6404L-3SQR-SN": "psram_aps6404l", "FT2232HL": "ft2232hl", "APX803S-29SA": "reset_apx803s",
    "SN74LVC125APWR": "sn74lvc125", "25MHz": "osc_25mhz", "BSS138": "bss138", "RGB": "led_rgb",
    "TLV75712PDBV": "tlv75712", "TLV75533PDRV": "tlv75533", "TPS22917DBV": "tps22917",
    "USBLC6-2SC6": "usblc6", "12MHz": "crystal"}


def model_files() -> list[Path]:
    return [*board_files(), *sorted(PARTS.glob("*.sv"))]


def board_files() -> list[Path]:
    """computer/ 里没有的那几个：电阻电容按键、电源这一路。"""
    return [kicad.FLOW / "models" / "passive.sv", HERE / "models" / "supply.sv"]


def colors(comps, nets, names) -> net2sv.Special:
    """J2 的三根颜色线：各找到汇在那里的电阻，写成一个 vga_level。"""
    where = {pin: n for n, pins in nets.items() for pin in pins}
    out = net2sv.Special()
    for pin, name in (("1", "RED"), ("2", "GREEN"), ("3", "BLUE")):
        legs = []
        for p in nets.get(where.get(f"J2.{pin}", ""), ()):
            ref, end = p.split(".")
            if ref.startswith("R"):
                other = where[f"{ref}.{3 - int(end)}"]
                legs.append((net2sv.ohms(comps[ref].value), names[other]))
                out.skip.add(ref)
        legs = sorted(legs)[:2] + [(1e9, "1'bz")] * (2 - len(legs))        # 少焊了一个：那一路断开
        (hi, a), (lo, b) = legs
        out.ports[f"J2_{pin}"] = "output real"
        out.lines.append(f"    vga_level #(.OHMS_HI({hi:g}), .OHMS_LO({lo:g})) {name} "
                         f"(.hi({a}), .lo({b}), .volts(J2_{pin}));")
    return out


def to_sv(net: Path, swap=(), without=(), cut=()) -> str:
    return net2sv.generate(net, "g1_board", model_files(), MODELS, swap, without,
                           labels={"J1": USB}, special=colors, cut=cut)
