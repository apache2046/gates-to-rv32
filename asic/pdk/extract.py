"""同一批线，三个工具各算一遍电阻和电容。要装全套工艺库（python3 tools/setup.py --gds）；没装就打印 rec/ 里录下来的。

    python3 extract.py wires        每层一根最细的线，长 100 µm，旁边没有邻居：手算、Magic、OpenRCX（电阻取自 LEF / 取自它自己的表）
    python3 extract.py rv32         第一颗处理器布好线的版图，同一份 DEF，电阻的两种来源：全部线加起来差多少，最慢的路差多少
                                    （要先跑过 make gds D=rv32）
"""
from __future__ import annotations

import re
import sys

import draw
from kit import B, FULL, RCX, ROOT, TLEF, path, have, recorded, table, tool
from readtech import METALS, lef_layers, magic

LONG = 100.0                                                             # 线长，µm


def widths() -> dict[str, float]:
    d = lef_layers()
    return {m: d[m]["WIDTH"][0] for m in METALS}


# ───────────────────────── 手算 ─────────────────────────
def by_hand(layer: str, w: float, length: float = LONG) -> tuple[float, float]:
    """电阻 = 每方块的电阻 × 方块数；电容 = 底面积 × 每平方微米 + 两条长边 × 每微米。用的数都来自技术 LEF。欧姆、fF。"""
    q = lef_layers()[layer]
    return q["RESISTANCE"][0] * length / w, (q["CAPACITANCE"][0] * 1e6 * w * length + q["EDGECAPACITANCE"][0] * 1e6 * 2 * length) / 1000


# ───────────────────────── Magic ─────────────────────────
def by_magic(ws: dict[str, float]) -> dict[str, tuple[float, float]]:
    """画成 GDS，让 Magic 读进去提取。线与线隔 20 µm，互相看不见。"""
    rects = [(m, 0.0, 20.0 * k, LONG, round(20.0 * k + w, 3)) for k, (m, w) in enumerate(ws.items())]
    names = [(m, x, 20.0 * k + w / 2, f"{m}_{s}") for k, (m, w) in enumerate(ws.items()) for s, x in (("a", 0.05), ("b", LONG - 0.05))]
    draw.gds(rects, names, B / "wires.gds", "wires")
    (B / "wires.tcl").write_text("""drc off
gds read wires.gds
load wires
select top cell
port makeall
extract style ngspice()
extract do resistance
extract all
quit -noprompt
""")
    tool(["magic", "-dnull", "-noconsole", "-rcfile", str(FULL / "libs.tech/magic/sky130A.magicrc"), "wires.tcl"])
    out = {}
    for name, ohm, cap in re.findall(r'^node "(\w+)_[ab]" (\d+) ([\d.]+)', (B / "wires.ext").read_text(), re.M):
        out[name] = (float(ohm), float(cap) / 1000)                      # .ext 里每根线一行：整数欧姆、aF
    return out


# ───────────────────────── OpenRCX ─────────────────────────
def openrcx(deff, name: str, lef_res: bool, corner: str = "nom") -> str:
    """返回写出来的 SPEF 的文件名。lef_res 就是 LibreLane 用的那个开关：电阻取 LEF 的数，不取 OpenRCX 自己表里的。"""
    lefs = f"read_lef {{{path(TLEF.replace('nom', corner))}}}\n" + "".join(f"read_lef {{{f}}}\n" for f in sorted((FULL / "libs.ref/sky130_fd_sc_hd/lef").glob("*.lef")) if "__" not in f.name)
    (B / f"{name}.tcl").write_text(f"""{lefs}read_def {{{deff}}}
define_process_corner -ext_model_index 0 X
set_extraction_rules_file {{{path(RCX.replace('nom', corner))}}}
extract_parasitics {'-lef_res' if lef_res else ''}
write_spef {name}.spef
""")
    tool(["openroad", "-exit", "-threads", "1", "-no_splash", f"{name}.tcl"])
    return f"{name}.spef"


def spef_sum(name: str) -> dict[str, tuple[float, float]]:
    """每条线的电阻之和（欧姆）、电容（fF）。"""
    names, out, net, part = {}, {}, "", ""
    for line in open(B / name, encoding="utf-8"):
        w = line.split()
        if len(w) == 2 and re.fullmatch(r"\*\d+", w[0]):
            names[w[0]] = w[1]
        elif w[:1] == ["*D_NET"]:
            net = names.get(w[1], w[1])
            out[net] = [0.0, float(w[2]) * 1000]
        elif w and w[0][0] == "*":
            part = w[0]
        elif part == "*RES" and len(w) == 4:
            out[net][0] += float(w[3])
    return {k: tuple(v) for k, v in out.items()}


