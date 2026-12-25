// 整个系统的源文件，按编译的次序；路径相对课程的根目录。每一种流程（仿真、综合、FPGA、版图）都读这一份。
// 处理器
cpu/sys/rtl/sys_pkg.sv
cpu/sys/rtl/ram.sv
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
// 互连
soc/rtl/mbus_pkg.sv
soc/rtl/arb_rr.sv
soc/rtl/mbus_port.sv
soc/rtl/mbus_err.sv
soc/rtl/mbus_xbar.sv
soc/rtl/mbus_ram.sv
soc/rtl/mbus_apb.sv
// 总是在的外设
soc/rtl/sfifo.sv
soc/rtl/uart16_tx.sv
soc/rtl/uart16_rx.sv
soc/rtl/uart16550.sv
soc/rtl/clint.sv
soc/rtl/plic.sv
soc/rtl/gpio.sv
soc/rtl/finisher.sv
// 可以不装的外设。//@ 开头的一行写着参数的名字：它是 0 的时候，sim/build.py 不编译下面的文件
//@ HAS_SPI
soc/rtl/spi_shift.sv
soc/rtl/spi.sv
//@ HAS_PWM
soc/rtl/pwm.sv
//@ HAS_DMA
soc/rtl/dma.sv
//@ HAS_VIDEO
soc/rtl/video.sv
//@ HAS_ACCEL
soc/rtl/accel_pe.sv
soc/rtl/accel_array.sv
soc/rtl/accel_buf.sv
soc/rtl/accel_load.sv
soc/rtl/accel_feed.sv
soc/rtl/accel_quant.sv
soc/rtl/accel_out.sv
soc/rtl/accel.sv
//@ HAS_LA
soc/rtl/logic_analyser.sv
//@ HAS_ROM
soc/rtl/bootrom.sv
//@ HAS_JTAG
soc/rtl/dbg_sync2.sv
soc/rtl/jtag_tap.sv
soc/rtl/jtag_dtm.sv
soc/rtl/dmi_cdc.sv
soc/rtl/debug_sba.sv
soc/rtl/debug_module.sv
soc/rtl/jtag_debug.sv
//@
// 顶层
soc/rtl/soc_top.sv
