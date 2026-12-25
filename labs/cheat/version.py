#!/usr/bin/env python3
"""用的是哪一份 iverilog，两份混着用会怎样。

    python3 -B version.py            PATH 上一共有几份 iverilog 和 vvp，谁排在最前面，各是什么版本
    python3 -B version.py --mix      把一份编译结果里的版本号改掉，再交给 vvp：真的混用两份时，看到的就是这样
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from sim import B, ENV, HERE, sh


def found(name: str) -> list[str]:
    seen: list[str] = []
    for d in ENV["PATH"].split(os.pathsep):
        p = Path(d) / name
        if p.is_file() and os.access(p, os.X_OK) and str(p) not in seen:
            seen.append(str(p))
    return seen


def mix() -> int:
    good, old = B / "mix.vvp", B / "mix_old.vvp"
    rc, out = sh(["iverilog", "-g2012", "-o", good, "verif/args.sv"])
    text = good.read_text(encoding="utf-8")
    line = re.search(r'^:ivl_version "[^"]*".*$', text, re.M)
    if rc or not line:
        print(out or "编译结果里没有找到版本号")
        return 1
    print("编译结果里记着    " + line[0])
    seen = []
    for other in (':ivl_version "13.0 (stable)" "(v13_0)";', ':ivl_version "14.0 (devel)" "(s20260301-1708-geb2f75a2a)";'):
        old.write_text(text.replace(line[0], other), encoding="utf-8")
        rc, out = sh(["vvp", "-n", old])
        seen.append(rc)
        print(f"改成              {other}\n    vvp 说        {out}（退出码 {rc}）")
    return 0 if seen == [1, 0] else 1                                          # 号码不同就拒绝；号码相同、版本不同，它看不出来


def main(argv: list[str]) -> int:
    if "--mix" in argv:
        return mix()
    for name in ("iverilog", "vvp"):
        for i, p in enumerate(found(name)):
            said = sh([p, "-V"])[1].split("\n")[0]
            short = p.replace(str(HERE.parents[1]) + "/", "")
            print(f"{'用的是' if i == 0 else '  后面'}  {short}\n          {said}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
