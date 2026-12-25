#!/usr/bin/env python3
"""make fv 调用：用的是 ../../tb/fv.py，换上能看两个退休口的环境 fv_wide.sv，再把三个部件换成任意取值的替身 any_*.sv。

求解器默认用 bitwuzla：同样看 7 个周期，它几十秒证完，yices 四分钟还没有结果。FVFLAGS="--engine 'btor btormc'" 换一个。
FVFLAGS="--skip 8" 前 8 个周期只走过去，不查：已经证过了，或者只想看后面的，这样快得多。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tb"))
import fv  # noqa: E402  （cpu/tb/fv.py）

args = sys.argv[1:]
k = args.index("--files") + 1
stand_ins = {f"{n}.sv": str(HERE / f"any_{n}.sv") for n in ("btb", "muldiv", "csr")}
args[k] = " ".join(stand_ins.get(Path(f).name, f) for f in args[k].split())
if "--engine" not in args:
    args += ["--engine", "smtbmc bitwuzla"]
skip = 0
if "--skip" in args:
    i = args.index("--skip")
    skip = int(args[i + 1])
    del args[i:i + 2]
    fv.TEMPLATE = fv.TEMPLATE.replace("depth {depth}\n", f"depth {{depth}}\nskip {skip}\n")
rc = fv.main([*args, "--env", str(HERE / "fv_wide.sv")])
if skip and rc == 0:
    print(f"      注意：前 {skip} 个周期没有查")
sys.exit(rc)
