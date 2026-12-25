"""“先假设下游总是肯收”：加上这一句之后，四个错误版本还剩几个抓得住？

    python3 -B easy.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MISSED = "查不出来"         # sby 给了 PASS，可是设计是错的


def sby(task: str) -> str:
    out = subprocess.run(["sby", "-f", "-d", f"build/fv_{task}", "fifo.sby", task], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    f = re.search(r"failed assertion \S*?(\w+) at \S+ step (\d+)", out)
    return f"第 {f.group(2)} 步，{f.group(1)}" if f else MISSED if "DONE (PASS" in out else "出错了"


def pad(s: str, n: int) -> str:
    return s + " " * max(0, n - sum(2 if ord(c) > 0x2E7F else 1 for c in s))


def main() -> int:
    print(pad("", 14) + pad("不加这句假设", 22) + "加上“下游总是肯收”")
    hidden = 0
    for bug in ("lap", "full32", "push", "elseif"):
        a, b = sby(bug), sby(f"easy_{bug}")
        hidden += b == MISSED
        print(pad(f"fifo_{bug}", 14) + pad(a, 22) + b, flush=True)
    print(f"加上假设之后，{hidden} 个有错的设计“通过”了检查")
    return 0


if __name__ == "__main__":
    sys.exit(main())
