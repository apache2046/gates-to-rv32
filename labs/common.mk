# labs/common.mk：每个实验目录的 Makefile 都 include 这一份。
#
# 约定：设计写在 foo.sv（模块名 foo），测试台写在 tb_foo.sv（模块名 tb_foo）。
#   make sim-foo       用 Icarus Verilog 编译并仿真，波形写到 build/foo.vcd
#   make wave-foo      仿真后打开波形（装了 Surfer 就用 Surfer，否则用 GTKWave）
#   make vsim-foo      改用 Verilator 仿真同一对文件
#   make lint-foo      用 Verilator 做静态检查
#   make synth-foo     用 Yosys 综合，打印用了哪些逻辑单元
#   make sch-foo       画原理图 build/foo.svg（Yosys + netlistsvg）
#   make depth-foo     数一数最长的组合路径要穿过几级门
#   make fmax-foo      放进一块 iCE40 FPGA，报告逻辑单元数和最高时钟频率
#   make formal-foo    用 SymbiYosys 跑 foo.sby
#   make clocks-foo    数一数设计里有几个时钟，有没有跨时钟的路径
#   make grade-foo     交作业：检查练习 foo，并把结果记到网页上；make reset-foo 恢复最初的骨架
#   make ex-foo        只运行练习 ex/foo.sv 的测试台 ex/tb_foo.sv，看完整的输出；加 SOL=1 改为检查参考答案 sol/foo.sv
#   make check         本目录全部设计：仿真、静态检查，每道练习的参考答案都要通过
# 换一份设计文件用 DUT=路径，例如 make sim-foo DUT=bugs/foo_late.sv。
# 设计依赖的其他源文件在本目录的 Makefile 里写成 DEPS_foo = bar.sv。

ifneq ($(words $(CURDIR)),1)
$(error 课程文件夹的路径里有空格，make 会找不到工具，请挪到没有空格的地方：$(CURDIR))
endif
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)

# 工具装在课程目录的 .tools/ 里，把它们放到 PATH 最前面。
# SHELL 写成 env bash 不是多此一举：写 /bin/sh 或 /bin/bash 时，macOS 自带的 make 3.81 会跳过 shell 直接执行简单命令，
# 用的是改动之前的 PATH，找不到（或者找错）.tools/ 里的工具。
SHELL := /usr/bin/env bash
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
PY        ?= python3 -B
IVFLAGS   ?= -g2012 -Wall -Wno-timescale
VLFLAGS   ?= --lint-only -Wall -Wno-DECLFILENAME --quiet
B         := build

# 设计文件：默认是 foo.sv，DUT= 可以换成另一份实现
src = $(if $(DUT),$(DUT),$*.sv)

# 编译仿真模型：命令原样打印（make -s 时不打印），编译信息里滤掉一句无害的提示：
# “sorry: constant selects in always_* processes are not fully supported”，意思是这个块会多算几次，结果不受影响。
# iverilog 的退出码是错误的个数，只留 8 位：正好 256 个错误时是 0，旧的 .vvp 还在的话，接着跑的就是旧程序。所以另外看一眼最后那句“N error(s)”。
flag1 = $(firstword -$(MAKEFLAGS))
quiet = $(if $(findstring =,$(flag1)),,$(findstring s,$(flag1)))
define iv
	$(if $(quiet),,$(info $(IVERILOG) $(strip $(1))))@$(IVERILOG) $(1) 2> $(B)/iv_$*.log; \
	rc=$$?; grep -v "sorry: constant selects in always_" $(B)/iv_$*.log >&2; if grep -q "^[0-9]* error(s) during" $(B)/iv_$*.log; then rc=1; fi; exit $$rc
endef

# 运行仿真。断言失败时 vvp 只打印一行 ERROR，退出码仍然是 0，测试台也可能照样打印 PASS；这里补上：只要出现过 ERROR 就算失败。
define vv
	@$(if $(quiet),,echo "$(subst ",\",$(VVP) -n $(strip $(1)))";) set -o pipefail; $(VVP) -n $(1) | tee $(B)/vvp_$*.log; rc=$$?; \
	if grep -q "^ERROR: " $(B)/vvp_$*.log; then echo "FAIL  $*：有断言没有通过，见上面的 ERROR"; rc=1; fi; exit $$rc
endef

