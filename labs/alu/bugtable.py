"""把 bugs/ 里每一份写错的 ALU 各测两遍：只用边界值，只用随机数；再看 lint 有没有话说。

    python3 bugtable.py build
"""
import re
import subprocess
import sys

BUGS = [("alu_lt", "拿差的符号位当 slt 的结果"), ("alu_sra", "两种右移写进了一个 ?:"), ("alu_shamt", "移位量用了 b 的全部 32 位"),
        ("alu_cin", "slt、sltu 忘了给减法加 1"), ("alu_wires", "移位量的两根线接反"), ("alu_or", "or 那一行写成了 ^"),
        ("alu_half", "加法器拆成两段，丢了中间的进位")]


def sh(*cmd: str) -> str:
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout


def pad(s: str, w: int, right: bool = False) -> str:
    gap = " " * (w - sum(2 if ord(c) > 0x2e80 else 1 for c in s))
    return gap + s if right else s + gap


build = sys.argv[1]
print(pad("写错的版本", 12) + pad("错在哪", 34) + pad("边界值 640 组", 16, True) + pad("随机数 20000 组", 18, True) + pad("lint", 8, True))
for name, what in BUGS:
    vvp = f"{build}/bt_{name}.vvp"
    sh("iverilog", "-g2012", "-s", "tb_alu", "-o", vvp, "alu_pkg.sv", f"bugs/{name}.sv", "tb_alu.sv")
    corner = re.search(r"边界值 \d+ 组，错 (\d+) 组", sh("vvp", "-n", vvp, "+only=corner")).group(1)
    random = re.search(r"随机数 \d+ 组，错 (\d+) 组", sh("vvp", "-n", vvp, "+only=random")).group(1)
    lint = sh("verilator", "--lint-only", "-Wall", "-Wno-DECLFILENAME", "--quiet", "--top-module", "alu", "alu_pkg.sv", f"bugs/{name}.sv")
    print(pad(name, 12) + pad(what, 34) + pad(f"错 {corner} 组" if corner != "0" else "没发现", 16, True)
          + pad(f"错 {random} 组" if random != "0" else "没发现", 18, True) + pad("有警告" if "%Warning" in lint else "没话说", 8, True))
