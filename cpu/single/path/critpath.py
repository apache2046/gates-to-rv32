"""把布局布线工具报告的那条最慢的路，按“走到哪里了”分成四段（make critpath 调用，先运行过 make fpga-ecp5）。

用法：python3 path/critpath.py build/ecp5_core_single_s1.log … [--json]
取频率居中的那个种子。分段靠报告里元件的名字：第一次进入寄存器堆、第一次进入数据存储器、第一次回到寄存器堆的写数据口。
综合时逻辑会互相合并，所以分界是大致的，总长是准的。
"""
import json
import re
import sys
from pathlib import Path

MARKS = [("PC → 指令存储器 → 指令", r"^dut\.u_regs\."),
         ("读寄存器 → ALU → 地址", r"^mem\.1\."),
         ("读数据存储器", r"^dut\.u_regs\.regs\.\d+\.\d+_DI"),
         ("对齐 → 选写回的数 → 写入", r"$^")]


def read(path: str) -> dict:
    text = Path(path).read_text()
    mhz = float(re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", text)[-1])
    part = text[text.rindex("Critical path report for clock"):]           # 布线之后的那一份
    part = part[:part.index("ns logic")]
    steps, now, wire = [], 0.0, 0.0                                        # (到达时刻, 其中走线, 进入的元件)
    for line in part.split("\n"):
        m = re.search(r"Info:\s+(clk-to-q|logic|routing|setup)\s+([\d.]+)\s+([\d.]+)\s", line)
        if m:
            now = float(m.group(3))
            wire += float(m.group(2)) if m.group(1) == "routing" else 0.0
        m = re.search(r"Sink (\S+)", line)
        if m:
            steps.append((now, wire, m.group(1)))
    out, t0, w0, at = [], 0.0, 0.0, 0
    for name, rx in MARKS:
        hit = next((k for k in range(at, len(steps)) if re.search(rx, steps[k][2])), None)
        t1, w1 = (steps[hit][0], steps[hit][1]) if hit is not None else (now, wire)
        out.append({"name": name, "ns": round(t1 - t0, 2), "wire": round(w1 - w0, 2)})
        t0, w0, at = t1, w1, hit if hit is not None else at
    return {"mhz": mhz, "total": now, "wire": round(wire, 2), "parts": out,
            "adder": any(re.search(r"\$CCU2_COMB\d\.[ABCD]$", s[2]) for s in steps)}       # 有没有经过加法器的进位链


def main() -> int:
    runs = sorted((read(p) for p in sys.argv[1:] if not p.startswith("--")), key=lambda r: r["mhz"])
    r = runs[len(runs) // 2]
    if any(p["ns"] <= 0 for p in r["parts"]):
        print("FAIL  这条最慢的路没有依次走过四段：", r["parts"])
        return 1
    if "--json" in sys.argv:
        print(json.dumps(r, ensure_ascii=False))
        return 0
    for p in r["parts"]:
        pad = " " * (30 - sum(2 if ord(c) > 0x2e80 else 1 for c in p["name"]))
        print(f"  {p['name']}{pad}{p['ns']:6.2f} ns，其中连线 {p['wire']:5.2f} ns")
    print("  （这条路" + ("经过" if r["adder"] else "没有经过") + " ALU 里的加法器）")
    print(f"  合计{' ' * 26}{r['total']:6.2f} ns，其中连线 {r['wire']:5.2f} ns，也就是最高 {r['mhz']:.1f} MHz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
