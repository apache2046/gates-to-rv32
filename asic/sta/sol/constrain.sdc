# 练习 constrain 的参考答案
create_clock -name clk -period 4 [get_ports clk]
set_clock_uncertainty 0.15 [get_clocks clk]

set_input_delay  1.1 -clock clk [all_inputs -no_clocks]
set_output_delay 0.9 -clock clk [all_outputs]

# 乘法有两个周期。只写 -setup 的话，保持时间会跟着搬到 4 ns，所以要再搬回来
set ops [get_cells {a_q*_reg b_q*_reg}]
set_multicycle_path 2 -setup -from $ops -to [get_cells p*_reg]
set_multicycle_path 1 -hold  -from $ops -to [get_cells p*_reg]
