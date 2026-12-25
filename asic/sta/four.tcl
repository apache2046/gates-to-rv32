# 四种路各自最差的一条。IO=0：只声明时钟，端口上什么都不说；IO=1：说清外面占用了多少时间
create_clock -name clk -period $T [get_ports clk]
if {$IO} {
    set_input_delay  1.0 -clock clk [all_inputs -no_clocks]
    set_output_delay 1.0 -clock clk [all_outputs]
}
set ck [all_registers -clock_pins]
set d  [all_registers -data_pins]
foreach {name from to} [list "寄存器 → 寄存器" $ck $d  "输入 → 寄存器" [all_inputs -no_clocks] $d \
                             "寄存器 → 输出"   $ck [all_outputs]  "输入 → 输出" [all_inputs -no_clocks] [all_outputs]] {
    set p [lindex [find_timing_paths -path_delay max -from $from -to $to] 0]
    if {$p eq ""} {
        puts [format "%s   没有查" $name]
    } else {
        puts [format "%s   slack %6.3f   %s → %s" $name [get_property $p slack] [get_full_name [get_property $p startpoint]] [get_full_name [get_property $p endpoint]]]
    }
}