def by_openrcx(ws: dict[str, float], lef_res: bool) -> dict[str, tuple[float, float]]:
    pins, nets = [], []
    for k, (m, w) in enumerate(ws.items()):
        y, h, end = 20000 * (k + 1), round(w * 500), 20000 + round(LONG * 1000)
        pins += [f"- {m}_{s} + NET {m} + DIRECTION INOUT + USE SIGNAL + PORT + LAYER {m} ( {-h} {-h} ) ( {h} {h} ) + PLACED ( {x} {y} ) N ;" for s, x in (("a", 20000), ("b", end))]
        nets.append(f"- {m} ( PIN {m}_a ) ( PIN {m}_b ) + USE SIGNAL\n  + ROUTED {m} ( 20000 {y} 0 ) ( {end} {y} 0 ) ;")
    (B / "wires.def").write_text('VERSION 5.8 ;\nDIVIDERCHAR "/" ;\nBUSBITCHARS "[]" ;\nDESIGN wires ;\nUNITS DISTANCE MICRONS 1000 ;\nDIEAREA ( 0 0 ) ( 140000 140000 ) ;\n'
                                 + f"PINS {len(pins)} ;\n" + "\n".join(pins) + f"\nEND PINS\nNETS {len(nets)} ;\n" + "\n".join(nets) + "\nEND NETS\nEND DESIGN\n")
    return spef_sum(openrcx("wires.def", "wires_lef" if lef_res else "wires_table", lef_res))


def cmd_wires() -> None:
    ws = widths()
    hand, mag, lef, own = {m: by_hand(m, w) for m, w in ws.items()}, by_magic(ws), by_openrcx(ws, True), by_openrcx(ws, False)
    print(f"最细的线，长 {LONG:g} µm，旁边没有邻居")
    print("电阻 Ω：")
    print(table(["层", "宽 µm", "手算（LEF）", "Magic", "OpenRCX -lef_res", "OpenRCX 自己的表", "表 ÷ LEF"],
                [[m, f"{w:g}", f"{hand[m][0]:.2f}", f"{mag[m][0]:.0f}", f"{lef[m][0]:.2f}", f"{own[m][0]:.2f}", f"{own[m][0] / lef[m][0]:.2f}"] for m, w in ws.items()]))
    print("电容 fF：")
    print(table(["层", "宽 µm", "手算（LEF）", "Magic", "OpenRCX"], [[m, f"{w:g}", f"{hand[m][1]:.2f}", f"{mag[m][1]:.2f}", f"{own[m][1]:.2f}"] for m, w in ws.items()]))


def cmd_rv32() -> None:
    final = ROOT / "asic/gds/build/rv32/run/final"
    if not (final / "def/rv32_top.def").exists():
        recorded("rv32", "没有找到布好线的处理器：先运行 make gds D=rv32，十几分钟")
    lib = FULL / "libs.ref/sky130_fd_sc_hd/lib"
    rows = []
    for corner, name in (("nom", "tt_025C_1v80"), ("max", "ss_100C_1v60"), ("min", "ff_n40C_1v95")):
        seen = []
        for lef_res in (True, False):
            spef = openrcx(final / "def/rv32_top.def", f"rv32_{corner}_{'lef' if lef_res else 'table'}", lef_res, corner)
            (B / "sta.tcl").write_text(f"""read_liberty {{{lib}/sky130_fd_sc_hd__{name}.lib}}
read_verilog {{{final}/nl/rv32_top.nl.v}}
link_design rv32_top
read_sdc {{{final}/sdc/rv32_top.sdc}}
read_spef {spef}
set_propagated_clock [all_clocks]
set p [lindex [find_timing_paths -from [all_registers -clock_pins] -to [all_registers -data_pins] -path_delay max] 0]
puts "SLACK [get_property $p slack]"
""")
            slack = float(re.search(r"^SLACK (\S+)", tool(["sta", "-exit", "-no_splash", "sta.tcl"]), re.M)[1])
            nets = spef_sum(spef).values()
            seen.append((sum(r for r, _ in nets) / 1000, sum(c for _, c in nets) / 1000, slack))
        (r1, c1, s1), (r2, c2, s2) = seen
        if abs(c1 - c2) > 0.05:
            sys.exit(f"两次的电容不一样：{c1:.2f} 和 {c2:.2f} pF，不该这样")
        rows.append([corner, f"{r1:.0f}", f"{r2:.0f}", f"+{100 * (r2 / r1 - 1):.0f}%", f"{c1:.1f}", f"{s1:.3f}", f"{s2:.3f}", f"{1000 * (s1 - s2):.0f}"])
    print("rv32，同一份布好线的版图，只换电阻的来源。电容两次都一样：")
    print(table(["角", "电阻之和 kΩ：LEF", "表", "多", "电容 pF", "最慢的路余量 ns：LEF", "表", "少 ps"], rows))


if __name__ == "__main__":
    what = (sys.argv[1:] or ["wires"])[0]
    if what not in ("wires", "rv32"):
        sys.exit(__doc__)
    if not (have("magic") and have("openroad")):
        recorded(what, "没有装 Magic 和 OpenROAD")
    B.mkdir(exist_ok=True)
    {"wires": cmd_wires, "rv32": cmd_rv32}[what]()
