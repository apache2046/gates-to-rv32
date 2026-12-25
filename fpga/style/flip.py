"""把网表里一张查找表的真值表改错一位，检查门级仿真的测试台抓不抓得住。

    python3 flip.py build/tone_gate.v                 最后一张查找表
    python3 flip.py build/run.v u_uart.u_tx           名字里带这几个字的最后一张
"""
import re
import sys
from pathlib import Path

path, want = Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else ""
text = path.read_text(encoding="utf-8")
luts = [m for m in re.finditer(r"INIT\(16'h([0-9a-f]+)\)\s*\)\s*(\\\S+|\w+)", text) if want in m[2]]
if not luts:
    sys.exit(f"网表里没有名字带 {want} 的查找表")
at = luts[-1]
new = f"{int(at[1], 16) ^ 0x0100:04x}"
path.write_text(text[:at.start(1)] + new + text[at.end(1):], encoding="utf-8")
print(f"改错一张查找表（{at[2].lstrip(chr(92))}）：{at[1].zfill(4)} → {new}")
