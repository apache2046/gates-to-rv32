# 门控时钟的检查：使能不许在时钟为高的时候变
create_clock -name clk -period 10 [get_ports clk]
set_clock_gating_check -setup 0.1 -hold 0.1 [get_clocks clk]
puts "── 与门：使能要在时钟变低以后才能动 ──"
report_checks -path_delay min -through [get_pins u_and/B] -format full -digits 3
puts "── 时钟门控单元：里面的锁存器替你等 ──"
report_checks -path_delay min -through [get_pins u_icg/GATE] -format full -digits 3
report_checks -path_delay max -through [get_pins u_icg/GATE] -format full -digits 3
