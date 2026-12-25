# 忘了定义时钟
read_liberty ../../.tools/pdk/sky130_fd_sc_hd/timing/sky130_fd_sc_hd__tt_025C_1v80.lib
read_verilog build/cmds/counter_sky.v
link_design counter
report_checks -path_delay max
