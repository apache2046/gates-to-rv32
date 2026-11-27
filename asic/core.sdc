# 处理器核的时序约束（SDC）。变量由 tools/starun.py 先设好：
#   PERIOD      时钟周期（ns）
#   IN_DELAY    外面送进来的信号（取指、读数据）在时钟沿之后多久才到（ns）
#   DRIVE_CELL / DRIVE_PIN   假设输入端口由哪个单元驱动
#   LOAD        输出端口接多大的负载（pF）
create_clock -name clk -period $PERIOD [get_ports clk]

set inputs [delete_from_list [all_inputs] [get_ports clk]]
set_input_delay  $IN_DELAY -clock clk $inputs
set_output_delay 0         -clock clk [all_outputs]
set_driving_cell -lib_cell $DRIVE_CELL -pin $DRIVE_PIN $inputs
set_load $LOAD [all_outputs]
