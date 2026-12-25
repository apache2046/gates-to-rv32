"""对答案：每一行重新算一遍。

    python3 ex/baud.py ex/baud.txt
"""
import re
import sys
from pathlib import Path

rows = re.findall(r"^(\d+) MHz 跑 (\d+) = (.*)$", Path(sys.argv[1]).read_text(encoding="utf-8"), re.M)
wrong = 0
for mhz, b, mine in rows:
    clk, b = int(mhz) * 1000000, int(b)
    d = (clk + 8 * b) // (16 * b)
    err = 100 * (clk / (16 * d) / b - 1)
    p = mine.split()
    try:
        ok = len(p) == 3 and int(p[0]) == d and abs(float(p[1].rstrip("%％")) - err) < 0.02 and p[2] == ("能" if abs(err) <= 2 else "不能")
    except ValueError:
        ok = False
    wrong += not ok
    print(f"{mhz} MHz，{b}：{mine}  {'对' if ok else '不对'}")
print(f"FAIL  错了 {wrong} 行" if wrong or len(rows) != 4 else "PASS  四行全对")
sys.exit(1 if wrong or len(rows) != 4 else 0)
