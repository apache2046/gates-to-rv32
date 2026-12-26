"""LibreLane 自己的综合脚本，原样照跑，只跳过一个命令：fsm。

fsm 把状态机找出来重新编码。LibreLane 3.1.0 带的 Yosys 0.72 在这里有个错误：一个状态机的走向取决于另一个状态机的状态时
（我们的处理器里就有：执行 fence.i 的状态机指挥 D-cache 的状态机），它会停在 “Assert `cell->hasPort(ID::Y)' failed”。
0.71 没有这个问题。不重新编码，电路的功能完全一样，只是状态沿用源代码里写的编号。
"""
import os
import runpy
import sys

import ys_common
from pyosys import libyosys as ys

run_pass = ys.Design.run_pass
ys.Design.run_pass = lambda self, *cmd: None if cmd[0] == "fsm" else run_pass(self, *cmd)
sys.argv[0] = os.path.join(os.path.dirname(ys_common.__file__), "synthesize.py")
runpy.run_path(sys.argv[0], run_name="__main__")
