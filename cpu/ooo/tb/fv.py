#!/usr/bin/env python3
"""make fv 调用：和双发射的 fv.py 一样，只是环境换成 fv_ooo.sv。处理器用最小的尺寸（见 Makefile），不然状态太多，求解器走不远。
FVFLAGS="--skip 8" 前 8 个周期只走过去，不查。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CPU = HERE.parents[1]
sys.path.insert(0, str(CPU / "tb"))
import fv  # noqa: E402  （cpu/tb/fv.py）

args = sys.argv[1:]
k = args.index("--files") + 1
stand_ins = {f"{n}.sv": str(CPU / f"dual/tb/any_{n}.sv") for n in ("btb", "muldiv", "csr")}
args[k] = " ".join(stand_ins.get(Path(f).name, f) for f in args[k].split())
if "--engine" not in args:
    args += ["--engine", "smtbmc bitwuzla"]
skip = 0
if "--skip" in args:
    i = args.index("--skip")
    skip = int(args[i + 1])
    del args[i:i + 2]
    fv.TEMPLATE = fv.TEMPLATE.replace("depth {depth}\n", f"depth {{depth}}\nskip {skip}\n")
# 访存队列里有三个小数组，一个周期里前后要读两次：先看哪条取数能走，再拿它的地址。求解器的前端把整个数组当成一个零件，
# 以为信号从它出来又绕了回去，报“组合环”。把数组摊平成一个个触发器，误会就没有了
fv.TEMPLATE = fv.TEMPLATE.replace("prep -top {top}\n", "prep -top {top}\nmemory_map\nopt -fast\n")
rc = fv.main([*args, "--env", str(HERE / "fv_ooo.sv")])
if skip and rc == 0:
    print(f"      注意：前 {skip} 个周期没有查")
sys.exit(rc)
