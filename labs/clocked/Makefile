# 时钟、寄存器与非阻塞赋值。目标的含义见 ../common.mk 开头，常用的有：
#   make sim-counter   仿真                make sim-counter DUT=counter_next.sv   同一个测试台，换两段式写法
#   make lint-shift2   静态检查            make synth-shift2   综合               make sch-counter   画原理图
#   make clocks-ticker 数一数设计里有几个时钟
#   make order         两句赋值的八种写法，两个仿真器加一次综合，排成一张表
#   make race          在上升沿改输入的测试台，两个仿真器数出来不一样
#   make norst         没有复位的计数器在仿真里的样子
#   make catch         bugs/ 里每一份写错的设计都交给测试台，看是不是都被抓住
#   make ex-edges      检查练习 ex/edges.sv（练习有 edges bcd lfsr8 dice breathe swatch）
DESIGNS = dff counter shift2 modn updown stopwatch ticker pwm shiftreg rings stage button
DEMOS   = noclock resets rev
EX      = edges bcd lfsr8 dice breathe swatch
DEPS_stopwatch  = modn.sv
DEPS_ex_breathe = pwm.sv
DEPS_ex_swatch  = modn.sv
include ../common.mk

check: next catch

# 计数器的两段式写法也要通过同样的仿真和静态检查
next: | $(B)
	@$(MAKE) -s sim-counter lint-counter DUT=counter_next.sv > $(B)/next.log 2>&1 && echo "PASS  counter_next" || (cat $(B)/next.log; false)

order: | $(B)
	@$(PY) order.py

# Icarus 和 Verilator 各跑一遍；第二组加 +neg，改成在下降沿改输入
race: | $(B)
	$(call iv,$(IVFLAGS) -s tb_race -o $(B)/tb_race.vvp counter.sv tb_race.sv)
	@$(VERILATOR) --binary --timing -Wno-fatal -Wno-DECLFILENAME --top-module tb_race -Mdir $(B)/v_race -o sim counter.sv tb_race.sv > $(B)/v_race.log 2>&1 || (cat $(B)/v_race.log; false)
	@echo "在上升沿改 en"
	@$(VVP) -n $(B)/tb_race.vvp | sed -n 's/^  en/  Icarus     en/p'
	@$(B)/v_race/sim | sed -n 's/^  en/  Verilator  en/p'
	@echo "在下降沿改 en"
	@$(VVP) -n $(B)/tb_race.vvp +neg | sed -n 's/^  en/  Icarus     en/p'
	@$(B)/v_race/sim +neg | sed -n 's/^  en/  Verilator  en/p'

norst: | $(B)
	$(call iv,$(IVFLAGS) -s tb_norst -o $(B)/tb_norst.vvp bugs/counter_norst.sv tb_norst.sv)
	$(VVP) -n $(B)/tb_norst.vvp

# 只有初值、没有复位的计数器：先仿真代码；再综合到 iCE40，配上 Yosys 自带的 iCE40 单元模型，仿真综合出来的网表
init: | $(B)
	@$(IVERILOG) $(IVFLAGS) -s tb_init -o $(B)/init_rtl.vvp bugs/counter_init.sv tb_init.sv
	@$(YOSYS) -q -p "read_verilog -sv bugs/counter_init.sv; synth_ice40 -top counter; write_verilog -noattr $(B)/init_ice40.v"
	@cells="$$(dirname "$$(command -v $(YOSYS))")/../share/yosys/ice40/cells_sim.v"; \
	    $(IVERILOG) -g2012 -DNO_ICE40_DEFAULT_ASSIGNMENTS -s tb_init -o $(B)/init_ice40.vvp $(B)/init_ice40.v tb_init.sv "$$cells"
	@echo "代码：       $$($(VVP) -n $(B)/init_rtl.vvp)"
	@echo "iCE40 网表： $$($(VVP) -n $(B)/init_ice40.vvp)"

# 设计名/写错的版本。clkdiv 不在其中：它的毛病仿真看不出来，要用 make clocks-ticker 看
BUGS = dff/dff_latch counter/counter_priority counter/counter_norst shift2/shift2_blocking modn/modn_noen modn/modn_offby1 \
       updown/updown_wrap pwm/pwm_le shiftreg/shiftreg_lsb rings/rings_zero stage/stage_rstdata button/button_total
catch: | $(B)
	@for b in $(BUGS); do \
	    d=$${b%/*}; f=bugs/$${b#*/}.sv; \
	    if $(MAKE) -s sim-$$d DUT=$$f > $(B)/catch.log 2>&1; then echo "FAIL  $$f 没有被 tb_$$d 抓住"; exit 1; fi; \
	    grep -q "^FAIL" $(B)/catch.log || { cat $(B)/catch.log; echo "FAIL  $$f 不是被测试台判错的（编译没过？）"; exit 1; }; \
	    echo "抓住 $$f"; grep -m1 "^FAIL" $(B)/catch.log | sed 's/^FAIL/     /'; \
	done
