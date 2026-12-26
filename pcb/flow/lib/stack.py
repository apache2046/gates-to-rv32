"""叠层：一块板从上到下每一层是什么、多厚、介电常数多少。

pcbnew 的 Python 接口改不了叠层，所以等它保存以后直接改 .kicad_pcb：反正那也是一个 s 表达式。
四层的数值是嘉立创公布的 JLC04161H-7628 和 -3313（https://jlcpcb.com/impedance，2026 年 12 月
查阅）；两层板厂家只给总厚 1.6 mm，中间的板材按总厚减去两面的铜和阻焊来填。
"""
from __future__ import annotations

from pathlib import Path

from .sexp import S, dumps, kid, kids, loads

# (种类, 厚度毫米, 材料, 介电常数, 损耗角正切)；铜层只写厚度
STACKS = {
    "2-layer 1.6 mm": [
        ("copper", 0.035), ("core", 1.51, "FR4", 4.5, 0.02), ("copper", 0.035)],
    "JLC04161H-7628": [
        ("copper", 0.035), ("prepreg", 0.2104, "7628", 4.4, 0.02),
        ("copper", 0.0152), ("core", 1.065, "FR4", 4.6, 0.02), ("copper", 0.0152),
        ("prepreg", 0.2104, "7628", 4.4, 0.02), ("copper", 0.035)],
    "JLC04161H-3313": [
        ("copper", 0.035), ("prepreg", 0.0994, "3313", 4.1, 0.02),
        ("copper", 0.0152), ("core", 1.265, "FR4", 4.6, 0.02), ("copper", 0.0152),
        ("prepreg", 0.0994, "3313", 4.1, 0.02), ("copper", 0.035)],
}
MASK = 0.0152                                          # 阻焊，每面


def names(n: int) -> list[str]:
    """n 层铜，从上到下在 KiCad 里叫什么。"""
    return ["F.Cu"] + [f"In{i}.Cu" for i in range(1, n - 1)] + ["B.Cu"]


def thickness(stack: str) -> float:
    return round(sum(x[1] for x in STACKS[stack]) + 2 * MASK, 4)


def patch(pcb: Path, stack: str) -> float:
    """把叠层写进电路板文件，返回总厚度。"""
    n = loads(pcb.read_text(encoding="utf-8"))
    layers = STACKS[stack]

    def mask(side, word):
        return S("layer", f"{side}.Mask", S("type", f"{word} Solder Mask"), S("color", "Green"),
                 S("thickness", MASK), S("material", "LPI"), S("epsilon_r", 3.8),
                 S("loss_tangent", 0))

    c = S("stackup", S("layer", "F.SilkS", S("type", "Top Silk Screen")),
          S("layer", "F.Paste", S("type", "Top Solder Paste")), mask("F", "Top"))
    copper = iter(names(sum(x[0] == "copper" for x in layers)))
    k = 0
    for kind, mm, *rest in layers:
        if kind == "copper":
            c.append(S("layer", next(copper), S("type", "copper"), S("thickness", mm)))
        else:
            k += 1
            c.append(S("layer", f"dielectric {k}", S("type", kind), S("thickness", mm),
                       S("material", rest[0]), S("epsilon_r", rest[1]), S("loss_tangent", rest[2])))
    c += [mask("B", "Bottom"), S("layer", "B.Paste", S("type", "Bottom Solder Paste")),
          S("layer", "B.SilkS", S("type", "Bottom Silk Screen")),
          S("copper_finish", "ENIG"), S("dielectric_constraints", False)]
    total = thickness(stack)
    setup = kid(n, "setup")
    for old in kids(setup, "stackup"):
        setup.remove(old)
    setup.insert(1, c)
    general = kid(n, "general")
    for old in kids(general, "thickness"):
        general.remove(old)
    general.insert(1, S("thickness", total))
    pcb.write_text(dumps(n) + "\n", encoding="utf-8")
    return total