.PHONY: help check clean solutions
help:
	@sed -n '/^#/!q;s/^# \{0,1\}//p' $(firstword $(MAKEFILE_LIST))
	@$(if $(strip $(EX)),echo; echo "练习：$(EX)　用 make ex-NAME 检查，make grade-NAME 交作业",true)
	@$(if $(strip $(DESIGNS) $(DEMOS)),echo "设计：$(DESIGNS) $(DEMOS)"; echo "make sim-NAME | wave-NAME | vsim-NAME | lint-NAME | synth-NAME | sch-NAME | depth-NAME | fmax-NAME | formal-NAME | check | clean",true)

$(B):
	@mkdir -p $(B)

include $(ROOT)/tools/grade.mk

sim-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/tb_$*.vvp $(DEPS_$*) $(src) tb_$*.sv)
	$(call vv,$(B)/tb_$*.vvp $(PLUS))

wave-%: sim-%
	@if command -v surfer > /dev/null; then surfer $(B)/$*.vcd; else gtkwave $(B)/$*.vcd; fi

# 同一对文件改用 Verilator 仿真：先把电路和测试台翻译成 C++，编译，再运行
vsim-%: | $(B)
	$(VERILATOR) --binary --timing --assert -Wno-fatal -Wno-DECLFILENAME --top-module tb_$* -Mdir $(B)/v_$* -o sim $(VLSIM) $(DEPS_$*) $(src) tb_$*.sv > $(B)/v_$*.log 2>&1 || (cat $(B)/v_$*.log; false)
	$(B)/v_$*/sim $(PLUS)

lint-%:
	$(VERILATOR) $(VLFLAGS) --top-module $* $(DEPS_$*) $(src)

synth-%: | $(B)
	$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); synth -top $* -flatten; tee -o $(B)/$*.stat stat"
	@cat $(B)/$*.stat

sch-%: | $(B)
	$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); hierarchy -top $*; proc; opt_clean -purge; write_json $(B)/$*.json"
	netlistsvg $(B)/$*.json -o $(B)/$*.svg
	@echo "原理图已写到 $(B)/$*.svg"

# 逻辑级数：-noabc 不让工具重新组织逻辑，数出来的就是代码写出来的结构。N=32 这样的参数写进 P=，例如 make depth-add P="-set N 32"
depth-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); $(if $(P),chparam $(P) $*;) synth -top $* -flatten -noabc; tee -o $(B)/$*.ltp ltp -noff; tee -a $(B)/$*.ltp stat"
	@$(PY) $(ROOT)/tools/ltpsum.py $(B)/$*.ltp

# 把设计放进一块 iCE40 HX8K，问 nextpnr：用了多少逻辑单元，最高能跑多快
fmax-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); $(if $(P),chparam $(P) $*;) synth_ice40 -top $* -json $(B)/$*.json"
	@nextpnr-ice40 --hx8k --package ct256 --json $(B)/$*.json --pcf-allow-unconstrained --seed $(or $(SEED),1) --quiet --log $(B)/$*.pnr.log
	@grep "ICESTORM_LC:" $(B)/$*.pnr.log | head -1
	@grep "Max frequency" $(B)/$*.pnr.log | tail -1

formal-%:
	$(SBY) -f $*.sby

# 给触发器加 keep，是为了不让综合把两只“看上去一样”的触发器合并成一只
clocks-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); hierarchy -top $*; proc; flatten; setattr -set keep 1 t:\$$dff t:\$$adff t:\$$dffsr; synth -top $*; write_json $(B)/$*_clocks.json"
	@$(PY) $(ROOT)/tools/cdccheck.py $(B)/$*_clocks.json --top $*

# 练习：读者改 ex/ 里的文件，参考答案在 sol/，测试台在 ex/tb_*.sv。通过时打印一行 PASS 并以 0 退出
EXDIR = $(if $(SOL),sol,ex)
ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/ex_$*.vvp $(DEPS_ex_$*) $(EXDIR)/$*.sv ex/tb_$*.sv)
	$(call vv,$(B)/ex_$*.vvp $(PLUS))

solutions:
	@mkdir -p $(B); for e in $(EX); do $(MAKE) -s ex-$$e SOL=1 > $(B)/ex_$$e.log 2>&1 && echo "PASS  练习 $$e 的参考答案" || { cat $(B)/ex_$$e.log; echo "FAIL  练习 $$e 的参考答案"; exit 1; }; done

# DESIGNS：仿真和静态检查都要干净；DEMOS：只仿真（故意留着静态检查会指出的写法）
ifndef OWN_CHECK
check: $(B) $(addprefix sim-,$(DESIGNS) $(DEMOS)) $(addprefix lint-,$(DESIGNS)) solutions
	@echo "CHECK PASS：$(notdir $(CURDIR))"
endif

clean:
	rm -rf $(B) obj_dir
