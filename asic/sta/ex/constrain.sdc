# 练习 constrain：给 mul2（两个周期的乘法）写一份完整的约束。单位：ns、pF
#
# 规格：
#   1. 时钟 clk，250 MHz，也就是周期 4 ns
#   2. 不确定度 0.15 ns
#   3. 全部输入（rst、in_valid、a、b）来自同一个时钟下的另一块电路，在时钟沿之后 1.1 ns 到
#   4. 全部输出（in_ready、out_valid、p）送给下一块电路，它在下一个沿之前还要用 0.9 ns
#   5. a_q、b_q 到 p 的乘法有两个周期；别的路都只有一个周期
#
# 可以用的命令：create_clock、set_clock_uncertainty、set_input_delay、set_output_delay、set_multicycle_path
# 找对象：get_ports、get_clocks、get_cells、all_inputs -no_clocks、all_outputs
# 触发器的名字是它驱动的寄存器加上 _reg，例如 a_q[3]_reg，可以写成 [get_cells a_q*_reg]

create_clock -name clk -period 4 [get_ports clk]
