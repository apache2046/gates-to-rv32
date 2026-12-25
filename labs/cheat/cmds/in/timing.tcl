# OpenSTA：这份网表在 1 GHz 下来不来得及
read_liberty ../../.tools/pdk/sky130_fd_sc_hd/timing/sky130_fd_sc_hd__tt_025C_1v80.lib
read_verilog build/cmds/counter_sky.v
link_design counter
create_clock -name clk -period 1.0 [get_ports clk]
set_input_delay  0.2 -clock clk [get_ports {rst en}]
set_output_delay 0.2 -clock clk [all_outputs]
report_checks -path_delay max
report_checks -path_delay min
report_wns
report_tns
