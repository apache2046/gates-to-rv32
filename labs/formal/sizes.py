"""证明只对跑过的那组参数有效。同一套断言和不变式，换几种深度和位宽，各证明一遍。

    python3 -B sizes.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZES = [(2, 8), (4, 1), (4, 8), (8, 8), (16, 8), (16, 32), (64, 32)]


def main() -> int:
    bad = 0
    for depth, width in SIZES:
        d = HERE / "build" / "sizes" / f"d{depth}_w{width}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "x.sby").write_text("[options]\nmode prove\ndepth 6\n[engines]\nsmtbmc yices\n[script]\n"
                                 f"read_slang -D FORMAL -D INVARIANT --no-synthesis-define -G DEPTH={depth} -G WIDTH={width} --top fifo_fv fifo.sv fifo_chk.sv fifo_fv.sv\n"
                                 "prep -top fifo_fv\n[files]\n" + "".join(f"{HERE / f}\n" for f in ("fifo.sv", "fifo_chk.sv", "fifo_fv.sv")))
        out = subprocess.run(["sby", "-f", "x.sby"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
        ok = "successful proof by k-induction" in out
        bad += not ok
        m = re.search(r"DONE \((\w+)", out)
        print(f"DEPTH = {depth:<3} WIDTH = {width:<3} {'证明成立' if ok else m.group(1) if m else 'ERROR'}", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
