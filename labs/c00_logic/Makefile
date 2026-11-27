# 第 0 章 · 数字逻辑基础：从开关到触发器
#   make sim-sr_latch       门级的 SR 锁存器
#   make sim-latch_vs_ff    同一组输入下的 D 锁存器和 D 触发器
#   make sim-dff_ms         量出主从触发器的建立时间和保持时间
#   make sim-hazard         组合逻辑的毛刺
#   make sim-ffzoo          触发器一家（RTL 写法）；make cells 看 Yosys 把它们各认成什么
# 门级的几个电路带着延迟和反馈环，只仿真、不做 lint。
DESIGNS   = ffzoo
DEMOS     = sr_latch latch_vs_ff dff_ms hazard
EXERCISES = sr_nand t_from_d
DEPS_latch_vs_ff = d_latch.sv dff_ms.sv
DEPS_dff_ms      = d_latch.sv
DEPS_t_from_d    = ffzoo.sv
include ../common.mk

PY ?= python3 -B
FAMILY := ff_d ff_en ff_srst ff_arst ff_t ff_jk latch_d
.PHONY: cells
cells:
	@$(PY) $(ROOT)/tools/svcells.py ffzoo.sv $(FAMILY)
