#!/usr/bin/env python3
"""把生产文件改坏一处，看哪种检查发现得了：bugs/ 里每份说明改一处，抄到 build/bad_* 里，原来的文件不动。

    python3 bugs.py            六处全做一遍
    python3 bugs.py pen        只做一处，打印电气测试和能力检查的全文
"""
from __future__ import annotations

import sys
from pathlib import Path

import dfm
import etest
from files import Files, spoil

HERE = Path(__file__).resolve().parent


def examine(name: str) -> tuple[dict, str, str]:
    """改坏，再查。返回说明、电气测试的话、能力检查的话。"""
    folder, said = spoil(HERE / "bugs" / f"{name}.txt")
    test = etest.verdict(etest.test_files(Files(folder=folder)))
    size = dfm.measure(Files(res=20, folder=folder))
    maker = next(m for m in dfm.makers(2) if m["maker"] == "JLCPCB")
    return said, test, dfm.verdict(dfm.judge(size, maker))


def main() -> int:
    names = sys.argv[1:] or sorted(p.stem for p in (HERE / "bugs").glob("*.txt"))
    missed = 0
    for n in names:
        said, test, fab = examine(n)
        lines = test.split("\n")
        if len(names) == 1:
            print(f"{said['说明']}\n改的是 {said['文件']}\n{test}\n能力检查（JLCPCB）：{fab}")
        else:
            print(f"{n:<7}{said['说明']}")
            print(f"       电气测试：{'；'.join(lines[:-1]) or '没有发现'}")
            print(f"       能力检查：{fab if '要改' in fab else '没有发现'}")
        missed += said["该发现"] not in test + fab
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
