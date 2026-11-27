# labs/common.mk —— 每个实验目录的 Makefile 都 include 这一份。
#
# 约定：设计写在 foo.sv（模块名 foo），测试台写在 tb_foo.sv（模块名 tb_foo）。
#   make sim-foo      用 Icarus Verilog 编译并仿真，波形写到 build/foo.vcd
#   make wave-foo     仿真后用 GTKWave 打开波形
#   make vsim-foo     改用 Verilator 仿真同一对文件
#   make lint-foo     用 Verilator 做静态检查
#   make synth-foo    用 Yosys 综合，打印用了哪些逻辑单元
#   make sch-foo      画原理图 build/foo.svg（Yosys + netlistsvg）
#   make formal-foo   用 SymbiYosys 跑 foo.sby
#   make fmax-foo    放进 iCE40 FPGA，报告逻辑单元数和最高时钟频率
#   make clocks-foo   数一数设计里有几个时钟，有没有跨时钟的路径
#   make check        本目录全部设计：仿真 + lint
# 设计依赖的其他源文件写成 DEPS_foo = bar.sv；换一份设计文件用 DUT=路径。

ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)

# 如果工具装在课程目录的 .tools/ 里，就把它们放到 PATH 最前面
empty :=
space := $(empty) $(empty)
LOCALBIN := $(wildcard $(ROOT)/.tools/oss-cad-suite/bin) $(wildcard $(ROOT)/.tools/node/node_modules/.bin)
ifneq ($(strip $(LOCALBIN)),)
export PATH := $(subst $(space),:,$(strip $(LOCALBIN))):$(PATH)
endif

IVERILOG  ?= iverilog
VVP       ?= vvp
VERILATOR ?= verilator
YOSYS     ?= yosys
SBY       ?= sby
IVFLAGS   ?= -g2012 -Wall -Wno-timescale
VLFLAGS   ?= --lint-only -Wall -Wno-DECLFILENAME --quiet
B         := build

# 设计文件：默认是 foo.sv，可用 DUT=bugs/foo_xxx.sv 换成另一份实现
src = $(if $(DUT),$(DUT),$*.sv)

.PHONY: help check clean
help:
	@echo "本目录的设计：$(DESIGNS)"
	@echo "make sim-NAME | wave-NAME | lint-NAME | synth-NAME | sch-NAME | formal-NAME | check | clean"

$(B):
	@mkdir -p $(B)

sim-%: | $(B)
	$(IVERILOG) $(IVFLAGS) -s tb_$* -o $(B)/tb_$*.vvp $(DEPS_$*) $(src) tb_$*.sv
	$(VVP) -n $(B)/tb_$*.vvp $(PLUS)

wave-%: sim-%
	gtkwave $(B)/$*.vcd

# make vsim-foo：同一对文件改用 Verilator 仿真（先编译成 C++ 再运行，断言默认打开）
vsim-%: | $(B)
	$(VERILATOR) --binary --timing --assert -Wno-fatal -Wno-DECLFILENAME --top-module tb_$* -Mdir $(B)/v_$* -o sim $(DEPS_$*) $(src) tb_$*.sv > $(B)/v_$*.log 2>&1 || (cat $(B)/v_$*.log; false)
	$(B)/v_$*/sim $(PLUS)

lint-%:
	$(VERILATOR) $(VLFLAGS) --top-module $* $(DEPS_$*) $(src)

synth-%: | $(B)
	$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); synth -top $*; tee -o $(B)/$*.stat stat"
	@cat $(B)/$*.stat

sch-%: | $(B)
	$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); hierarchy -top $*; proc; opt_clean -purge; write_json $(B)/$*.json"
	netlistsvg $(B)/$*.json -o $(B)/$*.svg
	@echo "原理图已写到 $(B)/$*.svg"

formal-%:
	$(SBY) -f $*.sby

# make fmax-foo：把设计放进一块 iCE40 HX8K，问 nextpnr 它用了多少逻辑单元、最高能跑多快（第 5 章讲这两行怎么读）
fmax-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); synth_ice40 -top $* -json $(B)/$*.json"
	@nextpnr-ice40 --hx8k --package ct256 --json $(B)/$*.json --pcf-allow-unconstrained --seed 1 --quiet --log $(B)/$*.pnr.log
	@grep "ICESTORM_LC:" $(B)/$*.pnr.log | head -1
	@grep "Max frequency" $(B)/$*.pnr.log | tail -1

# make clocks-foo：设计里有几个时钟？有没有信号从一个时钟的触发器直接走到另一个时钟的触发器？（tools/cdccheck.py，第 20 章细讲）
# 给触发器加 keep，是为了不让综合把两只“看上去一样”的触发器合并成一只
clocks-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); hierarchy -top $*; proc; flatten; setattr -set keep 1 t:\$$dff t:\$$adff t:\$$dffsr; synth -top $*; write_json $(B)/$*_clocks.json"
	@python3 -B $(ROOT)/tools/cdccheck.py $(B)/$*_clocks.json --top $*

# DESIGNS：仿真 + lint 都要干净；DEMOS：只仿真（故意留着 lint 会指出的写法）
# 目录自己定义 check 时，先写 OWN_CHECK = 1 再 include 本文件
ifndef OWN_CHECK
check: $(addprefix sim-,$(DESIGNS) $(DEMOS)) $(addprefix lint-,$(DESIGNS))
	@echo "CHECK PASS：$(DESIGNS) $(DEMOS)"
endif

# 练习：待完成的文件在本目录（EXERCISES 列出），参考答案在 solutions/ 下
.PHONY: solutions
solutions:
	@for e in $(EXERCISES); do $(MAKE) -s sim-$$e DUT=solutions/$$e.sv || exit 1; done

clean:
	rm -rf $(B) obj_dir
