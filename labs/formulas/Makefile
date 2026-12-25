# 附录“公式与数量级”里的公式：
#   make list                 列出全部公式和例子
#   make calc F=amat V="m1=2 mem=60"   换几个数再算；变量名写错会告诉你有哪些
#   make verify               每条公式用另一种办法再算一遍：模拟、穷举、数格子、解微分方程
#   make fifo [DEPTH=32]      公式算出积压 60 个的那个例子，换成真的异步 FIFO（../cdc/afifo.sv）跑 200 次
#   make check                上面两样，再确认它们抓得住错：公式改动 15% 要对不上，深度 32 要停
OWN_CHECK := 1
include ../common.mk

F ?= amat
V ?=
DEPTH ?= 64
FIFO = ../cdc/cdc_sim.sv ../cdc/sync2.sv ../cdc/gray_cnt.sv ../cdc/afifo.sv
.PHONY: list calc verify fifo check
list:
	@$(PY) formulas.py
calc:
	@$(PY) formulas.py $(F) $(V)
verify:
	@$(PY) check.py
fifo: | $(B)
	$(call iv,-g2012 -DCDC_SIM -Ptb_fifo_depth.DEPTH=$(DEPTH) -s tb_fifo_depth -o $(B)/fifo_$(DEPTH).vvp $(FIFO) tb_fifo_depth.sv)
	$(call vv,$(B)/fifo_$(DEPTH).vvp)
check: verify
	@$(PY) check.py --break > /dev/null || { echo "FAIL  有的核对抓不住错误的公式"; exit 1; }
	@echo "PASS  每条公式改动 15%，核对全部抓得住"
	@$(MAKE) -s fifo | grep -q "一共停了 0 个周期" || { echo "FAIL  深度 64 也停了"; exit 1; }
	@if $(MAKE) -s fifo DEPTH=32 | grep -q "一共停了 0 个周期"; then echo "FAIL  深度 32 居然不停"; exit 1; fi
	@echo "PASS  深度 64 一次也不停，深度 32 会停"
	@echo "CHECK PASS：formulas"
