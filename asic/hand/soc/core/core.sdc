# 处理器的约束，按周期的几成来写。周期 20 ns 时和 asic/gds/designs/rv32/rv32.sdc 一个数也不差：
#     地址走到引脚 11 ns（55%）  +  存储器查表 4 ns（20%）  +  数据回来 5 ns（25%）
# 换一个周期，三段一起按比例缩放，也就是假设存储器跟着变快。
source $::env(SCRIPTS_DIR)/base.sdc

set T        $::env(CLOCK_PERIOD)
set addr_out [expr 0.55 * $T]
set mem_time [expr 0.20 * $T]
set clk      [get_clocks clk]
set addr     [get_ports {imem_addr[*] dmem_addr[*] dmem_re}]
set data     [get_ports {imem_rdata[*] dmem_rdata[*]}]

set_output_delay -max [expr $T - $addr_out]        -clock $clk $addr
set_input_delay  -max [expr $addr_out + $mem_time] -clock $clk $data
set_input_delay  -min [expr 0.10 * $T]             -clock $clk $data
