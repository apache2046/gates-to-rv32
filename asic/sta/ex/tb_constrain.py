"""检查练习 constrain：把你的约束和标准的约束各交给 OpenSTA 一次，六种路的 slack 要一样；再看有没有漏掉的端口。"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import sta  # noqa: E402

GOLD = """create_clock -name clk -period 4 [get_ports clk]
set_clock_uncertainty 0.15 [get_clocks clk]
set_input_delay 1.1 -clock clk [all_inputs -no_clocks]
set_output_delay 0.9 -clock clk [all_outputs]
set f [get_cells {a_q*_reg b_q*_reg}]
set_multicycle_path 2 -setup -from $f -to [get_cells p*_reg]
set_multicycle_path 1 -hold  -from $f -to [get_cells p*_reg]
"""
ASK = """
set ff_ck [all_registers -clock_pins]
set ff_d  [all_registers -data_pins]
foreach {name kind from to} [list \\
    "输入 → 寄存器"                 max [all_inputs -no_clocks] $ff_d \\
    "寄存器 → 输出"                 max $ff_ck [all_outputs] \\
    "普通的寄存器 → 寄存器"         max [get_cells {first_reg p_en_reg}] $ff_d \\
    "乘法，建立时间"                max [get_cells {a_q*_reg b_q*_reg}] [get_cells p*_reg] \\
    "乘法，保持时间"                min [get_cells {a_q*_reg b_q*_reg}] [get_cells p*_reg] \\
    "普通的寄存器 → 寄存器，保持时间" min [get_cells {first_reg p_en_reg}] $ff_d] {
    set p [lindex [find_timing_paths -path_delay $kind -from $from -to $to] 0]
    puts "@@|$name|[expr {$p eq "" ? "none" : [get_property $p slack]}]"
}
set p [lindex [find_timing_paths -path_delay max -from [get_cells p_en_reg] -to [get_cells p*_reg]] 0]
puts "@@|EN|[expr {$p eq "" ? "none" : [get_property $p slack]}]"
check_setup -verbose
"""
WHY = {"输入 → 寄存器": "看看 set_input_delay", "寄存器 → 输出": "看看 set_output_delay", "普通的寄存器 → 寄存器": "看看周期和不确定度；例外有没有写得太宽，把普通的路也放过了",
       "乘法，建立时间": "它有两个周期：set_multicycle_path 2 -setup；不确定度也算在里面", "乘法，保持时间": "setup 搬走以后，hold 也要搬回来：set_multicycle_path 1 -hold；不确定度也算在里面",
       "普通的寄存器 → 寄存器，保持时间": "不确定度对两种检查都有效；-hold 有没有写得太宽"}

a = sta.options(["mul2", "--recipe", "area"])
net = sta.ROOT / sta.netlist("mul2", a)["verilog"]


def ask(name: str, sdc: str) -> tuple[dict, str]:
    out = sta.run(f"ex_constrain_{name}", [f"read_liberty {sta.pdks.corner_file(sta.P, 'tt')}", f"read_verilog {net}", "link_design mul2", sdc, ASK])
    return dict(re.findall(r"^@@\|(.*?)\|(.*)$", out, re.M)), out


gold, _ = ask("gold", GOLD)
mine, log = ask("mine", f"source {Path(sys.argv[1]).resolve()}")
bad = 0
en_gold, en_mine = float(gold.pop("EN")), mine.pop("EN", "none")
for k, w in gold.items():
    g = mine.get(k, "none")
    ok = g != "none" and abs(float(g) - float(w)) < 1e-3
    bad += not ok
    print(f"  {'✓' if ok else '✗'} {k}：" + ("没有查" if g == "none" else f"slack {float(g):+.3f}") + ("" if ok else f"，应当是 {float(w):+.3f}。{WHY[k]}"))
missing = re.findall(r"There (?:are|is) (\d+) (input ports? missing set_input_delay|output ports? missing set_output_delay)", log)
if en_mine == "none" or float(en_mine) - en_gold > 2:                      # 多出一个周期来；只差不确定度的，上面的六种路已经报了
    bad += 1
    print("  ✗ 使能 p_en 到 p 的路只有一个周期，也被放过了：多周期要同时写 -from 和 -to")
for n, what in missing:
    bad += 1
    print(f"  ✗ 还有 {n} 个{'输入' if 'input' in what else '输出'}端口没有说延迟")
print(f"FAIL  constrain：{bad} 处和规格不一致" if bad else "PASS  constrain：六种路都按规格查，没有漏掉的端口")
sys.exit(1 if bad else 0)
