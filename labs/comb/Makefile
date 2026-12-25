# 选择与译码（组合逻辑）。sim- lint- synth- sch- depth- 这些目标的含义见 ../common.mk 开头，常用的有：
#   make sim-mux4 DUT=alt/mux4_if.sv    换一种写法，配同一个测试台
#   make styles-mux4                    四选一的四种写法，依次配同一个测试台
#   make gate-mux2                      先综合成网表，再拿网表去配同一个测试台
#   make ops-max4                       不拆成门，只数一数有几个比较器、几个选择器
#   make cmp-mux4                       几种写法各综合一遍，排成一张表（还有 cmp-muxn、cmp-ohmux、cmp-bcdinc、cmp-popcount）
#   make wild / make xsel / make t0     casez 与 casex；选择信号是 x 时会怎样；always @* 与 always_comb 在 0 时刻的差别
#   make promise / make vpromise        故意违反 unique 的约定，看 Icarus / Verilator 说什么（HOT=none 换成全 0）
#   make gate-promise                   同样违约，但仿真的是综合出来的网表
#   make loop-wave / make loop-run      组合环：带 1 ns 延迟的波形；没有延迟时 Verilator 怎样收场
#   make ex-hex7seg                     检查练习 ex/hex7seg.sv
DESIGNS = mux2 nand2 opsel mux4 fan dec3to8 decoder prienc8 ohmux popcount max4
EX      = hex7seg nolatch byteen gray onehot prienc
include ../common.mk

# 综合出来的网表，配同一个测试台再仿真一次
gate-%: | $(B)
	$(YOSYS) -q -p "read_verilog -sv $(src); synth -top $* -flatten; write_verilog -noattr $(B)/$*_gate.v"
	$(call iv,-g2012 -s tb_$* -o $(B)/tb_$*_gate.vvp $(B)/$*_gate.v tb_$*.sv)
	$(VVP) -n $(B)/tb_$*_gate.vvp

# 四选一的四种写法，依次配同一个测试台
styles-mux4: | $(B)
	@for f in mux4.sv alt/mux4_if.sv alt/mux4_tree.sv alt/mux4_idx.sv; do \
	    printf '%-18s ' $$f; $(MAKE) -s sim-mux4 DUT=$$f | grep -E "PASS|FAIL" || exit 1; done

# 不拆成门，只数代码里的运算符变成了几个单元
ops-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); hierarchy -top $*; proc; opt; tee -q -o $(B)/$*.ops stat"
	@grep -E "^ +[0-9]+ +\\$$" $(B)/$*.ops

cmp-%: | $(B)
	@$(PY) measure.py $*

wild xsel t0: | $(B)
	$(call iv,-g2012 -s tb_$@ -o $(B)/tb_$@.vvp tb_$@.sv)
	$(VVP) -n $(B)/tb_$@.vvp

promise: | $(B)
	$(call iv,-g2012 -s tb_promise -o $(B)/tb_promise.vvp alt/ohmux_uniq.sv tb_promise.sv)
	$(VVP) -n $(B)/tb_promise.vvp $(if $(HOT),+$(HOT))
gate-promise: | $(B)
	$(YOSYS) -q -p "read_verilog -sv alt/ohmux_uniq.sv; synth -top ohmux -flatten; write_verilog -noattr $(B)/promise_gate.v"
	$(call iv,-g2012 -s tb_promise -o $(B)/tb_promise_gate.vvp $(B)/promise_gate.v tb_promise.sv)
	$(VVP) -n $(B)/tb_promise_gate.vvp
vpromise: | $(B)
	$(VERILATOR) --binary --timing --assert -Wno-fatal --quiet --top-module tb_promise -Mdir $(B)/v_promise -o sim alt/ohmux_uniq.sv tb_promise.sv > $(B)/v_promise.log 2>&1
	$(B)/v_promise/sim $(if $(HOT),+$(HOT))

loop-wave: | $(B)
	$(call iv,-g2012 -DDELAY -s tb_loop -o $(B)/tb_loop.vvp bugs/loop.sv tb_loop.sv)
	$(VVP) -n $(B)/tb_loop.vvp
loop-run: | $(B)
	$(VERILATOR) --binary --timing -Wno-fatal --quiet --top-module tb_loop -Mdir $(B)/v_loop -o sim bugs/loop.sv tb_loop.sv > $(B)/v_loop.log 2>&1
	$(B)/v_loop/sim

# 七段译码表（网页里数码管部件的数据来源，用的是参考答案）
seg7table: | $(B)
	$(call iv,$(IVFLAGS) -s tb_seg7table -o $(B)/tb_seg7table.vvp sol/hex7seg.sv tb_seg7table.sv)
	$(VVP) -n $(B)/tb_seg7table.vvp

# 练习 nolatch：功能对还不够，综合出来一个锁存器都不许有
ex-nolatch: | $(B)
	$(call iv,$(IVFLAGS) -s tb_nolatch -o $(B)/ex_nolatch.vvp $(EXDIR)/nolatch.sv ex/tb_nolatch.sv)
	$(VVP) -n $(B)/ex_nolatch.vvp
	@$(YOSYS) -q -p "read_verilog -sv $(EXDIR)/nolatch.sv; synth -top nolatch; select -assert-none t:*DLATCH*" || (echo "FAIL  nolatch：综合出来还有锁存器"; exit 1)
	@echo "PASS  nolatch：没有锁存器"
