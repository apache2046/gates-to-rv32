# 到高电平锁存器 t_h 的最慢的路。数据比开门晚到多少，就向下一段借了多少
create_clock -name clk -period $T [get_ports clk]
report_checks -path_delay max -to [get_cells t_h*_reg] -format full -digits 3
