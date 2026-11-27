# 两个互不相干的时钟，静态时序分析会怎么看从 clk_a 域到 clk_b 域的那条路径（make sta-cross [ASYNC=1]）
read_liberty $::env(LIB)
read_verilog $::env(NET)
link_design pulse_sync

create_clock -name clk_a -period 10 [get_ports clk_a]
create_clock -name clk_b -period 7  [get_ports clk_b]
if {$::env(CDC_ASYNC)} {
    # 告诉工具：这两个时钟之间没有固定的关系，它们之间的路径不要按时序去查
    set_clock_groups -asynchronous -group clk_a -group clk_b
    puts "约束：clk_a 10 ns，clk_b 7 ns，并且 set_clock_groups -asynchronous"
} else {
    puts "约束：clk_a 10 ns，clk_b 7 ns（没有说明两个时钟的关系）"
}
puts "网表里的触发器（名字是综合工具起的）和它输出的信号："
foreach r [all_registers -cells] {
    set q [get_pins -of_objects $r -filter {direction == output}]
    puts "  [get_full_name $r]  [get_full_name [get_nets -of_objects $q]]"
}
puts "从 clk_a 域到 clk_b 域的路径："
report_checks -from [get_clocks clk_a] -to [get_clocks clk_b] -digits 2
