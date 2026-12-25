# 面向对象的 testbench：同一个 FIFO，从最小的 class 一直搭到分层的环境。全部用 Verilator 仿真。
#
# 小步骤（steps/ 里每个文件只讲一件事，几秒钟跑完）：
#   make step-txn          把“一笔 transaction”写成一个 class
#   make step-handle       变量里装的是 handle，不是对象（PLUS=+null 看忘了 new 会怎样）
#   make step-shallow      拷贝只拷一层
#   make step-inherit      继承，virtual 有没有差别
#   make step-param        参数化的 class，静态成员
#   make step-rand         rand 与各种约束
#   make step-hist         约束怎样改变概率：直方图
#   make step-cover        covergroup：什么算测到了
#   make step-fork         fork 的几种写法，看门狗
#   make step-mailbox      mailbox：两个线程之间传东西（PLUS=+oops 看少写一个 automatic 的后果）
#   make step-semaphore    semaphore：一把钥匙，一次只进去一个（PLUS=+nokey 看没有它会怎样）
#   make step-clocking     virtual interface 与 clocking：竞争怎么消失
#   make cost              randomize() 一次要多久：六种写法，两个求解器
# 完整的分层 testbench（tb/）：
#   make class             跑一次。可以加 TEST=corner|talk N=5000 SEED=3 DUT=bugs/fifo_lap.sv CLOSED=1 WAVE=1
#   make cov               跑完以后列出每一个覆盖仓命中了几次
#   make slow              每一笔都用约束求解，量一量有多慢
#   make plain             对照：不用 class、一个 module 写到底的 testbench（加 SIM=iverilog 换仿真器）
#   make hunt              六个有错的 FIFO 逐个试一遍（TESTS=base 只跑一个测试，N=200 每次少跑几笔）
#   make holes             覆盖率有洞的时候，是不是真的漏掉了错误（60 次运行，几分钟；PLUS=+list 逐次列出，PLUS=+why 查例外的原因）
# 练习：
#   make ex-NAME [SOL=1]   检查 ex/NAME.sv（或参考答案 sol/NAME.sv）：copies incr burst monitor cover pressure
OWN_CHECK = 1
EX    = copies incr burst monitor cover pressure
STEPS = txn handle shallow inherit param rand hist cover fork mailbox semaphore clocking
include ../common.mk

DUT  ?= fifo.sv
TEST ?= base
N    ?= 1000
SEED ?= 1
SIM  ?= verilator
D     = $(basename $(notdir $(DUT)))$(if $(CLOSED),_closed)$(if $(WAVE),_wave)

# --binary 编译成可执行文件；--coverage-user 打开 covergroup 和 cover property；-O0 让 C++ 编译得快一些
VSIM  = $(VERILATOR) --binary --timing --assert --coverage-user -j 4 -Wno-fatal -Wno-TIMESCALEMOD -Wno-ZERODLY --quiet -CFLAGS -O0
TB    = tb/fifo_if.sv tb/fifo_pkg.sv tb/tb_class.sv
PARTS = $(wildcard tb/*.svh)

TRACE_clocking = --trace-vcd
step-%: | $(B)
	$(VSIM) $(TRACE_$*) --top-module tb -Mdir $(B)/s_$* -o sim steps/$*.sv
	$(B)/s_$*/sim +verilator+quiet +verilator+coverage+file+$(B)/s_$*/cov.dat $(PLUS)

$(B)/s_cost/sim: steps/cost.sv | $(B)
	$(VSIM) --top-module tb -Mdir $(B)/s_cost -o sim steps/cost.sv

cost: $(B)/s_cost/sim
	$(PY) cost.py

$(B)/class_$(D)/sim: $(DUT) $(TB) $(PARTS) | $(B)
	$(VSIM) $(if $(WAVE),--trace-vcd) $(if $(CLOSED),+define+CLOSED) -Itb --top-module tb_class -Mdir $(B)/class_$(D) -o sim $(DUT) $(TB)

class: $(B)/class_$(D)/sim
	$(B)/class_$(D)/sim +verilator+quiet +verilator+seed+$(SEED) +verilator+coverage+file+$(B)/class_$(D)/cov.dat +test=$(TEST) +n=$(N) $(if $(WAVE),+wave) $(PLUS)

cov: class
	$(PY) covlist.py $(B)/class_$(D)/cov.dat

# 同一个环境，只是把 txn 换成“每一笔都要求解约束”的写法
slow: | $(B)
	$(VSIM) -Itb/slow -Itb --top-module tb_class -Mdir $(B)/slow -o sim fifo.sv $(TB)
	$(B)/slow/sim +verilator+quiet +verilator+coverage+file+$(B)/slow/cov.dat +n=$(N)

PLAIN = +seed=$(SEED) +n=$(N) $(if $(filter corner,$(TEST)),+corner) $(PLUS)
ifeq ($(SIM),iverilog)
plain: | $(B)
	$(call iv,$(IVFLAGS) -s tb_plain -o $(B)/plain_$(D).vvp $(DUT) tb_plain.sv)
	$(call vv,$(B)/plain_$(D).vvp $(PLAIN))
else
plain: $(B)/plain_$(D)/sim
	$(B)/plain_$(D)/sim +verilator+quiet $(PLAIN)
endif

$(B)/plain_$(D)/sim: $(DUT) tb_plain.sv | $(B)
	$(VERILATOR) --binary --timing -j 4 -Wno-fatal -Wno-TIMESCALEMOD --quiet -CFLAGS -O0 --top-module tb_plain -Mdir $(B)/plain_$(D) -o sim $(DUT) tb_plain.sv

holes: | $(B)
	@$(PY) holes.py $(PLUS)

hunt:
	@$(PY) hunt.py $(if $(TESTS),--tests $(TESTS)) --n $(N) --seed $(SEED)

# 练习：testbench 是 ex/tb_NAME.sv
ex-incr: | $(B)
	$(VSIM) -Itb --top-module tb_incr -Mdir $(B)/ex_incr -o sim tb/fifo_if.sv tb/fifo_pkg.sv $(EXDIR)/incr.sv ex/tb_incr.sv
	$(B)/ex_incr/sim +verilator+quiet +verilator+coverage+file+$(B)/ex_incr/cov.dat

$(addprefix ex-,$(filter-out pressure incr,$(EX))): ex-%: | $(B)
	$(VSIM) --top-module tb_$* -Mdir $(B)/ex_$* -o sim $(EXDIR)/$*.sv ex/tb_$*.sv
	$(B)/ex_$*/sim +verilator+quiet +verilator+coverage+file+$(B)/ex_$*/cov.dat

# 练习 pressure 用到整个分层环境，要对七份设计、三个种子各跑一次，交给裁判脚本
ex-pressure: | $(B)
	@$(PY) judge.py $(EXDIR)

check: | $(B)
	@for s in $(STEPS); do $(MAKE) -s step-$$s > $(B)/step_$$s.log 2>&1 && echo "PASS  step-$$s" || { cat $(B)/step_$$s.log; exit 1; }; done
	@$(MAKE) -s class
	@$(MAKE) -s class TEST=corner CLOSED=1
	@$(MAKE) -s plain
	@$(MAKE) -s plain SIM=iverilog
	@$(MAKE) -s hunt
	@$(MAKE) -s solutions
	@echo "CHECK PASS：oop"
