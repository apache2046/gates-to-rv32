"""把一份设计综合到 ECP5，检查它用的资源有没有超过限制。功能由测试台检查，这里只管大小。

    python3 ex/limit.py ex/onemul.sv "MULT18X18D == 1" "LUT <= 300"

LUT 已经折算过：LUT4 算 1 个，CCU2C 算 2 个，TRELLIS_DPR16X4 算 6 个。
"""
import operator
import re
import subprocess
import sys
from pathlib import Path

OPS = {"==": operator.eq, "<=": operator.le}


def main() -> int:
    src, limits = Path(sys.argv[1]), sys.argv[2:]
    stat = Path("build") / f"limit_{src.stem}.stat"
    p = subprocess.run(["yosys", "-q", "-p", f"read_verilog -sv {src}; synth_ecp5 -top {src.stem}; tee -q -o {stat} stat"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        print(p.stdout[-800:] + "\nFAIL  综合不过")
        return 1
    n = {k: int(v) for v, k in re.findall(r"^\s+(\d+)\s+([A-Z]\w+)\s*$", stat.read_text(encoding="utf-8"), re.M)}
    n["LUT"] = n.get("LUT4", 0) + 2 * n.get("CCU2C", 0) + 6 * n.get("TRELLIS_DPR16X4", 0)
    bad = 0
    for text in limits:
        name, op, want = text.split()
        ok = OPS[op](n.get(name, 0), int(want))
        bad += not ok
        print(f"{'  ' if ok else '✗ '}{name} 用了 {n.get(name, 0)}，要求 {op} {want}")
    print(f"FAIL  练习 {src.stem}：资源超了" if bad else f"PASS  练习 {src.stem}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
