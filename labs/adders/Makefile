# 加法器一家。sim- lint- synth- sch- depth- 这些目标的含义见 ../common.mk 开头，常用的有：
#   make sim-koggestone               每一种加法器都用同一个测试台 tb_adder.sv
#   make sim-cla PLUS=+uniform        只用随机数，看看会漏掉什么
#   make prove-koggestone N=64        证明它和 a + b + cin 完全等价；make prove 把每一种都证一遍
#   make levels-csel N=32             照字面翻译成门，几级、几个门；make opt-csel 先让 Yosys 化简一遍再数
#   make carrywave                    每个全加器延迟 1 ns，看进位怎样走
#   make chains                       一万对随机数，各要等几级
#   make assoc                        合并运算满足结合律吗
#   make trees                        三种前缀树的层数、节点、扇出、连线
#   make score-levels                 八种加法器排成一张表；还有 score-sky130 score-default score-ice40 score-plusmap
#                                     score-nobuf score-special score-settle score-chains，各量什么见 measure.py 开头
#   make ex-addsub                    检查练习 ex/addsub.sv
ADDERS  = ripple cskip csel cla sklansky koggestone plus
DESIGNS = halfadd fulladd $(ADDERS) cla16 csa sub8
EX      = fulladd2ha addsub csel16 add3 brentkung

# 前缀树每一层用数组的一行存放。Yosys 会提醒“数组换成了一根根的线”，这正是想要的，不必每次都报
YOSYS   = yosys -w "Replacing memory"
include ../common.mk

DEPS_ripple = fulladd.sv
DEPS_cskip  = fulladd.sv ripple.sv
DEPS_csel   = fulladd.sv ripple.sv
DEPS_cla    = lcu4.sv
DEPS_cla16  = lcu4.sv
N ?= 64

# ── 八种加法器共用一个测试台 ──
$(addprefix sim-,$(ADDERS) brentkung): sim-%: | $(B)
	$(call iv,$(IVFLAGS) -DADDER=$* -s tb_adder -o $(B)/tb_$*.vvp $(DEPS_$*) $(src) tb_adder.sv)
	$(call vv,$(B)/tb_$*.vvp $(PLUS))
sim-cla16: sim-%: | $(B)
	$(call iv,$(IVFLAGS) -DADDER=$* -DFIX=16 -s tb_adder -o $(B)/tb_$*.vvp $(DEPS_$*) $(src) tb_adder.sv)
	$(call vv,$(B)/tb_$*.vvp $(PLUS))

# ── 等价证明：两边各化成与非图，交给 ABC 的 cec 比较。做法在讲形式验证的那一章说明 ──
prove-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv plus.sv; chparam -set N $(N) plus; synth -top plus -flatten; aigmap; opt_clean -purge; write_aiger -symbols $(B)/want.aig"
	@$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); chparam -set N $(N) $*; synth -top $* -flatten; aigmap; opt_clean -purge; write_aiger -symbols $(B)/$*.aig"
	@yosys-abc -q "cec $(B)/$*.aig $(B)/want.aig" > $(B)/$*.cec; grep -E "^Networks|^INPUT" $(B)/$*.cec | sed 's/  Time.*//'; grep -q "^Networks are equivalent" $(B)/$*.cec
prove:
	@for a in $(ADDERS); do printf '%-11s ' $$a; $(MAKE) -s prove-$$a || exit 1; done
	@printf '%-11s ' brentkung; $(MAKE) -s prove-brentkung DUT=sol/brentkung.sv

# ── 量 ──
levels-%: | $(B)
	@$(PY) measure.py one $* $(N) $(DUT)
opt-%: | $(B)
	@$(PY) measure.py opt $* $(N) $(DUT)
score-%: | $(B)
	@$(PY) measure.py $*
trees: | $(B)
	@$(PY) trees.py

# ── 看 ──
carrywave: | $(B)
	$(call iv,$(IVFLAGS) -s tb_carrywave -o $(B)/tb_carrywave.vvp alt/fulladd_1ns.sv ripple.sv tb_carrywave.sv)
	$(VVP) -n $(B)/tb_carrywave.vvp
chains: | $(B)
	$(call iv,$(IVFLAGS) -s tb_settle -o $(B)/tb_settle.vvp alt/fulladd_1ns.sv ripple.sv tb_settle.sv)
	$(VVP) -n $(B)/tb_settle.vvp +hist
assoc: | $(B)
	$(call iv,$(IVFLAGS) -s tb_assoc -o $(B)/tb_assoc.vvp tb_assoc.sv)
	$(VVP) -n $(B)/tb_assoc.vvp

# ── 练习里除了功能还要查结构的几道 ──
DEPS_ex_fulladd2ha = halfadd.sv
DEPS_ex_add3       = csa.sv
ex-fulladd2ha: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/ex_$*.vvp $(DEPS_ex_$*) $(EXDIR)/$*.sv ex/tb_$*.sv)
	$(VVP) -n $(B)/ex_$*.vvp
	@$(YOSYS) -q -p "read_verilog -sv halfadd.sv $(EXDIR)/$*.sv; hierarchy -top $*; select -assert-count 2 $*/t:halfadd" || (echo "FAIL  $*：没有恰好用两个 halfadd"; exit 1)
	@$(YOSYS) -q -p "read_verilog -sv halfadd.sv $(EXDIR)/$*.sv; hierarchy -top $*; proc; opt_clean; select -assert-count 1 $*/c:* $*/t:halfadd %d" > $(B)/ex_$*.log 2>&1 || (echo "FAIL  $*：除了两个 halfadd，只许再用一个门"; exit 1)
	@echo "PASS  $*：恰好用了两个 halfadd，外加一个门"
ex-addsub: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/ex_$*.vvp $(EXDIR)/$*.sv ex/tb_$*.sv)
	$(call vv,$(B)/ex_$*.vvp)
	@$(PY) ../alu/limit.py $* $(EXDIR)/$*.sv SB_CARRY 12 进位单元
ex-add3: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/ex_$*.vvp $(DEPS_ex_$*) $(EXDIR)/$*.sv ex/tb_$*.sv)
	$(VVP) -n $(B)/ex_$*.vvp
	@$(YOSYS) -q -p "read_verilog -sv csa.sv $(EXDIR)/$*.sv; hierarchy -top $*; proc; flatten; select -assert-count 1 t:\$$add" || (echo "FAIL  $*：用了不止一个加法器"; exit 1)
	@echo "PASS  $*：只用了一个加法器"
ex-csel16: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -DADDER=$* -DFIX=16 -s tb_adder -o $(B)/ex_$*.vvp fulladd.sv ripple.sv $(EXDIR)/$*.sv tb_adder.sv)
	$(VVP) -n $(B)/ex_$*.vvp
	@$(PY) measure.py limit $* 0 $(EXDIR)/$*.sv 11 400
ex-brentkung: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -DADDER=$* -s tb_adder -o $(B)/ex_$*.vvp $(EXDIR)/$*.sv tb_adder.sv)
	$(VVP) -n $(B)/ex_$*.vvp
	@$(PY) measure.py limit $* 32 $(EXDIR)/$*.sv 20 240
