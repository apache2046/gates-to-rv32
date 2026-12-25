# 分频得到的时钟。GEN=0 不声明它；GEN=1 用 create_generated_clock 说清它从哪里来、慢几倍
create_clock -name clk -period 10 [get_ports clk]
if {$GEN} { create_generated_clock -name half -source [get_ports clk] -divide_by 2 [get_pins half_reg/Q] }

puts "到 cnt 的最慢的路径："
report_checks -path_delay max -to [get_cells cnt*_reg] -format full -digits 3
puts "check_setup："
check_setup -verbose -no_clock -unconstrained_endpoints
