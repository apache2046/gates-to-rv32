#!/usr/bin/env python3
"""同样几份文件，换个次序交给工具，意思会不会变。

    python3 order.py macro     宏：conf.sv 定义 DEPTH，queue.sv 用它，logger.sv 又定义了一个同名的
    python3 order.py package   包排在用它的模块后面
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = HERE / "build"
CASES = {
    "macro": ("order", "top", [["conf.sv", "queue.sv", "logger.sv", "top.sv"], ["conf.sv", "logger.sv", "queue.sv", "top.sv"]]),
    "package": ("panel/rtl", "lamp", [["panel_pkg.sv", "lamp.sv"], ["lamp.sv", "panel_pkg.sv"]]),
}


def sh(cmd: list[str]) -> tuple[int, str]:
    r = subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def first(out: str) -> str:
    """挑出第一条错误，只留说明，不要路径。"""
    m = re.search(r"(?:error|ERROR|%Error[\w-]*): ?(.*)", out)
    return "报错：" + m.group(1).strip() if m else "报错"


def said(out: str) -> str:
    keep = [t for t in out.split("\n") if t and not re.match(r"- |.*\$finish|.*Verilog", t)]
    return keep[-1] if keep else "通过"


def main() -> None:
    what = sys.argv[1]
    folder, top, orders = CASES[what]
    B.mkdir(exist_ok=True)
    for files in orders:
        paths = [f"{folder}/{f}" for f in files]
        print("次序：" + "  ".join(f for f in files if f != "top.sv"))
        rc, out = sh(["iverilog", "-g2012", "-s", top, "-o", str(B / "order.vvp"), *paths])
        got = first(out) if rc else said(sh(["vvp", "-n", str(B / "order.vvp")])[1]) if what != "package" else "通过"
        print(f"  Icarus      {got}")
        if what == "package":
            rc, out = sh(["verilator", "--lint-only", "--quiet", "--top-module", top, *paths])
            print(f"  Verilator   {first(out) if rc else '通过'}")
            rc, out = sh(["yosys", "-q", "-p", f"read_verilog -sv {' '.join(paths)}; hierarchy -top {top}"])
            print(f"  Yosys       {first(out) if rc else '通过'}")
        else:
            rc, out = sh(["verilator", "--binary", "--quiet", "-Wno-fatal", "-CFLAGS", "-O0", "--top-module", top, "-Mdir", str(B / f"v_order_{what}"), "-o", "sim", *paths])
            print(f"  Verilator   {first(out) if rc else said(sh([str(B / f'v_order_{what}' / 'sim')])[1])}")
        rc, out = sh(["slang", "--top", top, *paths])
        print(f"  slang       {first(out) if rc else '通过'}")


main()
