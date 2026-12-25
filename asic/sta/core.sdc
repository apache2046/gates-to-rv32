# 处理器核的时序约束。大写的变量由 sta.py 先设好（ns、pF）
create_clock -name clk -period $PERIOD [get_ports clk]
set_clock_uncertainty $UNCERTAINTY [get_clocks clk]

set inputs [all_inputs -no_clocks]
set_input_delay  $IN_DELAY  -clock clk $inputs
set_output_delay $OUT_DELAY -clock clk [all_outputs]

set_driving_cell -lib_cell $DRIVE_CELL -pin $DRIVE_PIN $inputs
set_load $LOAD [all_outputs]
