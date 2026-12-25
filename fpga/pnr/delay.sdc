# 告诉工具：rx 在时钟沿之后 3 ns 才到
create_clock -name clk -period 8 [get_ports clk]
set_input_delay -clock clk 3 [get_ports rx]
