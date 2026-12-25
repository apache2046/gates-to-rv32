#!/usr/bin/env python3
"""用归纳法证明流水线内部的不变量（make inv 调用）。

用法：python3 -B inv.py --files "a.sv … core_pipe.sv" --defs "-DCORE=core_pipe …" [--skip i_pc] [--base 10]
不变量写在 pipe_inv.svh 里，插到处理器的一个副本里再证。分两步，两步都成立，才等于“永远成立”：
  起点   从复位开始的 --base 个周期之内，没有任何指令序列能违反它们
  归纳   随便挑一个状态，只要这些不变量此刻都成立，下一个周期就还都成立
--skip 名字  先拿掉某一条，看看少了它归纳还走不走得通
"""
from __future__ import annotations

import argparse
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

SBY = """[options]
mode {mode}
depth {depth}
[engines]
smtbmc yices
[script]
read_verilog -formal -sv {defs} {names}
prep -top core_pipe
[files]
{files}
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--files", required=True)
    ap.add_argument("--defs", default="")
    ap.add_argument("--skip", default="")
    ap.add_argument("--base", type=int, default=10)
    a = ap.parse_args()
    build = Path("build")
    build.mkdir(exist_ok=True)
    skip = set(filter(None, a.skip.split(",")))
    names = re.findall(r"^\s*(i_\w+):", (HERE / "pipe_inv.svh").read_text(encoding="utf-8"), re.M)
    if skip - set(names):
        print(f"没有这些不变量：{' '.join(sorted(skip - set(names)))}。有：{' '.join(names)}")
        return 2
    inv = "".join(line for line in (HERE / "pipe_inv.svh").read_text(encoding="utf-8").splitlines(True) if not any(f"{s}:" in line for s in skip))
    files = a.files.split()
    core = next(f for f in files if Path(f).name.startswith("core_pipe"))
    text = Path(core).read_text(encoding="utf-8")
    at = text.rindex("endmodule")
    # 参数的默认值换成命令行给的（顶层模块没有人例化它，只能这样给）
    for name, val in re.findall(r"\.(\w+)\((\d+)\)", a.defs):
        text, n = re.subn(rf"(parameter\s+[^=\n]*\b{name}\s*=\s*)[^,\n/]+", rf"\g<1>{val}", text, count=1)
        at = text.rindex("endmodule")
        if not n:
            print(f"没有参数 {name}")
            return 2
    made = build / "inv_core_pipe.sv"
    made.write_text(text[:at] + inv + text[at:], encoding="utf-8")
    lines = made.read_text(encoding="utf-8").split("\n")
    all_files = [str(made) if f == core else f for f in files]
    print(f"{len(names) - len(skip)} 条不变量" + (f"，先不用 {'、'.join(sorted(skip))}" if skip else ""))

    ok = True
    for what, mode, depth in ((f"起点：从复位开始 {a.base} 个周期", "bmc", a.base), ("归纳：从任意一个满足它们的状态走一步", "prove", 1)):
        tag = build / f"inv_{mode}"
        defs = " ".join(t for t in shlex.split(a.defs) if not t.startswith("-DCORE_PARAMS"))
        Path(f"{tag}.sby").write_text(SBY.format(mode=mode, depth=depth, defs=defs, names=" ".join(Path(f).name for f in all_files), files="\n".join(all_files)), encoding="utf-8")
        t = time.time()
        p = subprocess.run(["sby", "-f", "-d", str(tag), f"{tag}.sby"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env(), stdin=subprocess.DEVNULL)
        if p.returncode == 0:
            print(f"PASS  {what}（{time.time() - t:.0f} s）")
            continue
        ok, bad = False, []
        for m in re.finditer(r"(?:Assert failed|failed assertion).*?inv_core_pipe\.sv:(\d+)", p.stdout):
            label = re.match(r"\s*(i_\w+):", lines[int(m.group(1)) - 1])
            if label and label.group(1) not in bad:
                bad.append(label.group(1))
        if not bad:
            print("\n".join(p.stdout.rstrip().split("\n")[-20:]))
        print(f"FAIL  {what}：{'、'.join(bad) or '没有得出结论'} 不成立")
        if mode == "bmc":
            print("      这是真的违反：从复位出发走得到")
            break
        print("      出发的状态不一定走得到。先确认它真的成立，再找一条能把它排除掉的不变量")
    if ok:
        print("PASS  永远成立：起点成立，每走一步还成立")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
