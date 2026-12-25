// CPU=multi：用多周期处理器 core_multi 换掉 core_sys。这几个文件代替 rtl/soc.f 里 cpu/sys/rtl/ 的那些，其余的文件一个不换。
cpu/sys/rtl/sys_pkg.sv
cpu/common/alu_pkg.sv
cpu/common/rv_pkg.sv
cpu/common/alu.sv
cpu/multi/regfile_1r.sv
cpu/common/decoder.sv
cpu/common/lsu.sv
cpu/multi/core_multi.sv
soc/alt/mem2mbus.sv
soc/alt/multi.sv
