# 第 5 章 · 时钟、触发器与非阻塞赋值
DESIGNS      = dff counter shift2 ticker button mulpipe
DEMOS        = resets
EXERCISES    = rise lfsr8
DEPS_mulpipe = mulreg.sv
include ../common.mk

# mulreg 没有自己的测试台：tb_mulpipe.sv 把它和 mulpipe 放在一起测。这里只补上它的 lint
check: lint-mulreg

# 没有复位的计数器在仿真里的样子
norst: | $(B)
	$(IVERILOG) $(IVFLAGS) -s tb_norst -o $(B)/tb_norst.vvp bugs/counter_norst.sv tb_norst.sv
	$(VVP) -n $(B)/tb_norst.vvp

# 把 W 位计数器放进 iCE40 HX8K，问 nextpnr 它最高能跑多快：make fmax-counter W=32
# （别的设计用 common.mk 里通用的 make fmax-NAME）
W ?= 8
fmax-counter: | $(B)
	$(YOSYS) -q -p "read_verilog -sv counter.sv; chparam -set W $(W) counter; synth_ice40 -top counter -json $(B)/counter_$(W).json"
	nextpnr-ice40 --hx8k --package ct256 --json $(B)/counter_$(W).json --pcf-allow-unconstrained --seed 1 --quiet --log $(B)/counter_$(W).pnr.log
	@grep "ICESTORM_LC:" $(B)/counter_$(W).pnr.log | head -1
	@grep "Max frequency" $(B)/counter_$(W).pnr.log | tail -1
