#!/usr/bin/env python3
"""外设这一章的整机实验，逐个跑一遍：该对的要对，故意弄错的要出错。

    python3 periph_check.py            全部（第一次要编译好几个版本的硬件，等几分钟）
    python3 periph_check.py stale boot 只跑名字里有这些字的
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAX = "PLUS=--max 60000000"
# 名字，make 的参数，应当成功吗，输出里要有什么
CASES = [
    ("stale：写回、作废都做了", ["run-stale", "DEFS=-DFIX=1", MAX], True, r"all correct"),
    ("stale：不管 cache，三处都错", ["run-stale", "DEFS=-DFIX=0", MAX], False, r"3 of 3 went wrong"),
    ("stale：换成 write-through，还剩一处", ["run-stale", "DEFS=-DFIX=0", "HW=-GDC_WRITEBACK=0", MAX], False, r"1 of 3 went wrong"),
    ("dmabench：四种搬法的结果都对", ["run-dmabench", MAX], True, r"16384 +\d+ +\d+ +\d+ +\d+"),
    ("xip：在 flash 里执行", ["run-xip", MAX], True, r"same result"),
    ("typing：中断加环形缓冲，一个字不丢", ["run-typing", MAX], True, r"got 44 characters: the quick brown fox jumps over the lazy dog\."),
    ("tear：两块缓冲", ["run-tear", "DEFS=-DBUFFERS=2", "BUFFERS=2", MAX], True, r"drawing takes \d+"),
    ("boots：两次上电", ["twice-boots", MAX], True, r"power-on number 1\s+power-on number 2\s"),
    ("boots：扇区用完了，先擦再写", ["run-boots", "PLUS=--flash build/full.bin@0x80000 --max 60000000"], True, r"power-on number 1\s"),
    ("boot：从 flash 启动", ["boot-hello", MAX], True, r"boot: flash\s+Hello from C!"),
    ("boot：映像坏了，不执行它", ["boot-hello", "IMAGE=--break", "PLUS=--max 1000000"], False, r"boot: flash checksum is wrong, serial"),
    ("serial：从串口启动", ["serial-hello", MAX], True, r"ok\s+Hello from C!"),
]


def main() -> int:
    only = sys.argv[1:]
    (HERE / "build").mkdir(exist_ok=True)
    (HERE / "build/full.bin").write_bytes(bytes(4096))
    bad = 0
    for name, args, good, want in CASES:
        if only and not any(o in name for o in only):
            continue
        p = subprocess.run(["make", "-s", *args], cwd=HERE, capture_output=True, text=True, errors="replace")
        out = p.stdout + p.stderr
        ok = (p.returncode == 0) == good and re.search(want, out) is not None
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}", flush=True)
        if not ok:
            print(out)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
