# 端口的名字写错了：设计里叫 clk，不叫 clock
create_clock -name clk -period 8 [get_ports clock]
