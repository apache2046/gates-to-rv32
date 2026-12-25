# UVM：把上一章手写的几层换成 UVM 的零件。UVM 的源码要先下载一次：python3 tools/setup.py --uvm
# 第一次编译要十几秒到一两分钟（UVM 去掉空行和注释还有四万行），之后换测试、换种子、换被测电路都不用重新编译。
# 每编译出一个程序，build/ 里多出约 300 MB，整章做完约 2.5 GB；不用了就 make clean。
#
# 小步骤（steps/，编译一次，以后每一步都是一眨眼）：
#   make step-hello [PLUS=+oops]     最小的测试；忘了举手会怎样
#   make step-report [PLUS=+bad]     报告的轻重和详细程度（PLUS=+UVM_VERBOSITY=UVM_HIGH 看细节）
#   make step-phases                 组件树与各个阶段的次序
#   make step-factory                factory：不改代码就换掉造出来的东西
#   make step-config                 配置数据库
#   make step-tlm                    analysis port：一人广播，多人订阅
#   make step-seq                    sequence、sequencer、driver 怎样握手
# 完整的 FIFO 环境（tb/，被测电路是上一章的 ../oop/fifo.sv）：
#   make fifo                        跑一次。可以加 TEST=corner_test N=2000 SEED=3 DUT=fifo_lap
#   make hunt                        六个有错的 FIFO × 三个测试
# 带寄存器的倒计时器（reg/，被测电路是 tmr.sv）：
#   make tmr                         跑一次。可以加 TEST=bash_test DUT=tmr_load8
#   make hunt-tmr [NOSB=1]           五个有错的倒计时器 × 六个测试；NOSB=1 拿掉参考模型
#   make seeds                       随机测试换 20 个种子，各抓住几次
# 自己的电路从哪里开始写：
#   make template [PLUS=+bug]        template.sv，一个文件的最小模板
# 练习：
#   make ex-NAME [SOL=1]             factory stall latency regs（改 ex/NAME.svh）
OWN_CHECK = 1
EX    = factory stall latency regs
STEPS = hello report phases factory config tlm seq
include ../common.mk

UVM  := $(ROOT)/.tools/uvm/1800.2-2020.3.2
N    ?= 1000
SEED ?= 1

# --vpi 是 UVM 的 C 代码要的；UVM_NO_MALLOC 避开 macOS 没有的 malloc.h；-O0 让 C++ 编译得快一些
VUVM  = $(VERILATOR) --binary --timing --assert --coverage-user --vpi -j 4 -Wno-fatal -Wno-lint -Wno-style -Wno-TIMESCALEMOD --quiet \
        -CFLAGS "-O0 -DUVM_NO_MALLOC -Wno-deprecated-declarations" +incdir+$(UVM)/src $(UVM)/src/uvm_pkg.sv $(UVM)/src/dpi/uvm_dpi.cc
RUN   = +verilator+quiet +UVM_NO_RELNOTES

$(UVM)/src/uvm_pkg.sv:
	@echo "还没有 UVM 的源码：请先运行 python3 tools/setup.py --uvm"; exit 1

