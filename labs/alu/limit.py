"""练习的第二道关：功能对了，再看用了多少硬件。映射到 iCE40，数某一种单元，超过上限就不通过。

    python3 limit.py 模块 "文件 文件" SB_LUT4 300 查找表
"""
import re
import subprocess
import sys

top, files, cell, limit, name = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
r = subprocess.run(["yosys", "-p", f"read_verilog -sv {files}; synth_ice40 -top {top} -flatten; stat"],
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
if r.returncode:
    print(r.stdout[-800:])
    print("FAIL  综合没有通过")
    sys.exit(1)
stat = r.stdout[r.stdout.rindex("Printing statistics"):]
m = re.search(rf"^\s*(\d+)\s+{cell}\s*$", stat, re.M)
n = int(m.group(1)) if m else 0
if n > limit:
    print(f"FAIL  {top}：用了 {n} 个{name}，上限是 {limit}")
    sys.exit(1)
print(f"PASS  {top}：用了 {n} 个{name}，没有超过上限 {limit}")
