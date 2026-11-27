# 第 2 章 · 位、向量与数
DESIGNS   = fourstate nibbles widths tripad
EXERCISES = sext12 bswap32
include ../common.mk

# 同一个信号被两条 assign 驱动：声明成 wire，还是声明成 logic，工具的反应不一样
two-wire: | $(B)
	$(IVERILOG) $(IVFLAGS) -s two_drivers -o $(B)/two_wire.vvp bugs/two_drivers.sv
	$(VVP) -n $(B)/two_wire.vvp
two-logic: | $(B)
	$(IVERILOG) $(IVFLAGS) -DUSE_LOGIC -s two_drivers -o $(B)/two_logic.vvp bugs/two_drivers.sv
	$(VVP) -n $(B)/two_logic.vvp

# 三态门综合到 iCE40 FPGA 会变成什么：make ice40-tripad
ice40-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(src); synth_ice40 -top $*; tee -o $(B)/$*.ice40.stat stat" > $(B)/$*.ice40.log 2>&1 || (cat $(B)/$*.ice40.log; false)
	@grep -E "cells$$|SB_|TBUF" $(B)/$*.ice40.stat

# 穷举 0/1/x/z 的运算结果（网页里“四态运算器”的数据来源）
table4: | $(B)
	$(IVERILOG) $(IVFLAGS) -s tb_table4 -o $(B)/tb_table4.vvp tb_table4.sv
	$(VVP) -n $(B)/tb_table4.vvp
