#!/usr/bin/env python3
"""这一章录下来的结果：python3 runs.py [show 名字 | 名字 … | all | check]，说明在 ../lib/record.py。

成绩单和图用的数在 data/ 里（score.py collect 收的），这里录的是跑起来要几分钟的检查。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from record import Recorder  # noqa: E402

RTL = ["rtl/*.sv", "rtl2/*.sv", "cpu.py"]
FLOW = ["flow.py", "hand.py", "refine.cpp", "verify.py", "data/nets/*.gz"]
R = Recorder(__file__, {
    "formal": ("第二轮 RTL 的三份形式验证，从复位开始 10、10、14 个周期", ["python3 -B cpu.py formal RTL=rtl2"], RTL),
    "more": ("第二轮 RTL 跑随机程序，带中断的也有", ["python3 -B cpu.py more RTL=rtl2"], RTL),
    "layout": ("布完线的手工核：等价、并排跑 101 个程序、写脉冲在九个 corner 下的余量", ["python3 -B core.py check v92"], FLOW),
})

if __name__ == "__main__":
    R.main()
