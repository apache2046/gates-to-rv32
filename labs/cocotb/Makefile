# cocotb：用 Python 写测试台。被测电路和前两章相同：../oop/fifo.sv、../uvm/tmr.sv
#
# 小步骤（steps/）：
#   make step-hello [TEST=wrong]     最小的测试；TEST=wrong 看失败时的样子，TEST=unknown 读到 x 会怎样；LOG=1 看完整的日志
#   make step-when                   时钟沿上读到旧值还是新值
#   make step-tasks                  后台任务、Queue、超时
# 上面和下面的测试都可以加 WAVE=1：波形记在 build/ 里，用 gtkwave 打开
# 完整的测试台（bench/）：
#   make fifo                        三个测试。可以加 TEST=corner_test N=5000 SEED=3 SIM=verilator DUT=fifo_lap DEPTH=4
#   make tmr                         六个测试：寄存器表 + 参考模型。可以加 TEST=race_test DUT=tmr_lost NOSB=1
#   make axis                        用现成的 AXI-Stream 模型测同一个 FIFO（先运行一次 python3 tools/setup.py --cocotb）
#   make hunt / make hunt-tmr        六个有错的 FIFO、五个有错的倒计时器，逐个试一遍
# 比较（compare/）：
#   make compare [SHOW=1]            同一个 FIFO，四种测试台加形式验证：行数、时间、覆盖率、抓错误的快慢。重量一遍要一刻钟左右，还要装好 UVM；
#                                    SHOW=1 只打印上次的结果，ONLY=loc,time,cov,bugs,formal 只重量其中几样
#   make converge                    覆盖率收敛得多快：四种激励，各十个种子（几分钟）
# 练习：
#   make ex-NAME [SOL=1]             drive model packet closing（改 ex/NAME.py）
OWN_CHECK = 1
EX    = drive model packet closing
STEPS = hello when tasks
include ../common.mk

TPY   = tabbypy3 -B
SIM  ?= icarus
SEED ?= 1
N    ?= 1000
DEPTH ?= 16
OPTS  = --sim $(SIM) --seed $(SEED) $(if $(TEST),--test $(TEST)) $(if $(LOG),--log) $(if $(WAVE),--wave)

step-%: | $(B)
	$(TPY) run.py $* $(OPTS)

fifo: | $(B)
	$(TPY) run.py test_fifo --dut $(or $(DUT),../oop/fifo.sv) --param DEPTH=$(DEPTH) --set N=$(N) $(OPTS)

tmr: | $(B)
	$(TPY) run.py test_tmr --dut $(or $(DUT),../uvm/tmr.sv) --set N=$(N) $(if $(NOSB),--set NOSB=1) $(OPTS)

axis: | $(B)
	$(TPY) run.py test_axis --dut $(or $(DUT),../oop/fifo.sv) --param DEPTH=$(DEPTH) --set N=$(N) $(OPTS)

hunt: | $(B)
	@$(TPY) hunt.py fifo --n $(N) --seed $(SEED) --sim $(SIM)

hunt-tmr: | $(B)
	@$(TPY) hunt.py tmr --n $(N) --seed $(SEED) --sim $(SIM) $(if $(NOSB),--nosb)

.PHONY: compare converge
compare: | $(B)
	$(TPY) -u compare/compare.py $(if $(SHOW),--show) $(if $(ONLY),--only $(ONLY))

converge: | $(B)
	$(TPY) -u compare/converge.py

$(addprefix ex-,$(EX)): ex-%: | $(B)
	@$(TPY) judge.py $* $(EXDIR)

check: | $(B)
	@for s in $(STEPS); do $(MAKE) -s step-$$s > $(B)/step_$$s.log 2>&1 && echo "PASS  step-$$s" || { cat $(B)/step_$$s.log; exit 1; }; done
	@$(MAKE) -s fifo SIM=verilator TEST=base_test
	@$(MAKE) -s hunt
	@$(MAKE) -s hunt-tmr
	@if [ -d $(ROOT)/.tools/cocotbext ]; then $(MAKE) -s axis; else echo "跳过 axis：没有装 cocotbext-axi"; fi
	@$(MAKE) -s solutions
	@echo "CHECK PASS：cocotb"
