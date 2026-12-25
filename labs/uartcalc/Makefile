# 项目 2：串口计算器。
#   make ex-m1 … ex-m4       四个里程碑各自的验收：回声、解析、计算、写成字符。各自的文件放在 ex/m1 … ex/m4 里
#                            只测某一份文件用 DUT=路径，例如 make ex-m1 DUT=alt/echo_direct.sv
#   make ex-uartcalc         总验收：ex/ 下面的全部 .sv 一起编译，在串口上问几千条算式，再查 lint 和大小
#   make grade-m1 …          同样的验收，并且把结果记到网页上
#   make lint-uartcalc       只做静态检查
#   make size                放进三种 FPGA，各用多少、能跑多快；每个模块各占多少
#     以上各条后面加 SOL=1，换成参考设计 sol/
#   make bug-1 … bug-6       验收六份写错的设计，练习看报告找错。写错的那个模块在 bugs/1/ … bugs/6/
#   make bugs                六份依次验收，只打印没有通过的那几条
#   make ask Q="12*34= 5/0=" 问标准答案（model.py）
#   make try Q="12*34="      问你的设计，和标准答案比，波形写到 build/try.vcd
#   make level               全速的时候，参考设计的两条 FIFO 最多各积几个
#   make nofifo              去掉 FIFO 会怎样：三种改法（alt/no_*）各跑一次 R10
#   make worst               发送方快 1%，一口气送几千个 +=，多久会出错
#   make check               参考设计通过全部验收，六份写错的都会被抓住
EX = m1 m2 m3 m4 uartcalc
include ../common.mk

PARTS  = ../fsm/uart_tx.sv ../fsmd/uart_rx.sv ../stream/fifo.sv ../fsmd/mulseq.sv ../fsmd/divseq.sv
RAND   = ../stream/rand_src.sv ../stream/hs_watch.sv
MINE   = $(wildcard $(EXDIR)/$(1)/*.sv)
ALL_SV = $(call MINE,m2) $(call MINE,m3) $(call MINE,m4) $(call MINE,uartcalc)
DESIGN = calc_pkg.sv $(PARTS) $(ALL_SV)

# 里程碑的测试台：m1 只要串口的零件，m2 – m4 各测一个模块
TB_m1 = echo
TB_m2 = parse
TB_m3 = compute
TB_m4 = print
ex-m1 ex-m2 ex-m3 ex-m4: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$(TB_$*) -o $(B)/$*.vvp calc_pkg.sv $(PARTS) $(RAND) $(or $(DUT),$(call MINE,$*)) tb/tb_$(TB_$*).sv)
	$(call vv,$(B)/$*.vvp)

ex-uartcalc: | $(B)
	@$(PY) accept.py $(ACCEPT) $(DESIGN)
	@$(VERILATOR) $(VLFLAGS) --top-module uartcalc $(DESIGN) && echo "PASS  uartcalc：静态检查没有警告（R12）"
	@$(PY) size.py --fit hx1k $(DESIGN)

lint-uartcalc:
	$(VERILATOR) $(VLFLAGS) --top-module uartcalc $(DESIGN)

size: | $(B)
	@$(PY) size.py $(DESIGN)

ask:
	@$(PY) model.py "$(Q)"
try: | $(B)
	@$(PY) accept.py --sim icarus --log build/try --ask "$(Q)" $(DESIGN)

SOLVED = calc_pkg.sv $(PARTS) $(wildcard sol/m2/*.sv sol/m3/*.sv sol/m4/*.sv sol/uartcalc/*.sv)
level: | $(B)
	@$(PY) accept.py --log build/level --top tb_level --only R10 $(SOLVED)
worst: | $(B)
	@$(PY) accept.py --log build/worst --worst 3000 $(SOLVED)

# 去掉收的、去掉发的、两条都去掉。前两种应当通过，最后一种应当出错
define NOFIFO
	@$(PY) accept.py --log build/$(1) --only R10 $(filter-out sol/uartcalc/%,$(SOLVED)) alt/$(1)/uartcalc.sv > $(B)/$(1).log 2>/dev/null || true
	@echo "$(2)"; grep "^  R10" $(B)/$(1).log
endef
nofifo: | $(B)
	$(call NOFIFO,no_rx,只去掉收的 FIFO)
	$(call NOFIFO,no_tx,只去掉发的 FIFO)
	$(call NOFIFO,no_both,两条都去掉)
	@grep -q "^PASS" $(B)/no_rx.log && grep -q "^PASS" $(B)/no_tx.log && grep -q "^FAIL" $(B)/no_both.log || { echo "FAIL  结果和预料的不一样"; exit 1; }

# bugs/N/ 里只有写错的那一个模块，其余的用参考设计里的
WRONG = $(wildcard bugs/$*/*.sv)
bug-%: | $(B)
	$(if $(WRONG),,$(error 没有第 $* 份))
	@$(PY) accept.py --log build/bug$* $(filter-out %/$(notdir $(WRONG)),$(SOLVED)) $(WRONG)

.PHONY: bugs size ask try level worst nofifo
bugs: | $(B)
	@for n in $(sort $(notdir $(wildcard bugs/*))); do \
	  if $(MAKE) -s bug-$$n > $(B)/bug_$$n.log 2>&1; then echo "FAIL  bugs/$$n 没有被抓住"; exit 1; fi; \
	  grep -q "^FAIL  uartcalc：通过了" $(B)/bug_$$n.log || { cat $(B)/bug_$$n.log; exit 1; }; \
	  echo "bug-$$n"; grep " 错 [0-9]* 条。" $(B)/bug_$$n.log; done

check: bugs nofifo
