#!/usr/bin/env python3
"""这一章录下来的结果：python3 runs.py [show 名字 | 名字 … | all | check]，说明在 ../lib/record.py。

版图要先做好（make rf-layout N=…、make add …），这里只录量出来的数。整片寄存器堆布线一次要十几分钟到一小时，所以不在这里重做。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from record import Recorder  # noqa: E402

RF = ["rf.py", "rf_place.py", "floor.py", "../lib/pnr.py", "../lib/cellnet.py"]
ROWS = ["handplace_rf_" + x for x in ("ff_u80_t4000_real_ant", "icg_u80_t4000_real_gates_ant", "idx_u78_t4500_real_buf_ant", "one_u78_t4500_real_buf_ant", "aoi_u36_t4500_real_buf_ant", "ord_u68_t4500_real_buf_ant", "same_u73_t5000_lef_ant")] + ["handplace_rf", "handplace_rf_fast"]
R = Recorder(__file__, {
    "look": ("同一份加法器网表，左边工具摆的，右边局部搜索摆的", ["python3 -B look.py handplace_add_tool_x_orig_toolextra handplace_add_tool_x_orig_mine3"], ["look.py"]),
    "changes": ("看着时序摆，网表变了没有", ["python3 -B study.py changes add_tool"], ["study.py", "circuits.py", "floor.py", "../lib/pnr.py"]),
    "ports": ("六种读口，没有算连线", ["python3 -B rf.py"], ["rf.py", "rf_time.py", "../lib/cellnet.py"]),
    "nets": ("工具的几种写法，综合以后多大", ["python3 -B rf_tool.py nets"], ["rf_tool.py", "circuits.py", "rf.py", "rtl/rf_low.sv", "../../../cpu/common/regfile.sv"]),
    "order": ("读口的第一级，哪几个字进同一个门", ["python3 -B rf_tool.py order"], ["rf_tool.py", "rf.py", "rtl/rf_low.sv"]),
    "kinds": ("同一份网表，工具摆的和公式摆的，每一类线多长", ["python3 -B look.py --kinds handplace_rf_same_u73_t5000_lef_ant handplace_rf"], ["look.py", "rf.py"]),
    "bitcell": ("一位存储，晶体管级，五个工艺角", ["python3 -B bitcell.py"], ["bitcell.py"]),
    "turns": ("两种方向，只摆不布线：横着竖着各要多少线", ["python3 -B rf_place.py x --dry", "python3 -B rf_place.py x --dry --turn bit"], RF),
    "tile": ("存储阵列的一小块，布线", ["python3 -B rf_tile.py array"], [*RF, "rf_tile.py"]),
    "timing": ("头一版和改过的一版，三个工艺角", ["python3 -B rf_time.py handplace_rf_raw handplace_rf"], [*RF, "rf_time.py", "twin.py"]),
    "skew_raw": ("头一版，时钟晚到多少还守得住", ["python3 -B rf_check.py skew handplace_rf_raw --cycles 1000"], [*RF, "rf_check.py", "rf_time.py", "twin.py", "tb/tb_rf.sv"]),
    "half": ("改过的一版，周期 4.0 ns 和 8.0 ns 各仿真一遍：前一次应当通不过", ["python3 -B must_fail.py rf_check.py sim handplace_rf --corners tt --half 2.0 --cycles 2000", "python3 -B rf_check.py sim handplace_rf --corners tt --half 4.0 --cycles 2000"], [*RF, "rf_check.py", "tb/tb_rf.sv"]),
    "sim": ("改过的一版带着延迟仿真，三个工艺角", ["python3 -B rf_check.py sim handplace_rf --half 2.6"], [*RF, "rf_check.py", "tb/tb_rf.sv"]),
    "skew": ("时钟晚到寄存器堆多少还守得住", ["python3 -B rf_check.py skew handplace_rf --cycles 1000"], [*RF, "rf_check.py", "rf_time.py", "twin.py", "tb/tb_rf.sv"]),
    "fast": ("写脉冲推快以后：时序，再带着延迟仿真", ["python3 -B rf_time.py handplace_rf handplace_rf_fast", "python3 -B rf_check.py sim handplace_rf_fast --half 2.3"], [*RF, "rf_time.py", "twin.py", "rf_check.py", "tb/tb_rf.sv"]),
    "rows": ("和工具比的那张表，每一份都签核；布线以后写出来的网表，每一份都证明和 RTL 一样", ["python3 -B ../lib/signoff.py " + " ".join(ROWS), *(f"python3 -B rf_check.py rtl {x} --cycles 4000" for x in ROWS)], [*RF, "../lib/signoff.py", "rf_check.py", "rf_tool.py", "rtl/rf_low.sv", "../../../cpu/common/regfile.sv"]),
    "loop": ("一对互相咬住的门，时序工具漏掉的路", ["python3 -B loop.py"], ["loop.py", "twin.py"]),
    "signoff_raw": ("头一版的签核：应当通不过", ["python3 -B must_fail.py ../lib/signoff.py handplace_rf_raw"], [*RF, "../lib/signoff.py"]),
    "signoff": ("改过的一版的签核", ["python3 -B ../lib/signoff.py handplace_rf"], [*RF, "../lib/signoff.py"]),
})

if __name__ == "__main__":
    R.main()
