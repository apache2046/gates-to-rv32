# 第 4 章 · 加减、比较与移位：搭一个 ALU
DESIGNS     = fulladd ripple ksa addsub shifter alu mul div fixmul
EXERCISES   = cmp8
DEPS_ripple = fulladd.sv
DEPS_alu    = alu_pkg.sv
include ../common.mk

# 最长组合路径上有多少级门、一共多少个门：make depth-ripple N=32 / make depth-ksa N=32
# -noabc：不让优化器重排逻辑，量的就是源码里写出来的结构
N ?= 8
depth-%: | $(B)
	$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $*.sv; chparam -set N $(N) $*; synth -top $* -flatten -noabc; tee -o $(B)/$*.ltp ltp -noff; tee -a $(B)/$*.ltp stat"
	@grep -E "Longest topological path|cells$$" $(B)/$*.ltp
