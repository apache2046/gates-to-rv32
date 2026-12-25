"""同一份代码交给三个工具，各自有没有意见。用法：make tools3，或者 python3 -B tools3.py [文件.sv]"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

src = sys.argv[1] if len(sys.argv) > 1 else "bugs/widths_lint.sv"
top = re.search(r"^module (\w+)", (HERE / src).read_text(encoding="utf-8"), re.M).group(1)
(HERE / "build").mkdir(exist_ok=True)


def run(cmd: list[str]) -> tuple[int, str]:
    r = subprocess.run(cmd, cwd=HERE, env=tool_env(), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def report(tool: str, rc: int, found: list[str], ok: str) -> None:
    said = f"{len(found)} 条警告" + ("：" if found else "") + "，".join(found)
    print(f"{tool:<10}{ok if rc == 0 or found else '出错'}，{said}")


rc, out = run(["iverilog", "-g2012", "-Wall", "-Wno-timescale", "-s", top, "-o", "build/tools3.vvp", src])
report("Icarus", rc, re.findall(r":(\d+): warning", out), "编译通过")
rc, out = run(["verilator", "--lint-only", "-Wall", "-Wno-DECLFILENAME", "--quiet", "--top-module", top, src])
report("Verilator", rc, [f"第 {n} 行 {w}" for w, n in re.findall(r"^%Warning-(\w+): [^:]+:(\d+)", out, re.M)], "检查完毕")
rc, out = run(["yosys", "-p", f"read_verilog -sv {src}; synth -top {top}; stat"])
# ABC 是 Yosys 里负责化简的部分，它的提示说的是自己的步骤，和代码无关，不算
report("Yosys", rc, re.findall(r"^(?!ABC)(?:\S+: )?Warning: .*$", out, re.M), "综合通过")
