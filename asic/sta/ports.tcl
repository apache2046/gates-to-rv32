# 每组输入端口最多能晚到多少：先假设都在时钟沿那一刻到，剩下的 slack 就是可以分给外面的时间
create_clock -name clk -period $T [get_ports clk]
set_input_delay 0 -clock clk [all_inputs -no_clocks]
set_driving_cell -lib_cell sky130_fd_sc_hd__inv_2 -pin Y [all_inputs -no_clocks]
puts "周期 $T ns，各组输入最晚可以在时钟沿之后多久到（ns）："
foreach g {imem_rdata* dmem_rdata* irq_software irq_timer irq_external mtime* rst} {
    set p [lindex [find_timing_paths -path_delay max -from [get_ports $g] -to [all_registers -data_pins]] 0]
    puts [format "  %-14s %6.2f   最紧的一条到 %s" [string trim $g *] [get_property $p slack] [get_full_name [get_property $p endpoint]]]
}
