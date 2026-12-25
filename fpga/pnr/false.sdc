create_clock -name clk -period 8 [get_ports clk]
set_false_path -from [get_ports rst] -to [get_ports irq]
