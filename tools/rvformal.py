#!/usr/bin/env python3
"""rvformal —— 为 cpu/ 里的处理器生成一份 SymbiYosys 配置并运行（make fv 调用）。

用法：python3 tools/rvformal.py --core rv32_single --rtl "rtl/a.sv rtl/b.sv …" [--mode bmc|prove|cover]
                                 [--depth N] [--name fv] [--same-cycle-bus] [--full]
在 cpu/ 目录下运行。配置写到 build/<name>.sby，结果在 build/<name>/；默认只打印结论那几行。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "book"))
from env import tool_env  # noqa: E402

TEMPLATE = """[options]
mode {mode}
depth {depth}

[engines]
smtbmc yices

[script]
read_verilog -formal -sv -DCORE={core}{defs} {names}
prep -top fv_core

[files]
{files}
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--core", default="rv32_single")
    ap.add_argument("--rtl", required=True)
    ap.add_argument("--mode", default="bmc")
    ap.add_argument("--depth", type=int, default=6)
    ap.add_argument("--name", default="fv")
    ap.add_argument("--same-cycle-bus", action="store_true")
    ap.add_argument("--defs", default="", help="原样传给 read_verilog 的 -D 选项")
    ap.add_argument("--misaligned", action="store_true", help="去掉“访存地址对齐”这条假设")
    ap.add_argument("--full", action="store_true", help="打印 sby 的全部输出")
    a = ap.parse_args(argv)

    files = a.rtl.split() + ["tb/rv_spec.sv", "tb/fv_core.sv"]
    extra = "".join(" " + d for d in a.defs.split() if d.startswith("-D") and not d.startswith("-DCORE="))
    build = Path("build")
    build.mkdir(exist_ok=True)
    sby = build / f"{a.name}.sby"
    sby.write_text(TEMPLATE.format(mode=a.mode, depth=a.depth, core=a.core, defs=(" -DSAME_CYCLE_BUS" if a.same_cycle_bus else "") + (" -DMISALIGNED" if a.misaligned else "") + extra,
                                   names=" ".join(Path(f).name for f in files), files="\n".join(files)), encoding="utf-8")
    run = subprocess.run(["sby", "-f", "-d", str(build / a.name), str(sby)], capture_output=True, text=True, env=tool_env())
    out = run.stdout + run.stderr
    if a.full:
        print(out, end="")
    else:
        for line in out.split("\n"):
            line = re.sub(r"^SBY [0-9:]+ ", "", line)
            if re.search(r"summary: (?!Elapsed)|DONE|ERROR", line):
                print(line)
    return run.returncode


if __name__ == "__main__":
    sys.exit(main())
