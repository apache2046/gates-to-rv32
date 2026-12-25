"""练习的第二关：把设计综合到 iCE40，看块 RAM 和触发器的个数合不合要求。由 make ex-… 调用。

用法：python3 judge_res.py 顶层模块 块RAM个数 触发器上限 文件…
"""
import re
import subprocess
import sys


def main() -> int:
    top, bram, ff_max, files = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
    r = subprocess.run(["yosys", "-p", f"read_verilog -sv {' '.join(files)}; synth_ice40 -top {top}"], capture_output=True, text=True)
    if r.returncode:
        print((r.stdout + r.stderr)[-1200:])
        print("FAIL  综合没有成功")
        return 1
    tail = r.stdout[r.stdout.rfind("==="):]
    cells = {k: int(n) for n, k in re.findall(r"^\s+(\d+)\s+(SB_\w+)$", tail, re.M)}
    n_bram = sum(n for k, n in cells.items() if k.startswith("SB_RAM40"))
    n_ff = sum(n for k, n in cells.items() if k.startswith("SB_DFF"))
    got = f"块 RAM {n_bram} 块，触发器 {n_ff} 个"
    if n_bram != bram:
        print(f"FAIL  综合到 iCE40：{got}。应当用 {bram} 块块 RAM。" + ("读放到时钟沿上了吗？" if n_bram < bram else ""))
        return 1
    if n_ff > ff_max:
        print(f"FAIL  综合到 iCE40：{got}。触发器不应当超过 {ff_max} 个")
        return 1
    print(f"PASS  综合到 iCE40：{got}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
