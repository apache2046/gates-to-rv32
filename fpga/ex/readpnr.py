"""对答案：从同一份报告里算出五个数。

    python3 ex/readpnr.py ex/readpnr.txt
"""
import re
import sys
from pathlib import Path


def main() -> int:
    rows = re.findall(r"^ *([\d.]+) +([\d.]+) ns  其中连线 +([\d.]+)  (\S+)", Path("ex/pnr_report.txt").read_text(encoding="utf-8"), re.M)
    total, wire = float(rows[-1][1]), sum(float(r[2]) for r in rows)
    want = [total, 1000 / total, 100 * wire / total, 20 - total, rows[0][3]]
    mine = [re.sub(r"(?<=\d)\s*(ns|MHz|[%％])$", "", t.rpartition("=")[2].strip()) for t in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if "=" in t and not t.startswith("#")]
    wrong = 0
    for i, (w, m) in enumerate(zip(want, mine), 1):
        try:
            ok = m.startswith("u_") and m in w.split(".") if isinstance(w, str) else abs(float(m) - w) < (0.6 if i == 3 else 0.11)
        except ValueError:
            ok = False
        wrong += not ok
        print(f"第 {i} 题：{m}  {'对' if ok else '不对'}")
    print(f"FAIL  错了 {wrong} 题" if wrong or len(mine) != 5 else "PASS  报告读对了")
    return 1 if wrong or len(mine) != 5 else 0


if __name__ == "__main__":
    sys.exit(main())
