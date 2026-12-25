# 板上调试这一章：片上逻辑分析仪。单元的测试台：make sim-logic_analyser（DUT=bugs/… 换一份写错的）
#   make run-lascope                    用它看一次定时器中断，样本从串口送出来。变成波形、和仿真器对照：make -C ../fpga/la check
#   make la-bugs                        两份写错的，测试台都要抓住
DESIGNS += logic_analyser
CHECKS  += la-bugs
.PHONY: la-bugs
la-bugs: | $(B)
	@for b in notfull edge; do if $(MAKE) -s sim-logic_analyser DUT=bugs/logic_analyser__$$b.sv > $(B)/la_$$b.log 2>&1; then echo "FAIL  logic_analyser__$${b} 没有抓住"; exit 1; elif grep -q -E "没有记完|等太久" $(B)/la_$$b.log; then echo "FAIL  logic_analyser__$${b} 只是超时，不算抓住"; exit 1; else echo "抓住  logic_analyser__$${b}，$$(sed -n "s/^FATAL.*ns，\(.*\)（MASK.*/\1/p" $(B)/la_$$b.log)"; fi; done
