# 灯控器的设计文件。包写在最前面，顶层写在最后面；每个工具都读这一份。
# 路径相对 panel/ 这个目录，所以要在这个目录里运行工具。
rtl/panel_pkg.sv

# 前几章做好的零件：直接引用原来的文件，不拷贝
../../fsm/uart_tx.sv
../../fsmd/uart_rx.sv
../../stream/fifo.sv

rtl/tick_gen.sv
rtl/lamp.sv
rtl/cmd_rx.sv
rtl/cmd_exec.sv
rtl/panel.sv
