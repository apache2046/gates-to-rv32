# 小电脑比别的芯片多一个时钟：调试口的 TCK，从 28 号引脚（EXT0）进来，和 25 MHz 没有任何关系，还随时会停。
source [file join [file dirname [file normalize [info script]]] ../../chip.sdc]
create_clock [get_pins p28_ext0/p2c] -name tck -period 200                   ;# 5 MHz，常见的调试器都跑得到
set_clock_uncertainty -setup $::env(CLOCK_UNCERTAINTY_CONSTRAINT) [get_clocks tck]
set_clock_uncertainty -hold  0.1 [get_clocks tck]
set_clock_transition $::env(CLOCK_TRANSITION_CONSTRAINT) [get_clocks tck]

# TMS、TDI 在 TCK 的下降沿换，TDO 也是；它们不归 25 MHz 管
set_input_delay  50 -clock tck -clock_fall -add_delay [get_ports {EXT1 EXT2}]
set_output_delay 50 -clock tck -add_delay [get_ports EXT3]

# 按键、串口、键盘、复位：什么时候变都行，和 25 MHz 没有关系，在芯片里都先过两级触发器（gpio.sv、uart16_rx.sv、ps2_kbd.sv、g1_chip.sv）
set_false_path -from [get_ports {BTN_UP_N BTN_DOWN_N BTN_LEFT_N BTN_RIGHT_N BTN_A_N UART_RX PS2_CLK PS2_DAT RST_N}]

# SRAM 宏的保持时间最难估准：它们自己要的就比触发器长，时钟又单独走一支，两支差多少要布完线才知道。
# 布局布线时按 0.25 ns 留，最后检查时和别处一样，0.1 ns。不多留的话，布完线有一根地址线早到了 58 ps
if { ![info exists signoff] } {
    set_clock_uncertainty -hold 0.25 [get_pins {*u_mem.g.u/A_CLK *u_mem.g.u/B_CLK}]
}

# 两个时钟之间的线都在 soc/rtl/dmi_cdc.sv 里过了同步器，不要去算它们的时序
set_clock_groups -asynchronous -group clk25 -group tck
if { !([info exists ::env(OPENLANE_SDC_IDEAL_CLOCKS)] && $::env(OPENLANE_SDC_IDEAL_CLOCKS)) } { set_propagated_clock [get_clocks tck] }
