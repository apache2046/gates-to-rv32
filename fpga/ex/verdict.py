"""对答案：用 pnr/ab.py 把三组数各算一遍。

    python3 ex/verdict.py ex/verdict.txt
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, "pnr")
import ab  # noqa: E402


def main() -> int:
    wrong = seen = 0
    for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
        m = re.match(r"(\S)  改前 ([\d. ]+?)  改后 ([\d. ]+?) = (.*)$", line)
        if not m:
            continue
        seen += 1
        r = ab.compare([float(x) for x in m[2].split()], [float(x) for x in m[3].split()])
        want = "分不出" if r["p"] >= 0.05 else "快了" if r["gain"] > 0 else "慢了"
        ok = m[4].strip() == want
        wrong += not ok
        print(f"{m[1]}：你说“{m[4].strip()}”，{'对' if ok else '不对'}（中位数差 {r['gain']:+.1f}%，p = {r['p']:.3f}）")
    print(f"FAIL  错了 {wrong} 题" if wrong or seen != 3 else "PASS  三次都判断对了")
    return 1 if wrong or seen != 3 else 0


if __name__ == "__main__":
    sys.exit(main())
