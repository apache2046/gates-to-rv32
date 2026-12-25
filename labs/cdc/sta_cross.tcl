# 异步 FIFO 的两个时钟，静态时序分析怎么看它们之间的路径（make sta-afifo MODE=plain | groups | bound）
read_liberty $::env(LIB)
read_verilog $::env(NET)
link_design afifo

create_clock -name wclk -period 10 [get_ports wclk]
create_clock -name rclk -period 7  [get_ports rclk]

# 写指针的 Gray 码：wclk 域的触发器，和 rclk 域里接它的第一级
set from [get_cells {g_w2r[*].u.d_reg}]
set to   [get_cells {g_w2r[*].u.m_reg}]

if {$::env(MODE) eq "plain"} {
    puts "约束：wclk 周期 10 ns，rclk 周期 7 ns，别的什么也没说"
    report_checks -from $from -to $to -digits 3
} elseif {$::env(MODE) eq "groups"} {
    puts "约束：再加 set_clock_groups -asynchronous，声明两个时钟没有关系"
    set_clock_groups -asynchronous -group wclk -group rclk
    report_checks -from $from -to $to -digits 3
} else {
    puts "约束：不查两个时钟沿之间的关系，但是每根线从头到尾不许超过 5 ns"
    set_false_path -hold -from [get_clocks wclk] -to [get_clocks rclk]
    set_false_path -hold -from [get_clocks rclk] -to [get_clocks wclk]
    set_max_delay 5 -ignore_clock_latency -from [get_clocks wclk] -to [get_clocks rclk]
    set_max_delay 5 -ignore_clock_latency -from [get_clocks rclk] -to [get_clocks wclk]
    if {[info exists ::env(FAR)] && $::env(FAR) ne ""} {
        # 模仿第 0 位在版图上绕了远路：给它的线直接写一个延迟
        set_assigned_delay -net -from [get_pins {g_w2r[0].u.d_reg/Q}] -to [get_pins {g_w2r[0].u.m_reg/D}] $::env(FAR)
        puts "把第 0 位的线的延迟改成 $::env(FAR) ns"
    }
    report_checks -from $from -to $to -digits 3
    puts "每一位从触发器的时钟到对面第一级的 D，要多久："
    set least 1e9
    set most  0
    foreach i {0 1 2 3} {
        set path [find_timing_paths -from [get_cells "g_w2r\[$i\].u.d_reg"] -to [get_cells "g_w2r\[$i\].u.m_reg"]]
        set t [get_property [lindex [get_property $path points] end] arrival]
        puts [format "  第 %d 位  %.3f ns" $i $t]
        if {$t < $least} { set least $t }
        if {$t > $most}  { set most  $t }
    }
    set skew [expr {$most - $least}]
    set ok   [expr {$skew < 10.0}]
    puts [format "%s  最快和最慢的一位差 %.3f ns，不能超过写时钟的一个周期 10 ns" [expr {$ok ? "PASS" : "FAIL"}] $skew]
}
