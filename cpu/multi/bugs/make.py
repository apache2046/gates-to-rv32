"""重新生成本目录里改坏的处理器（python3 -B bugs/make.py）。两处错误都只在存储器让它等的时候才露面。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tb"))
from mkbug import make  # noqa: E402

CORE = "../core_multi.sv"
make(HERE, [
    # 访存那一步没有看 mem_ready，只等一个周期就往下走
    (CORE, "nowait", "            MEM:\n                if (mem_ready) state_next = FETCH;\n", "            MEM:\n                state_next = FETCH;\n"),
    # 等待的时候 a 又被改写了：它这时装的是访存地址，等于请求发出去以后改了地址
    (CORE, "hold", "        if (state == EXEC)   a    <= alu_y;\n", "        if (state == EXEC || state == MEM) a <= alu_y;\n"),
])
