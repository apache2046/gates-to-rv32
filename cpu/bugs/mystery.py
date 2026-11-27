"""生成练习用的“神秘错误”（python3 bugs/mystery.py）。先别看这个文件：练习要你用工具把它们找出来。"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MKBUG = HERE.parents[1] / "tools" / "mkbug.py"

MYSTERIES = [
    ("lsu", "mystery",
     "2'b01:   begin wdata = {2{store_data[15:0]}}; mask = 4'b0011; end",
     "2'b01:   begin wdata = {16'b0, store_data[15:0]}; mask = 4'b0011; end",
     "练习 11.2 的神秘错误"),
    ("rv32_pipe", "slow",
     "assign load_use = id_ex.valid && id_ex.ctrl.mem_re && id_ex.insn[11:7] != 5'd0\n"
     "                      && ((id_uses_rs1 && id_rs1 == id_ex.insn[11:7]) || (id_uses_rs2 && id_rs2 == id_ex.insn[11:7]));",
     "assign load_use = id_ex.valid && id_ex.ctrl.mem_re;",
     "练习 13.2 的神秘问题"),
]

for stem, name, old, new, note in MYSTERIES:
    rc = subprocess.run([sys.executable, "-B", str(MKBUG), str(HERE.parent / "rtl" / f"{stem}.sv"), str(HERE / f"{stem}__{name}.sv"),
                         old, new, note]).returncode
    if rc:
        sys.exit(rc)
