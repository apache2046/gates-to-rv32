"""练习 vcdout 的裁判：运行你的程序，读它写出来的 VCD，和 Icarus 跑 vcdref.sv 的 VCD 逐点对比。

    python3 -B judge_vcdout.py ex/vcdout.py
"""
import re
import sys

from compare import check, read_vcd
from lab import icarus, run

OUT = "build/ex_vcdout.vcd"
run(["rm", "-f", OUT])
code, out = run([sys.executable, "-B", sys.argv[1]], timeout=30)
if code:
    sys.exit(out.strip()[-1500:] + "\nFAIL  vcdout：程序没有正常跑完")
run(icarus("tb_vcdref", ["vcdref.sv"], "build/vcdref.vvp"))
ref = read_vcd("build/vcdref.vcd")

try:
    with open(OUT, encoding="ascii") as f:
        text = f.read()
    mine = read_vcd(OUT)
except (OSError, ValueError, KeyError, IndexError) as err:
    sys.exit(f"FAIL  vcdout：{OUT} 读不进来（{type(err).__name__}: {err}）")

faults = []
if not re.search(r"\$timescale\s+1\s*ns\s+\$end", text):
    faults.append("文件头里没有 $timescale 1ns $end")
widths = {name: int(w) for w, name in re.findall(r"\$var\s+\w+\s+(\d+)\s+\S+\s+(\w+)", text)}
for name in ref:
    want = 4 if name == "q" else 1
    if name not in mine:
        faults.append(f"$scope 和 $upscope 之间没有声明信号 {name}")
    elif widths[name] != want:
        faults.append(f"{name} 声明成了 {widths[name]} 位，应当是 {want} 位")
for f in faults:
    print("  ✗ " + f)
bad, points = check({k: mine[k] for k in ref if k in mine}, ref, until=450)
if bad or faults:
    print("FAIL  vcdout")
    sys.exit(1)
print(f"PASS  vcdout：{len(ref)} 个信号，{points} 个时刻，和 Icarus 写的波形一致")
