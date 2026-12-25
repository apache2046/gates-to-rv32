# 环形计数器的四只触发器：异步复位脚上的恢复时间、移除时间，有没有人查（make sta-ring | sta-ring_raw）
read_liberty $::env(LIB)
read_verilog $::env(NET)
link_design ring_top

create_clock -name clk -period 10 [get_ports clk]

# 环里那四只触发器的异步复位 / 置位脚。复位同步器自己的两只（rst_n_reg、u_rst.r1_reg）不算
set pins {}
foreach c [get_cells {u_ring.*_reg}] {
    foreach p [get_pins -of_objects $c] {
        if {[string match "*/RESET_B" [get_full_name $p]] || [string match "*/SET_B" [get_full_name $p]]} { lappend pins $p }
    }
}
puts "环里的触发器有 [llength $pins] 个异步复位（置位）脚"
puts "── 恢复时间：复位松开以后，离下一个时钟沿够不够远"
report_checks -path_delay max -to $pins -digits 3
puts "── 移除时间：复位松开的时候，离刚过去的那个时钟沿够不够远"
report_checks -path_delay min -to $pins -digits 3
