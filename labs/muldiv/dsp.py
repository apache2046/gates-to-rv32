"""把 a * b 映射到带乘法器硬块的 FPGA（ECP5），看用掉几个硬块、几个查找表。

    python3 dsp.py 8 16 32
"""
import re
import subprocess
import sys

print("  位宽   查找表   进位单元   MULT18X18D")
for n in sys.argv[1:]:
    r = subprocess.run(["yosys", "-p", f"read_verilog -sv mul.sv; chparam -set N {n} mul; synth_ecp5 -top mul; stat"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    stat = r.stdout[r.stdout.rindex("Printing statistics"):]
    used = [sum(map(int, re.findall(rf"^\s*(\d+)\s+{c}\s*$", stat, re.M))) for c in ("LUT4", "CCU2C", "MULT18X18D")]
    print(f"  {n:>4s}   {used[0]:6d}   {used[1]:8d}   {used[2]:10d}")
