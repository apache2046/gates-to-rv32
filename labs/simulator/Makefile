# 仿真器是怎么工作的。目标的含义见 ../common.mk 开头，这一章特有的有：
#   make step1 | step2 | loop | count     自己写的仿真器，三步各跑一个电路（loop 是停不下来的组合环）
#   make compare                          三个电路逐点对 Icarus 的波形；再把 minisim 弄坏，应当对不上
#   make run-regions                      用 Icarus 跑一个单文件的小例子（顶层叫 tb_regions）；vrun-regions 换成 Verilator
#   make sim-drive PLUS=+how=0            四种改输入的写法之一；make drive 四种都跑，两个仿真器排成一张表
#   make race                             还是那四种写法，minisim 随机换 200 种次序，看能数出几种结果
#   make hang | vrun-loop | lint-loop     组合环在 Icarus、Verilator 和静态检查里各是什么样子
#   make vcode                            Verilator 把 mux.sv 和 count.sv 变成了什么样的 C++
#   make rtl-xopt | gate-xopt             同一个测试台，先测 RTL，再测综合出来的门级网表（也有 sens）
#   make xinit                            Verilator 给没复位的寄存器换几种初值
#   make ts-good | ts-swap | ts-round     时间单位的两个陷阱
#   make stages                           四份写错的测试台，各死在哪一步
#   make partsel                          用 minisim 重演一个真实的仿真器 bug
#   make vcd-head                         看看 VCD 文件长什么样
#   make ex-order                         检查练习（练习有 order racetb tristate xhunt vcdout）
# 量速度在 speed/ 子目录里。
DESIGNS = counter
EX      = order racetb tristate xhunt vcdout
OWN_CHECK = 1
include ../common.mk

step1 step2 count: | $(B)
	$(PY) $@.py

loop: | $(B)
	$(PY) step2.py loop

compare: | $(B)
	@$(PY) compare.py ring
	@$(PY) compare.py mux
	@$(PY) compare.py count
	@echo "把 minisim 弄坏：<= 也当场写入"
	@if $(PY) compare.py count nba; then echo "FAIL  弄坏了却没有对出来"; exit 1; fi

# 单个文件的小例子：foo.sv 里的顶层叫 tb_foo
run-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/$*.vvp $*.sv)
	$(call vv,$(B)/$*.vvp $(PLUS))

vrun-%: | $(B)
	$(VERILATOR) --binary --timing -Wno-fatal --top-module tb_$* -Mdir $(B)/v_$* -o sim $*.sv > $(B)/v_$*.log 2>&1 || (cat $(B)/v_$*.log; false)
	$(B)/v_$*/sim +verilator+quiet $(PLUS)

# VCD 文件的声明部分和最初几个时刻
vcd-head: | $(B)
	@$(MAKE) -s run-count
	@sed -n '7,33p' $(B)/count.vcd

# 组合环在 Icarus 里会一直转下去，所以给它 3 秒
hang: | $(B)
	$(IVERILOG) -g2012 -s tb_loop -o $(B)/loop.vvp loop.sv
	$(PY) limit.py 3 $(VVP) -n $(B)/loop.vvp

lint-loop:
	$(VERILATOR) $(VLFLAGS) --timing --top-module tb_loop loop.sv

sim-drive: | $(B)
	$(IVERILOG) -g2012 -s tb_drive -o $(B)/tb_drive.vvp counter.sv tb_drive.sv
	$(VVP) -n $(B)/tb_drive.vvp $(PLUS)

drive race stages partsel: | $(B)
	@$(PY) $@.py

vcode: | $(B)
	@$(PY) vcode.py mux count

rtl-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/$*_rtl.vvp $*.sv tb_$*.sv)
	$(call vv,$(B)/$*_rtl.vvp)

netlist-%: | $(B)
	$(PY) gate.py $*.sv $* $(B)/$*_gate.v

gate-%: netlist-%
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/$*_gate.vvp $(B)/$*_gate.v tb_$*.sv)
	$(call vv,$(B)/$*_gate.vvp)

# 同一个模型，寄存器的初值分别取全 0、全 1、按种子随机
xinit: | $(B)
	@$(VERILATOR) --binary --timing --x-initial unique -Wno-fatal --top-module tb_xopt -Mdir $(B)/v_xopt -o sim xopt.sv tb_xopt.sv > $(B)/v_xopt.log 2>&1 || (cat $(B)/v_xopt.log; false)
	@for a in "+verilator+rand+reset+0" "+verilator+rand+reset+1" "+verilator+rand+reset+2 +verilator+seed+1" "+verilator+rand+reset+2 +verilator+seed+2" \
	          "+verilator+rand+reset+2 +verilator+seed+3" "+verilator+rand+reset+2 +verilator+seed+4"; do \
	    printf "%-46s" "$$a"; $(B)/v_xopt/sim $$a 2>&1 | grep -m1 "q ="; done

# ts_gate.sv 没有写 `timescale，结果取决于它在命令行上排在谁后面
ts-good: | $(B)
	$(IVERILOG) -g2012 -Wall -s tb_ts -o $(B)/ts.vvp ts_top.sv ts_gate.sv
	$(VVP) -n $(B)/ts.vvp
ts-swap: | $(B)
	$(IVERILOG) -g2012 -Wall -s tb_ts -o $(B)/ts.vvp ts_gate.sv ts_top.sv
	$(VVP) -n $(B)/ts.vvp
ts-round: | $(B)
	$(IVERILOG) -g2012 -DPREC=1ps -s tb_round -o $(B)/round.vvp ts_round.sv
	$(VVP) -n $(B)/round.vvp
	$(IVERILOG) -g2012 -DPREC=1ns -s tb_round -o $(B)/round.vvp ts_round.sv
	$(VVP) -n $(B)/round.vvp

ex-order: | $(B)
	@$(PY) judge_order.py $(EXDIR)/order.txt
ex-racetb: | $(B)
	@$(PY) judge_racetb.py $(EXDIR)/racetb.sv
ex-tristate: | $(B)
	@$(PY) judge_tristate.py $(EXDIR)/tristate.py
ex-xhunt: | $(B)
	@$(PY) judge_xhunt.py $(EXDIR)/xhunt.sv
ex-vcdout: | $(B)
	@$(PY) judge_vcdout.py $(EXDIR)/vcdout.py

# 该通过的要通过，该报错的要报错
check: | $(B)
	@$(MAKE) -s compare > $(B)/check.log 2>&1 && echo "PASS  minisim 和 Icarus 一致，弄坏了能对出来" || (cat $(B)/check.log; false)
	@$(MAKE) -s run-regions run-divclk run-pick run-pulse ts-good ts-round vcode > $(B)/check.log 2>&1 && echo "PASS  单文件的小例子" || (cat $(B)/check.log; false)
	@if $(MAKE) -s rtl-sens > $(B)/check.log 2>&1; then echo "FAIL  漏写敏感信号，RTL 仿真没有报错"; exit 1; fi
	@$(MAKE) -s gate-sens rtl-xopt > $(B)/check.log 2>&1 || (cat $(B)/check.log; false)
	@if $(MAKE) -s gate-xopt > $(B)/check.log 2>&1; then echo "FAIL  没复位的寄存器，门级仿真没有报错"; exit 1; fi
	@echo "PASS  sens、xopt：RTL 和门级各有一边报错"
	@$(MAKE) -s lint-counter && echo "PASS  counter 静态检查"
	@$(MAKE) -s solutions
	@echo "CHECK PASS：simulator"
