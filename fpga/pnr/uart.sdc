# 时钟从端口 clk 进来，周期 8 ns，也就是 125 MHz
create_clock -name clk -period 8 [get_ports clk]
