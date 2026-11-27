# 第 3 章 · 选择与译码
DESIGNS   = mux4 dec3to8 prienc8 opsel
DEMOS     = uniq
EXERCISES = hex7seg
include ../common.mk

# 七段译码表（网页里数码管小部件的数据来源；默认用参考答案）
seg7table: | $(B)
	$(IVERILOG) $(IVFLAGS) -s tb_seg7table -o $(B)/tb_seg7table.vvp solutions/hex7seg.sv tb_seg7table.sv
	$(VVP) -n $(B)/tb_seg7table.vvp
