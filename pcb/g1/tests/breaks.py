#!/usr/bin/env python3
"""故意把板子焊错，通电，看它是不是停在该停的那一步，并且说得出该看哪几个器件。不需要 KiCad。

    breaks.py              先通一次好板的电，再试五块焊错的板，两三分钟
    breaks.py --only 3     只试第 3 种
"""
import argparse
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import boot  # noqa: E402

# (错在哪里, 怎样弄坏, 应当停在第几步, 停下来的那句话里应当点到谁)
CASES = [
    ("flash 的两根数据线接反", {"swap": [("U2.2", "U2.5")]}, 3, "U2"),
    ("复位线漏焊了上拉电阻", {"without": ["R18"]}, 2, "R18"),
    ("1.2 V 稳压器的使能脚没有焊上", {"cut": ["U6.3"]}, 1, "U6"),
    ("缓冲器的一路方向反了", {"swap": [("U9.2", "U9.3")]}, 5, "U9"),
    ("存储卡的命令线和数据线接反", {"swap": [("J4.3", "J4.7")]}, 9, "J4"),
]


def said(text: str) -> str:
    """模型或者测试台停下来时说的那句话。"""
    m = re.findall(r"FAIL +([^\n]+)", text)
    return m[-1].strip() if m else "（什么也没有说）"


def one(k: int) -> tuple[bool, str]:
    name, how, step, who = CASES[k]
    rc, text = boot.boot(**how, folder=f"bad{k + 1}")
    at = boot.where(text)
    ok = rc != 0 and at.startswith(f"停在第 {step} 步") and who in at
    word = "抓住了" if ok else "没有抓对"
    return ok, f"  {word}  {name}\n          {said(text)}\n          {at}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", type=int)
    a = ap.parse_args()
    if not boot.ready():
        return 0
    good = True
    if not a.only:
        rc, text = boot.boot(folder="good")            # 好板要一路走完：不然抓住谁都不算数
        good = rc == 0
        last = [t for t in text.splitlines() if t.startswith("PASS")]
        print(f"  好板    {last[0]}" if good else f"FAIL  好板也起不来：{said(text)}；{boot.where(text)}")
        if not good:
            return 1
    todo = [a.only - 1] if a.only else range(len(CASES))
    with ThreadPoolExecutor(2) as pool:                # 两块板同时通电
        results = list(pool.map(one, todo))
    for _, words in results:
        print(words)
    caught = sum(ok for ok, _ in results)
    ok = caught == len(results)
    print(f"{'PASS' if ok else 'FAIL'}  焊错的板 {len(results)} 块，{caught} 块停在该停的地方")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
