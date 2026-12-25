# 同一份网表，要求 3.3 GHz
read_liberty ../../.tools/pdk/sky130_fd_sc_hd/timing/sky130_fd_sc_hd__tt_025C_1v80.lib
read_verilog build/cmds/counter_sky.v
link_design counter
create_clock -name clk -period 0.3 [get_ports clk]
report_checks -path_delay max
