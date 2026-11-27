# 附录 A1 · 可综合子集速查的例子
#   make check        cheat.sv 里的全部模块：Verilator lint、Icarus 仿真（tb_cheat.sv）、Yosys 综合
#   make cells        每个模块被 Yosys 变成了哪些元件（make cells M=ch_mux2 只看一个）
#   make bad-latch    反面例子（bad.sv）：latch multidrive width blocking loop，看工具怎么说
OWN_CHECK = 1
include ../common.mk
PY ?= python3 -B

.PHONY: cells
check: | $(B)
	@$(VERILATOR) --lint-only -Wall -Wno-DECLFILENAME -Wno-MULTITOP --quiet cheat.sv
	@echo "lint 干净：cheat.sv"
	@$(IVERILOG) $(IVFLAGS) -s tb_cheat -o $(B)/tb_cheat.vvp cheat.sv tb_cheat.sv
	@$(VVP) -n $(B)/tb_cheat.vvp $(PLUS) | grep -v "finish called"
	@$(PY) $(ROOT)/tools/svcells.py cheat.sv --strict > $(B)/cells.txt && echo "综合通过：`wc -l < $(B)/cells.txt | tr -d ' '` 个模块"

cells:
	@$(PY) $(ROOT)/tools/svcells.py cheat.sv $(M)

# 反面例子：Verilator 的警告，和 Yosys 综合出来的东西
bad-%:
	@$(VERILATOR) --lint-only -Wall -Wno-DECLFILENAME --top-module bad_$* bad.sv 2>&1 | grep -E "^%(Warning|Error)-" | grep -v "Exiting due to" | sort -u -t: -k1,1 | sed "s/^/Verilator：/" | grep . || echo "Verilator：没有警告"
	@$(PY) $(ROOT)/tools/svcells.py bad.sv --yosys bad_$*
