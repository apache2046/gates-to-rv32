// 变体 C（自己的芯片）的全部源文件，按编译的次序；路径相对课程的根目录。顶层是 g1_chip，CHIP = 1。
// 成块的可写存储只有头两个模块：ram（一个写口、一个读口：cache、预测器、终端的字符内存）和 mem_1rw（单口，4 KiB 的片上 RAM）。
// 做版图的时候把这两个文件换成 SRAM 宏的版本，其余的一个字不动。三块 ROM（启动 ROM、字库、扫描码表）综合成门
cpu/sys/rtl/ram.sv
computer/rtl/mem/mem_1rw.sv
computer/rtl/mem/mem_1r1w__c.sv
computer/rtl/mem/rom8.sv
// 处理器
cpu/common/alu_pkg.sv
cpu/common/rv_pkg.sv
cpu/sys/rtl/sys_pkg.sv
cpu/sys/rtl/rvc.sv
cpu/sys/rtl/decode.sv
cpu/sys/rtl/alu.sv
cpu/sys/rtl/regfile.sv
cpu/sys/rtl/muldiv.sv
cpu/sys/rtl/bpred.sv
cpu/sys/rtl/icache.sv
cpu/sys/rtl/fetch.sv
cpu/sys/rtl/wbuf.sv
cpu/sys/rtl/dcache.sv
cpu/sys/rtl/lsu.sv
cpu/sys/rtl/csr.sv
cpu/sys/rtl/debug.sv
cpu/sys/rtl/custom_unit.sv
cpu/sys/rtl/core_sys.sv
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
soc/rtl/clint.sv
soc/rtl/plic.sv
soc/rtl/gpio.sv
soc/rtl/finisher.sv
soc/rtl/spi_shift.sv
soc/rtl/spi.sv
soc/rtl/pwm.sv
soc/rtl/bootrom.sv
soc/rtl/dbg_sync2.sv
soc/rtl/jtag_tap.sv
soc/rtl/jtag_dtm.sv
soc/rtl/dmi_cdc.sv
soc/rtl/debug_sba.sv
soc/rtl/debug_module.sv
soc/rtl/jtag_debug.sv
// 这一章新写的
computer/rtl/mbus_sram.sv
computer/rtl/qspi_mem.sv
computer/rtl/g1_id.sv
computer/rtl/vga_text.sv
computer/rtl/term_ctl.sv
computer/rtl/term.sv
computer/rtl/ps2_kbd.sv
computer/rtl/cursor_reply.sv
computer/rtl/line_merge.sv
computer/rtl/g1_soc.sv
computer/rtl/g1_chip.sv
