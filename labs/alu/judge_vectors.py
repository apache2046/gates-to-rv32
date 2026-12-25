"""练习 vectors 的裁判：拿你挑的向量去测 alu.sv 和 bugs/ 里七份写错的 ALU。正确的要放行，写错的都要抓住。

    python3 judge_vectors.py ex/vectors.sv build
"""
import re
import subprocess
import sys

tb, build = sys.argv[1], sys.argv[2]
LIMIT = 8
BUGS = ["alu_lt", "alu_sra", "alu_shamt", "alu_cin", "alu_wires", "alu_or", "alu_half"]


def run(name: str, design: str) -> tuple:
    out = f"{build}/vectors_{name}.vvp"
    c = subprocess.run(["iverilog", "-g2012", "-Wall", "-Wno-timescale", "-s", "tb_vectors", "-o", out, "alu_pkg.sv", design, tb],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if c.returncode:
        print(c.stdout)
        print("FAIL  vectors.sv 没有通过编译")
        sys.exit(1)
    r = subprocess.run(["vvp", "-n", out], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    m = re.search(r"USED (\d+) BAD (\d+)", r.stdout)
    if not m:
        print(r.stdout)
        print("FAIL  没有看到测试台的结果")
        sys.exit(1)
    return int(m.group(1)), int(m.group(2))


used, bad = run("good", "alu.sv")
if bad:
    print("FAIL  vectors：正确的 ALU 也被你判错了，参考模型是不是改动过？")
    sys.exit(1)
if used > LIMIT:
    print(f"FAIL  vectors：用了 {used} 组，最多只能用 {LIMIT} 组")
    sys.exit(1)
missed = 0
for name in BUGS:
    _, hits = run(name, f"bugs/{name}.sv")
    print(f"  {'✓' if hits else '✗'} {name:<10} " + (f"{hits} 组向量发现了它" if hits else "蒙混过关"))
    missed += not hits
if missed:
    print(f"FAIL  vectors：{used} 组向量，还有 {missed} 份写错的没有抓到")
    sys.exit(1)
print(f"PASS  vectors：{used} 组向量抓住了全部 {len(BUGS)} 份写错的 ALU")
