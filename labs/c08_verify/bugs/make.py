"""重新生成本目录下四份“只改了一处”的错误 FIFO（python3 bugs/make.py）。

每一份都由 ../fifo.sv 替换一行得到，所以 fifo.sv 改动后重新运行本脚本即可保持同步。
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MKBUG = HERE.parents[2] / "tools" / "mkbug.py"

BUGS = [
    ("fifo_lap.sv",
     "assign full  = (wr_addr == rd_addr) && (wr_ptr[AW] != rd_ptr[AW]);",
     "assign full  = (wr_addr == rd_addr) && wr_ptr[AW] && !rd_ptr[AW];",
     "错误 A：把“写指针多绕了一圈”想成了“写指针绕过了、读指针还没绕过”"),
    ("fifo_full32.sv",
     "assign full  = (wr_addr == rd_addr) && (wr_ptr[AW] != rd_ptr[AW]);",
     "assign full  = (wr_ptr == rd_ptr + DEPTH);",
     "错误 B：满的判断写成了 32 位的比较，读指针过半之后永远不成立"),
    ("fifo_push.sv",
     "assign push      = in_valid  && in_ready;     // 这一拍真的写进去了",
     "assign push      = in_valid;                  // 忘了看 in_ready",
     "错误 C：满了还照样写"),
    ("fifo_elseif.sv",
     "            if (pop)  rd_ptr <= rd_ptr + 1'b1;",
     "            else if (pop) rd_ptr <= rd_ptr + 1'b1;",
     "错误 D：同一拍又写又读时，读指针没有前进"),
]

for name, old, new, note in BUGS:
    rc = subprocess.run([sys.executable, "-B", str(MKBUG), str(HERE.parent / "fifo.sv"), str(HERE / name), old, new, note]).returncode
    if rc:
        sys.exit(rc)
