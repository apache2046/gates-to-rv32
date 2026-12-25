# 第二次尝试用的约束：和 rv32.sdc 只差一个数，地址要在 10 ns 之内出去。差 0.055 ns 没有过。
source $::env(SCRIPTS_DIR)/base.sdc
set addr_out 10.0
set mem_time 4.0
set clk      [get_clocks clk]
set addr     [get_ports {imem_addr[*] dmem_addr[*] dmem_re}]
set data     [get_ports {imem_rdata[*] dmem_rdata[*]}]

set_output_delay -max [expr $::env(CLOCK_PERIOD) - $addr_out] -clock $clk $addr
set_input_delay  -max [expr $addr_out + $mem_time]            -clock $clk $data
set_input_delay  -min 2.0                                     -clock $clk $data   ;# 数据最早也要 2 ns 后才变
