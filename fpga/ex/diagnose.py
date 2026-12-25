"""对答案。答案存成了摘要，免得一眼看见。

    python3 ex/diagnose.py ex/diagnose.txt
"""
import hashlib
import re
import sys
from pathlib import Path

KEY = ['fd38d3d4e7', '50d2d99507', '67c914df71', '845dc51ec7', '9523b42367', '0f75aadfa4', 'b8553ddcda']
rows = re.findall(r"^(\d)  (.+?) = (.*)$", Path(sys.argv[1]).read_text(encoding="utf-8"), re.M)
right = [hashlib.sha256(f"{n}:{a.strip().upper()}".encode()).hexdigest()[:10] == KEY[int(n) - 1] for n, _, a in rows]
for (n, s, a), ok in zip(rows, right):
    print(f"第 {n} 块，{a.strip()}：{'对' if ok else '不对'}")
good = len(rows) == len(KEY) and all(right)
print("PASS  七块板子都诊断对了" if good else f"FAIL  {len(KEY) - sum(right)} 块不对")
sys.exit(0 if good else 1)