$(B)/steps/sim: $(wildcard steps/*) tb/verdict.svh $(UVM)/src/uvm_pkg.sv | $(B)
	$(VUVM) --top-module top -Isteps -Itb -Mdir $(B)/steps -o sim steps/top.sv

step-%: $(B)/steps/sim
	$(B)/steps/sim $(RUN) +verilator+coverage+file+$(B)/steps/cov.dat +UVM_TESTNAME=$*_test $(PLUS)

# 七份 FIFO（一份正确、六份有错）编进同一个程序，运行时用 +dut= 选
FIFOS    = ../oop/fifo.sv $(wildcard ../oop/bugs/fifo_*.sv)
FIFO_SRC = $(B)/fifo_zoo.sv ../oop/tb/fifo_if.sv tb/fifo_uvm_pkg.sv
FIFO_DEP = $(B)/fifo_zoo.sv $(wildcard tb/*) $(wildcard ../oop/tb/*.svh) ../oop/tb/fifo_if.sv $(UVM)/src/uvm_pkg.sv
$(B)/fifo_zoo.sv: zoo.py $(FIFOS) | $(B)
	$(PY) zoo.py $(FIFOS) > $@

$(B)/fifo/sim: $(FIFO_DEP)
	$(VUVM) --top-module tb_fifo -Itb -I../oop/tb -Mdir $(B)/fifo -o sim $(FIFO_SRC) tb/tb_fifo.sv

fifo: $(B)/fifo/sim
	$(B)/fifo/sim $(RUN) +verilator+seed+$(SEED) +verilator+coverage+file+$(B)/fifo/cov.dat +UVM_TESTNAME=$(or $(TEST),base_test) +n=$(N) +dut=$(basename $(notdir $(or $(DUT),fifo))) $(PLUS)

hunt: $(B)/fifo/sim
	@$(PY) hunt.py fifo --n $(N) --seed $(SEED)

# 倒计时器：同样的办法，一份正确、五份有错
TMRS    = tmr.sv $(wildcard bugs/tmr_*.sv)
REG_SRC = reg/tmr_if.sv reg/tmr_uvm_pkg.sv
$(B)/tmr_zoo.sv: zoo.py $(TMRS) | $(B)
	$(PY) zoo.py $(TMRS) > $@

$(B)/tmr/sim: $(B)/tmr_zoo.sv $(wildcard reg/*) tb/verdict.svh $(UVM)/src/uvm_pkg.sv
	$(VUVM) --top-module tb_tmr -Ireg -Itb -Mdir $(B)/tmr -o sim $(B)/tmr_zoo.sv $(REG_SRC) reg/tb_tmr.sv

tmr: $(B)/tmr/sim
	$(B)/tmr/sim $(RUN) +verilator+seed+$(SEED) +verilator+coverage+file+$(B)/tmr/cov.dat +UVM_TESTNAME=$(or $(TEST),event_test) +n=$(N) +dut=$(basename $(notdir $(or $(DUT),tmr))) $(PLUS)

hunt-tmr: $(B)/tmr/sim
	@$(PY) hunt.py tmr --n $(N) --seed $(SEED) $(if $(NOSB),--nosb)

seeds: $(B)/tmr/sim
	@$(PY) seeds.py

$(B)/template/sim: template.sv $(UVM)/src/uvm_pkg.sv | $(B)
	$(VUVM) --top-module top -Mdir $(B)/template -o sim template.sv

template: $(B)/template/sim
	$(B)/template/sim $(RUN) +verilator+seed+$(SEED) +verilator+coverage+file+$(B)/template/cov.dat $(PLUS)

# 练习：你写的 .svh 被 ex/pkg_NAME.sv 包进一个 package，和整个环境一起编译，再由 judge.py 换着电路和种子运行
ex-factory ex-stall ex-latency: ex-%: $(FIFO_DEP)
	$(VUVM) +define+EX --top-module tb_fifo -I$(EXDIR) -Itb -I../oop/tb -Mdir $(B)/ex_$* -o sim $(FIFO_SRC) ex/pkg_$*.sv tb/tb_fifo.sv
	@$(PY) judge.py $*

PWMS = pwm.sv $(wildcard bugs/pwm_*.sv)
$(B)/pwm_zoo.sv: zoo.py $(PWMS) | $(B)
	$(PY) zoo.py $(PWMS) > $@

ex-regs: $(B)/pwm_zoo.sv $(UVM)/src/uvm_pkg.sv
	$(VUVM) --top-module tb_regs -I$(EXDIR) -Ireg -Itb -Mdir $(B)/ex_regs -o sim $(B)/pwm_zoo.sv $(REG_SRC) ex/tb_regs.sv
	@$(PY) judge.py regs

check: | $(B)
	@for s in $(STEPS); do $(MAKE) -s step-$$s > $(B)/step_$$s.log 2>&1 && echo "PASS  step-$$s" || { cat $(B)/step_$$s.log; exit 1; }; done
	@$(MAKE) -s hunt
	@$(MAKE) -s hunt-tmr
	@$(MAKE) -s template > $(B)/template.log 2>&1 && echo "PASS  template" || { cat $(B)/template.log; exit 1; }
	@$(MAKE) -s solutions
	@echo "CHECK PASS：uvm"
