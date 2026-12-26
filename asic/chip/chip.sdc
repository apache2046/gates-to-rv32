# 整芯片的时序约束，布局布线时用。端口就是引脚，延迟从引脚算起，IO 单元也算在芯片里面。
set period $::env(CLOCK_PERIOD)
create_clock [get_pins [lindex $::env(CLOCK_NET) 0]] -name clk25 -period $period     ;# 从输入单元的出口算起，外面的晶振离多远不管
# 时钟沿早一点晚一点，留多少余量。查保持时间的时候，两只触发器用的是同一个沿，晶振抖不抖都碍不着，只要防时钟树自己的误差。
# 两边都留 0.25 ns 的话，整台小电脑要多塞将近九千个延迟单元
set_clock_uncertainty -setup $::env(CLOCK_UNCERTAINTY_CONSTRAINT) [get_clocks clk25]
set_clock_uncertainty -hold  0.1 [get_clocks clk25]
set_clock_transition $::env(CLOCK_TRANSITION_CONSTRAINT) [get_clocks clk25]

# 外面的器件各占周期的两成；除了时钟，每个引脚都管。双向的引脚两样都要
set io [expr {$period * 0.2}]
set outs [all_outputs]
set ins {}
foreach p [all_inputs] {
    if { [get_property $p full_name] ne [lindex $::env(CLOCK_PORT) 0] } { lappend ins $p }
}
set_input_delay  -max $io -clock clk25 $ins
set_input_delay  -min 0   -clock clk25 $ins
set_output_delay $io -clock clk25 $outs

# 算功耗用。没有真实的波形，就假定每根线平均五个周期变一次；时钟照它自己的频率，每个周期变两次。
# 不写这一句，时钟树、触发器和 SRAM 的功耗会少算到十几分之一：时钟是从 IO 单元的出口上定义的，
# OpenSTA 3.1.0 却顺着引脚一路猜过来，当它是一根十个周期才变一次的普通输入
set_power_activity -global -activity 0.2 -duty 0.5

set_max_fanout $::env(MAX_FANOUT_CONSTRAINT) [current_design]
set derate [expr {$::env(TIME_DERATING_CONSTRAINT) / 100.0}]
set_timing_derate -early [expr {1 - $derate}]
set_timing_derate -late  [expr {1 + $derate}]

if { [info exists ::env(OPENLANE_SDC_IDEAL_CLOCKS)] && $::env(OPENLANE_SDC_IDEAL_CLOCKS) } {
    unset_propagated_clock [all_clocks]
} else {
    set_propagated_clock [all_clocks]
}
