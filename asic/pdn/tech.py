"""SKY130 的线和通孔：电阻、允许的电流、厚度。这一章的程序都从这里取数。

出处：PDK 的技术 LEF（open_pdks 18519922fbe6，libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef），逐条照抄：
    R_SHEET   RESISTANCE RPERSQ          每个方块多少欧（一段线的电阻 = 它 × 长 ÷ 宽）
    R_VIA     RESISTANCE                 一个通孔多少欧
    I_WIRE    DCCURRENTDENSITY AVERAGE   每微米线宽最多几毫安（平均值，结温 90 °C）
    I_RMS     ACCURRENTDENSITY RMS       同上，均方根值
    I_VIA     DCCURRENTDENSITY AVERAGE   一个通孔最多几毫安（平均值，结温 90 °C）
    THICK     THICKNESS                  厚度，微米
装了 LibreLane 的话，make check 会拿它们和 LEF 再对一遍。
"""

R_SHEET = {"li1": 12.8, "met1": 0.125, "met2": 0.125, "met3": 0.047, "met4": 0.047, "met5": 0.0285}
R_VIA = {"mcon": 9.30, "via": 4.50, "via2": 3.41, "via3": 3.41, "via4": 0.38}
I_WIRE = {"met1": 2.8, "met2": 2.8, "met3": 6.8, "met4": 6.8, "met5": 10.17}
I_RMS = {"met1": 6.1, "met2": 6.1, "met3": 14.9, "met4": 14.9, "met5": 22.34}
I_VIA = {"mcon": 0.36, "via": 0.29, "via2": 0.48, "via3": 0.48, "via4": 2.49}
THICK = {"met1": 0.35, "met2": 0.35, "met3": 0.8, "met4": 0.8, "met5": 1.2}
PITCH = {"met1": 0.34, "met2": 0.46, "met3": 0.68, "met4": 0.92, "met5": 3.40}          # 走线轨道的间距，微米
ZH = {"met1": "第 1 层", "met2": "第 2 层", "met3": "第 3 层", "met4": "第 4 层", "met5": "第 5 层"}

# 轨道和电源条交叉的地方，从第 1 层到第 4 层有一摞通孔：每层几个（取自 DEF 的 VIAS）
STACK = {"via": 5, "via2": 4, "via3": 4}
VIA4_CUT, VIA4_GAP, VIA4_RIM = 0.8, 0.8, 0.31               # 4 – 5 层的通孔：边长、间距、第 5 层要多包出多少
R_STACK = sum(R_VIA[k] / n for k, n in STACK.items())


def via4_cuts(width: float) -> int:
    """两根一样宽的电源条交叉，中间放得下几个 4 – 5 层的通孔。"""
    return max(1, int((width - 2 * VIA4_RIM + VIA4_GAP) / (VIA4_CUT + VIA4_GAP) + 1e-9)) ** 2


def pad(s: str, n: int) -> str:
    """补空格到 n 格宽，一个汉字占两格：程序打印表格都用它。"""
    return s + " " * (n - sum(2 if ord(c) > 0x2e80 else 1 for c in s))


def tlef_mismatch(text: str) -> list[str]:
    """拿技术 LEF 的原文核对上面的表，返回对不上的条目。"""
    layer, bad, seen = "", [], set()
    want = {"RPERSQ": R_SHEET, "RES": R_VIA, "AVG": {**I_WIRE, **I_VIA}, "RMS": I_RMS, "THICK": THICK}

    def test(table: str, value: float) -> None:
        if layer in want[table]:
            seen.add((table, layer))
            if abs(want[table][layer] - value) > 1e-9:
                bad.append(f"{layer} {table}：表里 {want[table][layer]}，LEF 里 {value}")
    for line in text.splitlines():
        w = line.replace(";", " ").split()
        if w[:1] == ["LAYER"] and len(w) == 2:
            layer = w[1]
        elif w[:2] == ["RESISTANCE", "RPERSQ"]:
            test("RPERSQ", float(w[2]))
        elif w[:1] == ["RESISTANCE"] and w[1] != "OHMS":          # 开头 UNITS 里也有一行 RESISTANCE OHMS 1
            test("RES", float(w[1]))
        elif w[:2] == ["DCCURRENTDENSITY", "AVERAGE"]:
            test("AVG", float(w[2]))
        elif w[:2] == ["ACCURRENTDENSITY", "RMS"]:
            test("RMS", float(w[2]))
        elif w[:1] == ["THICKNESS"]:
            test("THICK", float(w[1]))
    return bad + [f"LEF 里没有找到 {ly} 的 {t}" for t, tab in want.items() for ly in tab if (t, ly) not in seen]
