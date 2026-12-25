# 小计算机的时序约束：两个同频率、错开相位的时钟。一个周期里各段的分工见 soc_top.sv 开头。
set T $::env(CLOCK_PERIOD)
create_clock -name clk     -period $T [get_ports clk]
# clk_mem 在 52.5% 处上升、62.5% 处下降，也就是第 10.5 ns 和第 12.5 ns。它从引脚进来，相位由板子给，芯片做完还能调。
#     上升沿晚一点，地址来得及走到 SRAM；下降沿早一点，数据来得及回来。高电平留 2 ns（这块 SRAM 要 0.9 ns 以上）
#     版图照 soc_pnr.sdc 做，那里两个沿都晚 1 ns。做完一量，最慢的 corner 里去的一头富余 1.79 ns，回来的一头差 0.18 ns，
#     所以相位提前 1 ns，两头各有 0.8 ns。芯片一个图形也不用改
if { ![info exists ::mem_up] } {
    set ::mem_up   0.525
    set ::mem_down 0.625
}
create_clock -name clk_mem -period $T -waveform [list [expr $::mem_up * $T] [expr $::mem_down * $T]] [get_ports clk_mem]

# 其余的端口：装程序和输出都很慢，各给两成周期
set clks [get_clocks {clk clk_mem}]
set ins  [get_ports {rst load ld_valid ld_byte[*]}]
set_input_delay  [expr 0.2 * $T] -clock [get_clocks clk] $ins
set_output_delay [expr 0.2 * $T] -clock [get_clocks clk] [all_outputs]

# 下面几条和流程自带的约束一样：谁驱动输入、输出带多大负载、边沿和扇出的上限、时钟的不确定度、5% 的保险
set drv [split $::env(SYNTH_DRIVING_CELL) "/"]
set cdr [split $::env(SYNTH_CLK_DRIVING_CELL) "/"]
set_driving_cell -lib_cell [lindex $drv 0] -pin [lindex $drv 1] $ins
set_driving_cell -lib_cell [lindex $cdr 0] -pin [lindex $cdr 1] [get_ports {clk clk_mem}]
set_load [expr $::env(OUTPUT_CAP_LOAD) / 1000.0] [all_outputs]
set_max_fanout      $::env(MAX_FANOUT_CONSTRAINT)      [current_design]
set_max_transition  $::env(MAX_TRANSITION_CONSTRAINT)  [current_design]
set_max_capacitance $::env(MAX_CAPACITANCE_CONSTRAINT) [current_design]
set_clock_uncertainty $::env(CLOCK_UNCERTAINTY_CONSTRAINT) $clks
set_clock_transition  $::env(CLOCK_TRANSITION_CONSTRAINT)  $clks
set_timing_derate -early [expr 1 - $::env(TIME_DERATING_CONSTRAINT) / 100.0]
set_timing_derate -late  [expr 1 + $::env(TIME_DERATING_CONSTRAINT) / 100.0]
if { [info exists ::env(OPENLANE_SDC_IDEAL_CLOCKS)] && $::env(OPENLANE_SDC_IDEAL_CLOCKS) } {
    unset_propagated_clock [all_clocks]
} else {
    set_propagated_clock [all_clocks]
}
