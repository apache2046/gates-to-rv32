"""记波形要付出多少：文件多大，仿真慢多少。

    python3 -B dump.py
"""
from pathlib import Path

from speed import FILES, cpu, icarus, pad

CYCLES = 5000
sim = icarus("tb_speed", FILES, "build/speed64.vvp", "-Ptb_speed.N=64")
CASES = [("不记波形", None, []),
         ("全部信号，VCD", "build/all.vcd", ["+dump=build/all.vcd"]),
         ("全部信号，FST", "build/all.fst", ["-fst", "+dump=build/all.fst"]),
         ("只记测试台一层，VCD", "build/top.vcd", ["+dump=build/top.vcd", "+top"])]

print(pad(f"64 路，{CYCLES} 个周期", 24) + "文件 (KB)   CPU 时间 (s)")
for name, path, flags in CASES:
    secs = min(cpu([*sim, *flags, f"+cycles={CYCLES}"])[0] for _ in range(5))
    size = f"{Path(path).stat().st_size / 1024:,.0f}" if path else "-"
    print(pad(name, 24) + f"{size:>9}{secs:>15.2f}")
print("PASS  dump")
