# 环形计数器的 8 只触发器，复位引脚的“恢复时间”有没有人查（make sta-reset [SYNC=1]）
read_liberty $::env(LIB)
read_verilog $::env(NET)
link_design ring

create_clock -name clk -period 10 [get_ports clk]

# 找出环形计数器那 8 只触发器（输出是 g_ff[0].u.q … g_ff[7].u.q）的异步复位 / 置位引脚；复位同步器自己的两只不算
set pins {}
foreach r [all_registers -cells] {
    set q [get_pins -of_objects $r -filter {direction == output}]
    if {![string match {g_ff*} [get_full_name [get_nets -of_objects $q]]]} { continue }
    foreach p [get_pins -of_objects $r] {
        set pn [get_full_name $p]
        if {[string match "*/RESET_B" $pn] || [string match "*/SET_B" $pn]} { lappend pins $p }
    }
}
puts "环形计数器的触发器上，异步复位 / 置位引脚 [llength $pins] 个"
puts "恢复时间检查（复位撤销之后，离下一个时钟沿够不够远）："
report_checks -path_delay max -to $pins -group_path_count 1 -digits 2
