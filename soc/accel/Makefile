# 自定义指令与矩阵加速器。目标的含义见 ../../labs/common.mk 开头。
# 芯片里真正用的部件在 ../rtl（加速器）和 ../../cpu/sys/rtl（自定义指令），这里给它们配测试台、标准答案和写错的版本。
# C 程序在 ../sw/apps（matmul dot4 mmaccel digits），到上一层目录里跑：make run-digits
#
#   make sim-custom_unit               点积指令的执行单元；DUT=bugs/custom_unit__width.sv 换一份写错的
#   make iss-dot4                      教过的模拟器跑 ../sw/apps/dot4；TEACH=0 不教，直接跑
#   make sim-dataflow                  两种 systolic array 做同一件小活，波形在 build/dataflow.vcd
#   make sim-accel                     加速器做一份随机的考卷（golden.py 出题），用 Icarus；N=4 换阵列大小
#   make vsim-accel JOBS=400           同一个测试台改用 Verilator，快得多，考卷可以出长一点
#       SEED=7 换一份考卷 · ONE=K=64,M=16,P=16 只做指定的一件活 · PLUS=+lazy 总线随机停顿 · PLUS=+show 打印周期账
#       DUT=bugs/accel_feed__chain.sv 用它顶替同名的那个部件（文件名里 __ 前面的部分）
#   make catch                         每一份写错的加速器，都要被测试台抓到
#   make rvv                           编译器用向量指令做同一个点积（rvv_dot.c）；装了 Sail 的话，在三种寄存器长度上各跑一遍
#   make train                         下载数据，训练，量化：重新做一遍 data/ 里的文件（一两分钟）
#   make fpga                          放进 ECP5 FPGA，看资源和频率（十几分钟）
DESIGNS = custom_unit
EX      = skew rne dot4u wspe chain
OWN_CHECK = 1

RTL = ../rtl
SYS = ../../cpu/sys/rtl
TBS = ../bus/tb

include ../../labs/common.mk
.PHONY: paper vsim-accel catch rvv train fpga

# 设计先在本目录找，没有就去芯片的源文件里找
src = $(or $(DUT),$(firstword $(wildcard $*.sv $(RTL)/$*.sv $(SYS)/$*.sv)))

DEPS_dataflow = $(RTL)/accel_pe.sv $(RTL)/accel_array.sv ws_pe.sv ws_array.sv
sim-dataflow: sim-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/tb_$*.vvp $(DEPS_$*) tb_$*.sv)
	$(call vv,$(B)/tb_$*.vvp $(PLUS))

# ───────────────────────── 教模拟器认识自定义指令 ─────────────────────────
$(ROOT)/iss/build/libiss.a:
	@$(MAKE) -s -C $(ROOT)/iss
$(B)/teach: teach.cpp $(ROOT)/cpu/sys/tb/custom_model.h $(ROOT)/iss/build/libiss.a | $(B)
	@$(or $(CXX),c++) -std=c++17 -O2 -Wall -I$(ROOT)/iss -I$(ROOT)/cpu/sys/tb teach.cpp $(ROOT)/iss/build/libiss.a -o $@
iss-dot4: $(B)/teach
	@$(MAKE) -s -C .. elf-dot4 B=$(abspath $(B))
	@$(B)/teach $(if $(filter 0,$(TEACH)),--no) $(B)/dot4.elf

# ───────────────────────── 矩阵加速器 ─────────────────────────
N    ?= 8
JOBS ?= 12
SEED ?= 1
UNITS = $(RTL)/mbus_pkg.sv $(RTL)/arb_rr.sv $(RTL)/mbus_port.sv $(RTL)/sfifo.sv \
        $(patsubst %,$(RTL)/accel_%.sv,pe array buf load feed quant out) $(RTL)/accel.sv
BENCH = $(RTL)/mbus_err.sv $(RTL)/mbus_xbar.sv $(RTL)/mbus_ram.sv $(RTL)/mbus_rules.sv $(TBS)/mbus_watch.sv $(TBS)/mbus_lazy.sv ../tb/apb_master.sv
# DUT= 顶替清单里同名的那一份
part  = $(firstword $(subst __, ,$(basename $(notdir $(DUT)))))
PARTS = $(foreach f,$(UNITS),$(if $(filter $(part),$(basename $(notdir $(f)))),$(DUT),$(f)))
# 每种配置各用各的考卷和程序，几个 make 同时跑也不会互相踩到
TAG   = $(N)$(if $(LATENCY),_$(LATENCY))$(if $(DUT),_$(basename $(notdir $(DUT))))
PAPER = $(B)/jobs_$(TAG).hex

