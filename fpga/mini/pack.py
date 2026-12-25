"""小 FPGA 的后端：网表 → 位流。真的工具（nextpnr、icepack）做的也是这几步，只是每一步都难得多。

    python3 pack.py build/cnt4.json build/cnt4.bits       打包，并打印每个单元做什么

网表来自 Yosys：只剩两种单元，$lut（最多 4 个输入）和 $_DFF_P_（最普通的上升沿触发器）。
"""
import json
import sys
from pathlib import Path

CELLS, SEL_PIN, SEL_ZERO = 16, 16, 24           # 0 – 15 是单元的输出，16 – 23 是输入脚，24 恒为 0


def main() -> int:
    d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    top = next(m for m in d["modules"].values() if "top" in m["attributes"])
    ports = {n: p["bits"] for n, p in top["ports"].items()}
    luts, ffs = [], []
    for name, c in top["cells"].items():
        if c["type"] == "$lut":
            table = [int(b) for b in reversed(c["parameters"]["LUT"])]                     # 第 i 项：输入拼成 i 时的输出
            luts.append({"y": c["connections"]["Y"][0], "a": list(c["connections"]["A"]), "table": table})
        elif c["type"] == "$_DFF_P_":
            ffs.append({"d": c["connections"]["D"][0], "q": c["connections"]["Q"][0]})
        else:
            sys.exit(f"小 FPGA 里没有 {c['type']} 这种东西（{name}）")

    # ── 第 1 步，装箱：触发器的 D 如果正好来自一张只供它用的查找表，两样放进同一个单元；否则查找表只当一段导线 ──
    readers = [b for x in luts for b in x["a"]] + [f["d"] for f in ffs] + ports["out"]
    cells = []
    for f in ffs:
        lut = next((x for x in luts if x["y"] == f["d"] and readers.count(f["d"]) == 1), None)
        if lut:
            luts.remove(lut)
        cells.append({"a": lut["a"] if lut else [f["d"]], "table": lut["table"] if lut else [0, 1], "ff": 1, "y": f["q"]})
    cells += [{"a": x["a"], "table": x["table"], "ff": 0, "y": x["y"]} for x in luts]
    if "1" in ports["out"]:                                                                # 恒为 1 的输出脚：用一个单元造一个 1
        cells.append({"a": [], "table": [1], "ff": 0, "y": "1"})
    if len(cells) > CELLS:
        sys.exit(f"放不下：要 {len(cells)} 个单元，芯片里只有 {CELLS} 个")

    # ── 第 2 步，布局：谁放在几号单元。这里每个单元都够得着每一根线，放哪里都一样，依次放就行 ──
    where = {"0": SEL_ZERO, "x": SEL_ZERO}
    where.update({b: SEL_PIN + i for i, b in enumerate(ports["in"])})
    where.update({c["y"]: i for i, c in enumerate(cells)})

    # ── 第 3 步，布线：给每个输入选择器写上“接第几根线” ──
    def label(s: int) -> str:
        return f"单元{s}" if s < SEL_PIN else f"in[{s - SEL_PIN}]" if s < SEL_ZERO else "0"
    bits = []
    for i in range(CELLS):
        c = cells[i] if i < len(cells) else {"a": [], "table": [0], "ff": 0}
        sel = [where[b] for b in c["a"]] + [SEL_ZERO] * (4 - len(c["a"]))
        table = [c["table"][k & ((1 << len(c["a"])) - 1)] for k in range(16)]              # 没用到的输入怎么变都不影响结果
        bits += table + [c["ff"]] + [s >> k & 1 for s in sel for k in range(5)]
        if i < len(cells):
            init = sum(b << k for k, b in enumerate(table))
            print(f"单元 {i:2d}  真值表 {init:04x}  {'经过触发器' if c['ff'] else '直接输出  '}  输入 0 – 3：{'  '.join(label(s) for s in sel)}")
    sel = [where[b] for b in ports["out"]]
    bits += [s >> k & 1 for s in sel for k in range(5)]
    print("输出脚 0 – 7：" + "  ".join(label(s) for s in sel))

    # ── 第 4 步，写位流：第 0 位在最前面，一行一位 ──
    Path(sys.argv[2]).write_text("\n".join(map(str, bits)) + "\n", encoding="ascii")
    print(f"用了 {len(cells)} / {CELLS} 个单元；位流 {len(bits)} 位，其中管连线的 {CELLS * 20 + 40} 位")
    return 0


if __name__ == "__main__":
    sys.exit(main())
