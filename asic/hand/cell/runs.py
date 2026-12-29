#!/usr/bin/env python3
"""这一章录下来的结果，用法见 ../lib/record.py：python3 runs.py | show 名字 | 名字 … | check"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from record import Recorder  # noqa: E402

RF = "layouts/hand__rf4r2_1.txt"
SPICE = ["char.py", "sim.py", "extract.py", "stick.py", "views.py"]
NET = ["own.py", "../lib/cellnet.py", "../lib/judge.py"]                       # 读网表、算时序、证明
LAID = [*NET, "rf_array.py", "../lib/pnr.py"]                                  # 布完线的版图
SIGN = [*LAID, "../lib/signoff.py", "../lib/decks.py"]                         # 签核。算出结果的程序也要看着，不能只看着输入：不然改了检查，旧的“0 处”还说自己没有过期
R = Recorder(__file__, {
    "tempting": ("诱人的错主意：直接从存储节点读", ["python3 -B tempting.py --wave", "python3 -B -c \"import subprocess,sys; subprocess.run([sys.executable, '-B', 'tempting.py'])\"", "python3 -B tempting.py --own", "python3 -B tempting.py --sram"], ["tempting.py", "sim.py", "char.py"]),
    "yard": ("量法对不对：库里的单元，我们量的和代工厂的比", ["python3 -B yard.py foundry tt", "python3 -B yard.py foundry ss", "python3 -B yard.py foundry ff"], ["yard.py", "char.py", "sim.py", "extract.py"]),
    "gates": ("窄一格的四种门和库里的比", ["python3 -B yard.py gates"], ["yard.py", "char.py", "sim.py", "extract.py", "layouts/hand__*oi_1.txt", "layouts/hand__*ai_1.txt", "stick.py", "views.py"]),
    "chain": ("进位链：三种全加器", ["python3 -B chain.py tt ss ff"], ["chain.py", "sim.py", "extract.py", "layouts/hand__fan_1.txt", "stick.py", "views.py"]),
    "narrow": ("窄一格的四种门交给综合工具", ["python3 -B narrow.py alu decoder mul16 regfile_hot"], ["narrow.py", "data/hand__*oi_1_tt.json", "data/hand__*ai_1_tt.json", *NET]),
    "verify": ("全部单元：功能、设计规则、版图对网表、和库里的单元挨着摆", ["python3 -B cells.py build", "python3 -B cells.py check"], ["layouts/*.txt", "verify.py", "stick.py", "views.py", "switch.py", "cells.py", "rules.py", "klay.py", "../lib/decks.py"]),
    "klayout": ("工艺库给 KLayout 的两份规则文件：库里的单元做对照，自己的单元，再把第一版的错种回去", ["python3 -B klay.py", "python3 -B klay.py --old", "python3 -B klay.py --edges"], ["layouts/*.txt", "klay.py", "stick.py", "views.py", "cells.py", "../lib/decks.py"]),
    "raw": ("全部用库单元搭的乘法器：Magic 写出来的 GDS，和 KLayout 自己拼的一份逐层相比", ["python3 -B klay.py --raw handcell_mul_fa_1_tool_90"], ["klay.py", *SIGN]),
    "mul": ("两种乘法器：面积乘延迟最小的；调过极性以后，不比 fa_1 慢的里面最小的", ["python3 -B mul.py --raw", "python3 -B mul.py"], ["mul.py", "data/hand__fan_1_tt.json", *NET]),
    "mul_tree": ("乘法器：加法树里有没有白放的加法器；工具自己综合同一个乘法器，最小最快能到多少", ["python3 -B mul_tree.py waste", "python3 -B mul_tree.py tool"], ["mul_tree.py", "mul.py", *NET, "../gate/rival.py", "../gate/maps/*.v", "../place/rtl/mul16.sv"]),
    "period": ("寄存器堆：静态时序和带延迟的仿真，算出来的最短周期一样吗", ["python3 -B rf_array.py bare own", "python3 -B rf_check.py period handcell_bare_own --cycles 200", "python3 -B rf_check.py period handcell_bare_own --cycles 200 --corners tt --ideal"], ["rf_check.py", "rf_own.py", "tb/tb_rf.sv", "data/hand__rf4r2_1_*.json", *LAID]),
    "bare": ("寄存器堆：自己的单元和同一个结构的库单元，还没有连线", ["python3 -B rf_array.py bare", "python3 -B rf_own.py", "python3 -B rf_own.py lib"], ["rf_own.py", "data/hand__rf4r2_1_*.json", *LAID]),
    "rf_first": ("寄存器堆：第一版布完线的时序", ["python3 -B rf_array.py time handcell_rf_h1"], ["data/hand__rf4r2_1_*.json", *LAID]),
    "rf_time": ("寄存器堆：布完线的时序", ["python3 -B rf_array.py time handcell_rf_h3"], ["rf_own.py", "data/hand__rf4r2_1_*.json", *LAID]),
    "rf_lib": ("寄存器堆：对手，同一个结构，每一位用库单元", ["python3 -B rf_array.py table handcell_rf_lib handcell_rf_h3", "python3 -B rf_array.py sign handcell_rf_lib"], ["rf_own.py", *SIGN]),
    "rf_table": ("寄存器堆：几份版图摆在一起比", ["python3 -B rf_array.py table handcell_rf_h3 handcell_rf_h4 handplace_rf"], ["rf_own.py", "data/hand__rf4r2_1_*.json", *LAID]),
    "rf_tool": ("寄存器堆：同一份网表，自己摆和工具摆，布线一遍一遍还剩几处冲突", ["python3 -B rf_array.py passes handcell_rf_h3 handcell_rf_tool_r38_loose"], ["rf_own.py", *LAID]),
    "rf_sign": ("寄存器堆：签核", ["python3 -B rf_array.py sign handcell_rf_h3 handcell_rf_h4"], ["rf_own.py", "layouts/hand__rf4r2_1.txt", *SIGN]),
    "rf_sim": ("寄存器堆：布完线以后带着延迟仿真", ["python3 -B rf_check.py sim handcell_rf_h4 --cycles 3000 --half 3.5"], ["rf_check.py", "rf_own.py", "tb/tb_rf.sv", *LAID]),
    "rf_power": ("寄存器堆：跑两个程序的读写，有多耗电", ["python3 -B power.py rf handcell_rf_h3 handcell_rf_h4 handplace_rf"], ["power.py", "rf_own.py", "data/hand__rf4r2_1_tt.json", *LAID, "rf_check.py"]),
    "mul_power": ("乘法器：喂随机数，有多耗电", ["python3 -B power.py mul handcell_mul_fa_1_mine_90 handcell_mul_fa_1_tool_90 handcell_mul_own_mine_90 handcell_mul_own_tool_90 handcell_mul_fast_mine_90 handcell_mul_fast_tool_90"], ["power.py", "mul.py", "data/hand__fan_1_tt.json", "data/fa_1_tt.json", "tb/tb_power_mul.sv", *LAID, "rf_check.py"]),
    "mul_sign": ("乘法器：签核", ["python3 -B mul_layout.py sign handcell_mul_fa_1_mine_90 handcell_mul_fa_1_tool_90 handcell_mul_own_mine_90 handcell_mul_own_tool_90 handcell_mul_fast_mine_90 handcell_mul_fast_tool_90"], ["mul.py", "layouts/hand__fan_1.txt", *SIGN, "mul_layout.py"]),
    "mul_layout": ("乘法器：版图", ["python3 -B mul_layout.py table", "python3 -B mul_layout.py ruler"], ["mul.py", "mul_layout.py", "data/hand__fan_1_tt.json", *LAID]),
    "robust_read": ("存储单元：两个口带着相反的位线一起读", ["python3 -B robust.py read"], ["robust.py", RF, *SPICE]),
    "robust_line": ("存储单元：位线漏电，几个字一起选中", ["python3 -B robust.py line"], ["robust.py", RF, *SPICE]),
    "robust_overlap": ("存储单元：换字的那一刻", ["python3 -B robust.py overlap"], ["robust.py", RF, *SPICE]),
    "robust_write": ("存储单元：写脉冲和数据电平的余量，五个工艺角", ["python3 -B robust.py write"], ["robust.py", RF, *SPICE]),
    "robust_margin": ("存储单元：写最难的条件，带失配，余量还剩多少", ["python3 -B robust.py margin 100"], ["robust.py", RF, *SPICE]),
    "robust_mc": ("存储单元：每只管子带随机失配", ["python3 -B robust.py mc 200"], ["robust.py", RF, *SPICE]),
})

if __name__ == "__main__":
    R.main()
