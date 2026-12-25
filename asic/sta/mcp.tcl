# 两个周期的乘法。T 是时钟周期（ns），MODE 选怎样告诉工具：none 什么都不说；setup 只说一半；both 两句都说
create_clock -name clk -period $T [get_ports clk]
set from [get_cells {a_q*_reg b_q*_reg}]
set to   [get_cells {p*_reg}]

if {$MODE ne "none"} { set_multicycle_path 2 -setup -from $from -to $to }
if {$MODE eq "both"} { set_multicycle_path 1 -hold  -from $from -to $to }

foreach {kind name} {max 建立时间 min 保持时间} {
    puts "── $name ──"
    report_checks -path_delay $kind -from $from -to $to -format full -digits 3
}
