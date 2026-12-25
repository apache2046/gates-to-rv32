# 时钟能跑多快：时序预算与流水。目标的含义见 ../common.mk 开头，这里另外有：
#   make setup                带延迟的仿真：把周期一点一点缩短，看从哪里开始数错（加 T=6000 只跑一种，录波形）
#   make hold                 带延迟的仿真：走得太快也会错，放慢时钟救不了（加 SKEW=1500 只跑一种，录波形）
#   make fmax-NAME            放进 iCE40 HX8K，最高能跑多快。计数器写 make fmax-counter P="-set W 32"
#   make report-NAME          同一次布局布线里最慢的那条路，工具的原文
#   make parts-NAME           最慢的那条路拆成四份：t_cq、逻辑、连线、t_su
#   make goal-NAME F=100      目标 100 MHz，来不来得及；每个终点还剩多少余量
#   make seeds-NAME           换 10 颗种子各布一次，看结果散得多开
#   make sim-mac DUT=mac1.sv  乘加的三个版本 mac1.sv mac2.sv mac3.sv 用同一个测试台（max8、cnt64 也这样换）
#   make mac                  同一个 a × b + c：不切、切两段、切三段、两份并排，各量一次
#   make ways                 五种提速办法，改之前和改之后各量一次
#   make cuts                 同一个乘法切成 1 到 5 段，各量一次
#   make share                几个设计里最慢的那条路，时间各花在哪
#   make cell                 工具手里的延迟表：一个逻辑单元的每一段各要多少皮秒
#   make catch                bugs/ 里每一份写错的设计都交给测试台，看是不是都被抓住
#   make ex-slack4            检查练习（练习有 slack4 readpath valid3 cut3 addtree balance）
DESIGNS      = mulpipe mulcut acc mac_x2
EX           = slack4 readpath valid3 cut3 addtree balance
DEPS_mulpipe = mulreg.sv
DEPS_mac_x2  = mac1.sv
DEPS_max8    = max2.sv
include ../common.mk

.PHONY: setup hold mac ways cuts share cell catch variants
check: setup hold variants catch

# 计数器用上一章的那一份
%-counter: DUT := ../clocked/counter.sv

setup: | $(B)
	$(call iv,$(IVFLAGS) -s tb_setup -o $(B)/tb_setup.vvp real_ff.sv real_inc.sv tb_setup.sv)
	@$(VVP) -n $(B)/tb_setup.vvp $(if $(T),+T=$(T))

hold: | $(B)
	$(call iv,$(IVFLAGS) -s tb_hold -o $(B)/tb_hold.vvp real_ff.sv tb_hold.sv)
	@$(VVP) -n $(B)/tb_hold.vvp $(if $(SKEW),+SKEW=$(SKEW))

# 只留最慢的那条路，去掉每行开头的 Info。“Defined in”后面指到综合器自带文件的几行滤掉，指到你的代码的留着
report-%: fmax-%
	@sed -n -e '/Critical path report for clock/,/ns logic/{' -e 's/^Info: //' -e '/share\/yosys/d' -e 'p' -e '}' $(B)/$*.pnr.log

parts-%: | $(B)
	@$(PY) pnr.py $(DEPS_$*) $(src) --top $* -P "$(P)"

goal-%: | $(B)
	@$(PY) pnr.py $(DEPS_$*) $(src) --top $* -P "$(P)" --freq $(F)

seeds-%: | $(B)
	@$(PY) pnr.py $(DEPS_$*) $(src) --top $* -P "$(P)" --seeds $(or $(N),10)

mac ways cuts share: | $(B)
	@$(PY) study.py $@

# 延迟表是工具自带的一个文本文件，这里只挑出报告里见得到的几行
cell:
	@awk '/^CELL/ { c = $$2 } \
	      (c == "LocalMux" || c == "InMux") && /^IOPATH/ { print c "  " $$0 } \
	      c == "LogicCell40" && /posedge:clk +lcout|carryin +carryout|in1 +carryout|in3 +lcout|HOLD +posedge:in[0-3]/ { print c "  " $$0 }' \
	      "$$(dirname "$$(command -v $(YOSYS))")/../share/icebox/timings_hx8k.txt"

# 两道填数的练习：答案写在文本文件里
ex-slack4 ex-readpath: ex-%:
	@$(PY) ex/check_text.py $* $(EXDIR)/$*.txt

# 三道提速的练习：先仿真，功能和 latency 都对了，再布 5 颗种子，中位数要达到下面的 MHz
LEAST_cut3    = 97
LEAST_addtree = 150
LEAST_balance = 110
ex-cut3 ex-addtree ex-balance: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/ex_$*.vvp $(EXDIR)/$*.sv ex/tb_$*.sv)
	$(call vv,$(B)/ex_$*.vvp)
	@$(PY) pnr.py $(EXDIR)/$*.sv --top $* --seeds 5 --least $(LEAST_$*)

# 同一个模块名、几份实现：每一份都要通过仿真和静态检查
VARIANTS = mac/mac1 mac/mac2 mac/mac3 max8/max8_chain max8/max8_tree max8/max8_lop max8/max8_bal cnt64/cnt64
variants: | $(B)
	@for v in $(VARIANTS); do \
	    d=$${v%/*}; f=$${v#*/}.sv; \
	    $(MAKE) -s sim-$$d lint-$$d DUT=$$f > $(B)/variants.log 2>&1 || { cat $(B)/variants.log; echo "FAIL  $$f"; exit 1; }; \
	    echo "$$f"; grep "^PASS" $(B)/variants.log; \
	done
	@$(MAKE) -s sim-cnt64 lint-cnt64 DUT=cnt64_late.sv PLUS=+late
	@$(MAKE) -s lint-mulreg lint-regonly

# 设计名/写错的版本
BUGS = mac/mac3_vshort mac/mac2_cnow acc/acc_cut
catch: | $(B)
	@for b in $(BUGS); do \
	    d=$${b%/*}; f=bugs/$${b#*/}.sv; \
	    if $(MAKE) -s sim-$$d DUT=$$f > $(B)/catch.log 2>&1; then echo "FAIL  $$f 没有被 tb_$$d 抓住"; exit 1; fi; \
	    grep -q "^FAIL" $(B)/catch.log || { cat $(B)/catch.log; echo "FAIL  $$f 不是被测试台判错的（编译没过？）"; exit 1; }; \
	    echo "抓住 $$f"; grep -m1 "^FAIL" $(B)/catch.log | sed 's/^FAIL/     /'; \
	done