paper: | $(B)
	@$(PY) golden.py --n $(N) --jobs $(JOBS) --seed $(SEED) $(if $(ONE),--one $(ONE)) -o $(PAPER)

sim-accel: paper
	$(call iv,$(IVFLAGS) -Ptb_accel.N=$(N) $(if $(LATENCY),-Ptb_accel.LATENCY=$(LATENCY)) -s tb_accel -o $(B)/tb_accel_$(TAG).vvp $(PARTS) $(BENCH) tb_accel.sv)
	$(call vv,$(B)/tb_accel_$(TAG).vvp +jobs=$(PAPER) $(PLUS))

vsim-accel: paper
	@$(VERILATOR) --binary --timing --assert -j 2 -O3 -Wno-fatal -Wno-lint -Wno-style --top-module tb_accel -GN=$(N) $(if $(LATENCY),-GLATENCY=$(LATENCY)) \
		-Mdir $(B)/v_accel_$(TAG) -o sim $(PARTS) $(BENCH) tb_accel.sv > $(B)/v_accel_$(TAG).log 2>&1 || (cat $(B)/v_accel_$(TAG).log; false)
	@set -o pipefail; $(B)/v_accel_$(TAG)/sim +jobs=$(PAPER) $(PLUS) | grep -v "^- \|^-Info"

lint-accel:
	$(VERILATOR) $(VLFLAGS) --top-module accel -GN=$(N) $(PARTS)

# 每一份写错的都要抓得到。先让写对的那一份做同一份考卷：它也不通过的话，“抓到”就什么也说明不了
catch: | $(B)
	@$(MAKE) -s sim-accel JOBS=20 > $(B)/catch.log 2>&1 && echo "写对的那一份：$$(grep -o "PASS.*" $(B)/catch.log)" || { cat $(B)/catch.log; exit 1; }
	@for f in bugs/accel*.sv; do \
		if $(MAKE) -s sim-accel DUT=$$f JOBS=20 > $(B)/catch.log 2>&1; then echo "FAIL  没有抓到 $$f"; exit 1; fi; \
		echo "抓到 $$(basename $$f .sv)"; sed -n "s/^.*FAIL  /       /p" $(B)/catch.log; done

# ───────────────────────── 向量指令：课程的处理器没有，只编译，交给 Sail 跑 ─────────────────────────
rvv:
	@$(PY) rvv.py

# ───────────────────────── 训练、量化、FPGA ─────────────────────────
train:
	$(PY) train.py
	$(PY) quantize.py
fpga: | $(B)
	@$(PY) fpga.py

# ───────────────────────── 练习 ─────────────────────────
ex-dot4u: | $(B)
	$(call iv,$(IVFLAGS) -s tb_dot4u -o $(B)/ex_dot4u.vvp $(EXDIR)/dot4u/custom_unit.sv ex/tb_dot4u.sv)
	$(call vv,$(B)/ex_dot4u.vvp)
# 在整个芯片上跑，输出和 ex/tb_chain.txt 一字不差才算通过
ex-chain:
	@$(MAKE) -s -C .. run-ex_chain APP=accel/$(EXDIR)/chain.c OPT=-O2 HW=-GHAS_ACCEL=1 PLUS="--max 5M --expect accel/ex/tb_chain.txt" && echo "PASS  练习 chain"

# ───────────────────────── 全部 ─────────────────────────
check: | $(B)
	@$(MAKE) -s sim-custom_unit lint-custom_unit sim-dataflow PLUS=+rounds=50
	@for f in bugs/custom_unit*.sv; do if $(MAKE) -s sim-custom_unit DUT=$$f > $(B)/catch.log 2>&1; then echo "FAIL  没有抓到 $$f"; exit 1; fi; echo "抓到 $$f"; done
	@$(MAKE) -s iss-dot4 > $(B)/teach.log && echo "PASS  教过的模拟器"
	@if $(MAKE) -s iss-dot4 TEACH=0 > $(B)/teach.log 2>&1; then echo "FAIL  没有教过的模拟器也认识 dot4"; exit 1; fi
	@$(MAKE) -s rvv > $(B)/rvv.log 2>&1 && echo "PASS  向量指令的点积" || { cat $(B)/rvv.log; exit 1; }
	@$(MAKE) -s lint-accel N=8
	@$(MAKE) -s lint-accel N=4
	@$(MAKE) -s vsim-accel N=8 JOBS=300
	@$(MAKE) -s vsim-accel N=4 JOBS=300 PLUS=+lazy
	@$(MAKE) -s catch
	@$(MAKE) -s solutions
	@echo "CHECK PASS：accel"
