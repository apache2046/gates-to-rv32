# 第 7 章 · 存储器、参数化与握手
DESIGNS   = ram regfile rom fifo
EXERCISES = ram_be hsreg
include ../common.mk

# 同一个 ram，两种读方式，综合到 iCE40 各用什么资源：make ice40-ram SYNC=0 / SYNC=1
SYNC  ?= 0
DEPTH ?= 256
ice40-ram: | $(B)
	$(YOSYS) -q -p "read_verilog -sv ram.sv; chparam -set SYNC_READ $(SYNC) -set DEPTH $(DEPTH) ram; synth_ice40 -top ram; tee -o $(B)/ram_ice40.stat stat"
	@grep -E "cells$$|SB_" $(B)/ram_ice40.stat
