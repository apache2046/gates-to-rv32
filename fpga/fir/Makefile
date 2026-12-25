# 一个十六抽头的滤波器，三种接法
#   make sim                  三种都和 Python 的模型逐位比，量出各自的延迟；BUG=noclear 或者 BUG=shifted 换成一份写错的
#   make gate                 同一个测试台，电路换成综合到 ECP5 的网表
#   make table                延迟、资源、最高频率
#   make speed                三种各布局布线五颗种子（一共两三分钟），结果存在 ../pnr/results/ 里
#   make wave                 把每个周期的输入和输出写进 build/wave.txt，给网页画图
#   make check                除了 speed 以外的全部
OWN_CHECK = 1
include ../../labs/common.mk
.PHONY: sim gate table json speed wave check vectors
FORMS = fir_direct fir_tree fir_transposed
DUT_noclear = fir_direct
DUT_shifted = fir_transposed

vectors: | $(B)
	@$(PY) model.py $(B)

# $(1) 模块  $(2) 它的源文件  $(3) 给仿真的选项
one = $(IVERILOG) $(IVFLAGS) -DDUT=$(1) -s tb_fir -o $(B)/$(1).vvp $(2) tb_fir.sv && $(VVP) -n $(B)/$(1).vvp +dir=$(B) $(3) > $(B)/$(1).log; rc=$$?; \
      sed -n -E "s/^(PASS|FAIL) +(.*)/$(1) \1  \2/p" $(B)/$(1).log; [ $$rc -eq 0 ]
sim: vectors
ifdef BUG
	@$(call one,$(DUT_$(BUG)),fir_pkg.sv bugs/$(BUG).sv)
else
	@for f in $(FORMS); do $(call one,$$f,fir_pkg.sv $$f.sv) || exit 1; done > $(B)/sim.txt; rc=$$?; cat $(B)/sim.txt; exit $$rc
endif

CELLS = $$(dirname $$(command -v $(YOSYS)))/../share/yosys/lattice
gate: vectors
	@for f in $(FORMS); do \
	    $(YOSYS) -q -p "read_verilog -sv fir_pkg.sv $$f.sv; synth_ecp5 -top $$f; write_verilog -noattr $(B)/$${f}_gate.v" || exit 1; \
	    $(IVERILOG) -g2012 -DNO_INCLUDES -I $(CELLS) -DDUT=$$f -s tb_fir -o $(B)/$${f}_gate.vvp $(CELLS)/common_sim.vh $(CELLS)/ccu2c_sim.vh ../soc/ecp5_big.sv $(B)/$${f}_gate.v tb_fir.sv 2> $(B)/gate.log || { head -20 $(B)/gate.log; exit 1; }; \
	    $(VVP) -n $(B)/$${f}_gate.vvp +dir=$(B) > $(B)/$${f}_gate.log; rc=$$?; sed -n -E "s/^(PASS|FAIL) +(.*)/$$f 的网表 \1  \2/p" $(B)/$${f}_gate.log; [ $$rc -eq 0 ] || exit 1; done

table json: | $(B)
	@$(MAKE) -s sim > /dev/null
	@$(PY) table.py $(if $(filter json,$@),--json)

speed:
	@cd ../pnr && $(PY) runs.py run $(FORMS) -n 5
	@$(MAKE) -s table

wave: vectors
	@$(call one,fir_direct,fir_pkg.sv fir_direct.sv,+wave=$(B)/wave.txt)

check: | $(B)
	@$(PY) model.py --coef
	@for f in $(FORMS); do $(VERILATOR) $(VLFLAGS) --top-module $$f fir_pkg.sv $$f.sv || exit 1; done
	@$(MAKE) -s sim
	@$(MAKE) -s gate
	@for b in noclear shifted; do if $(MAKE) -s sim BUG=$$b > $(B)/$$b.log 2>&1; then echo "FAIL  $${b} 没有抓住"; exit 1; else grep -q "FAIL  第" $(B)/$$b.log && sed -n "s/.*FAIL  /抓住  $${b}，/p" $(B)/$$b.log || exit 1; fi; done
	@echo "CHECK PASS：fpga/fir"
