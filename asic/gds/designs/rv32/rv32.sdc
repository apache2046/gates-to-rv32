# 处理器的时序约束。先用流程自带的那一套（时钟、扇出、边沿、负载、5% 的保险……），再改掉存储器接口的几条。
source $::env(SCRIPTS_DIR)/base.sdc

# 存储器在芯片外面，读是组合的：同一个周期里地址出去、数据回来。20 ns 要分成三段：
#     地址从触发器走到引脚  +  存储器查表  +  数据从引脚走到下一级触发器
# 自带的约束说“每个输出在周期的 80% 之前出去，每个输入在 20% 的时候就到”，两条各管各的；
# 照它的说法，数据比地址还早到，时序报告全绿，接上真的存储器却跑不起来。
set addr_out 11.0       ;# 时钟沿之后最多 11 ns，地址要出现在引脚上
set mem_time 4.0        ;# 存储器从地址到数据要 4 ns（一片理想化的存储器：买得到的异步 SRAM 要 8 到 10 ns）
#     先写的是 8（split8.sdc），最慢的 corner 里 dmem_re 差 1.32 ns：读信号要等“这条指令会不会陷入”算完才敢发出去；
#     数据回来的那一段却富余 4.62 ns。改成 10，布线之前估着够了，布完线还差 0.055 ns。再挪 1 ns，两头才都有余地
set clk      [get_clocks clk]
set addr     [get_ports {imem_addr[*] dmem_addr[*] dmem_re}]
set data     [get_ports {imem_rdata[*] dmem_rdata[*]}]

set_output_delay -max [expr $::env(CLOCK_PERIOD) - $addr_out] -clock $clk $addr
set_input_delay  -max [expr $addr_out + $mem_time]            -clock $clk $data
set_input_delay  -min 2.0                                     -clock $clk $data   ;# 数据最早也要 2 ns 后才变
