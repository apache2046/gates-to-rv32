"""这一章要跑很久的几样，录下来存在 rec/。用法见 ../lib/record.py 开头：python3 runs.py、runs.py show NAME、runs.py NAME、runs.py check。

和工具的比较不在这里：compare.py 把每一方的成绩写进 data/，手工的赢家写进 nets/，make check 会把它们重新量一遍。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from record import Recorder  # noqa: E402

R = Recorder(__file__, {
    "power": ("ALU 的功耗，毛刺也算：各方在 1.6、2.5、4.0 ns 的赢家", ["python3 -B power.py alu --sides"], ["power.py", "glitch.cpp", "core.hpp", "nets/alu_core_hand_*.v", "data/alu_core.json", "data/alu_trace.txt"]),
    "fa_steps": ("32 × 32 位乘法器，从一行 x * y 到手工", ["python3 -B usefa.py"], ["usefa.py", "recipes.py", "rival.py", "torl.py", "mult.py", "tune.cpp", "maps/*.v", "rtl/mul32.sv", "data/mul.json"]),
    "power_mul": ("乘法器的功耗，毛刺也算：各方在 5 ns 和 8 ns 的赢家，随机的操作数", ["python3 -B power.py mul --sides"], ["power.py", "glitch.cpp", "core.hpp", "nets/mul_hand_*.v", "data/mul.json"]),
    "corners": ("ALU 换到慢角和快角，再按慢角重新调大小号", ["python3 -B corners.py"], ["corners.py", "tune.cpp", "tune.py", "nets/alu_core_hand_*.v", "data/alu_core.json"]),
    "core_synth": ("整颗处理器综合一遍：课程的 ALU、手工的结构写成式子、alu_lean.sv、手工的网表", ["python3 -B incore.py synth"], ["incore.py", "rival.py", "torl.py", "nets/alu_core_hand_*.v", "rtl/alu_ctl.sv", "rtl/alu_lean.sv", "../../../cpu/trap/*.sv", "../../../cpu/common/*.sv"]),
})

if __name__ == "__main__":
    R.main()
