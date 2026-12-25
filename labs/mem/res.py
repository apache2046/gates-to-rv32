"""把 Yosys 的 stat 报告压成几行：查找表、触发器、几种 RAM 各用了多少。
由 make ice40-NAME / ecp5-NAME / gates-NAME 调用。"""
import re
import sys
from pathlib import Path

# 归到哪一类 → 单元名（正则）
KINDS = [
    ("块 RAM", r"SB_RAM40_4K\w*|DP16KD|PDPW16KD"),
    ("LUT RAM", r"TRELLIS_DPR16X4"),
    ("触发器", r"SB_DFF\w*|TRELLIS_FF|\$_S?DFFE?_\w+"),
    ("查找表", r"SB_LUT4|LUT4"),
    ("小选择器", r"PFUMX|L6MUX21"),
    ("进位单元", r"SB_CARRY|CCU2C"),
    ("二选一", r"\$_MUX_"),
    ("其他门", r"\$_(?!MUX_|S?DFFE?_)\w+"),
]
SIZE = {"SB_RAM40_4K": "每块 4096 位", "DP16KD": "每块 18432 位", "PDPW16KD": "每块 18432 位", "TRELLIS_DPR16X4": "每个 16 × 4 位"}


def pad(s: str, width: int) -> str:
    """补空格到固定宽度；一个汉字占两格。"""
    return s + " " * max(0, width - sum(2 if ord(c) > 0x2e80 else 1 for c in s))


def main() -> int:
    text = Path(sys.argv[1]).read_text(encoding="utf-8")
    tail = text[text.rfind("==="):]
    cells = {k: int(n) for n, k in re.findall(r"^\s+(\d+)\s+(SB_\w+|TRELLIS_\w+|DP16KD|PDPW16KD|LUT4|PFUMX|L6MUX21|CCU2C|\$_\w+)$", tail, re.M)}
    print(f"{sys.argv[2]}：")
    for name, rx in KINDS:
        hit = {k: n for k, n in cells.items() if re.fullmatch(rx, k)}
        if hit:
            note = "、".join(dict.fromkeys(SIZE[k] for k in hit if k in SIZE))
            print(f"  {pad(name, 10)}{sum(hit.values()):6}" + (f"   （{note}）" if note else ""))
    if any(k.startswith("$_") for k in cells):
        print(f"  {pad('单元总数', 10)}{sum(cells.values()):6}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
