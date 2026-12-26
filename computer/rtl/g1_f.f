// 变体 F（iCE40UP5K）的全部源文件，按编译的次序；路径相对课程的根目录。顶层是 g1_fpga（带引脚单元）或者 g1_chip，CHIP = 0
// 处理器
cpu/sys/rtl/sys_pkg.sv
cpu/common/alu_pkg.sv
cpu/common/rv_pkg.sv
cpu/common/alu.sv
cpu/multi/regfile_1r.sv
cpu/common/decoder.sv
cpu/common/lsu.sv
cpu/multi/core_multi.sv
soc/alt/mem2mbus.sv
// 互连和现成的外设
soc/rtl/mbus_pkg.sv
soc/rtl/arb_rr.sv
soc/rtl/mbus_port.sv
soc/rtl/mbus_err.sv
soc/rtl/mbus_xbar.sv
soc/rtl/mbus_apb.sv
soc/rtl/sfifo.sv
soc/rtl/uart16_tx.sv
soc/rtl/uart16_rx.sv
soc/rtl/uart16550.sv
soc/rtl/gpio.sv
soc/rtl/finisher.sv
soc/rtl/spi_shift.sv
soc/rtl/spi.sv
soc/rtl/bootrom.sv
fpga/board/rtl/por.sv
// 这一章新写的
computer/rtl/mem/mem_1rw.sv
computer/rtl/mem/mem_1r1w.sv
computer/rtl/mem/rom8.sv
computer/rtl/mbus_sram.sv
computer/rtl/qspi_mem.sv
computer/rtl/mtime.sv
computer/rtl/sound.sv
computer/rtl/g1_id.sv
computer/rtl/vga_text.sv
computer/rtl/term_ctl.sv
computer/rtl/term.sv
computer/rtl/ps2_kbd.sv
computer/rtl/cursor_reply.sv
computer/rtl/line_merge.sv
computer/rtl/g1_soc.sv
computer/rtl/g1_chip.sv
