"""把收到的一个样本改错一位，校验和也照着改，写成另一个文件：检查 compare.py 抓不抓得住。

    python3 breakit.py build/lascope.log build/broken.log
"""
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")
m = re.search(r"^LA .*\n((?:[0-9a-f ]+\s*\n)+)END ([0-9a-f]{8})", text, re.M)
words = [int(w, 16) for w in m[1].split()]
words[len(words) // 2] ^= 1 << 5                    # 某一条指令的地址差 32 个字节
total = 0
for w in words:
    total = ((total << 5 | total >> 27) & 0xffffffff) ^ w
body = "".join(f"{w:08x}" + ("\n" if i % 8 == 7 or i == len(words) - 1 else " ") for i, w in enumerate(words))
Path(sys.argv[2]).write_text(text[:m.start(1)] + body + f"END {total:08x}" + text[m.end():], encoding="utf-8")
