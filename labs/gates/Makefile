# 从晶体管到逻辑门。目标的含义见 ../common.mk 开头，这一章用到的有：
#   make sim-nand_sw    4 个晶体管搭的与非门；换成接错的版本：DUT=bugs/nand_sw_pseries.sv 或 DUT=bugs/nand_sw_nparallel.sv
#   make sim-laws       布尔代数的常用定律，每条都把 8 种输入试一遍
#   make law L='~(a & b)' R='~a | ~b'      验证你自己写的等式（只用 a、b、c 三个字母）
#   make sim-maj3       三人表决；换一种写法：DUT=alt/maj3_min.sv 或 DUT=alt/maj3_mux.sv
#   make same           三种写法各要几个门，化简之后各剩几个
#   make sim-hazard     毛刺；加了冗余项的版本：DUT=alt/hazard_cover.sv
#   make ex-demorgan    检查练习 ex/demorgan.sv（练习的名字在下面的 EX 里）
DESIGNS = nand_sw maj3 hazard
DEMOS   = laws
EX      = demorgan stairs xor_nand segb aoi21_sw
include ../common.mk

# laws 只有测试台，没有被测的设计
sim-laws: | $(B)
	$(call iv,$(IVFLAGS) -s tb_laws -o $(B)/tb_laws.vvp tb_laws.sv)
	$(VVP) -n $(B)/tb_laws.vvp

.PHONY: law same
law: | $(B)
	@$(IVERILOG) $(IVFLAGS) "-DLEFT=$(L)" "-DRIGHT=$(R)" -s tb_law -o $(B)/tb_law.vvp tb_law.sv
	@$(VVP) -n $(B)/tb_law.vvp

same: | $(B)
	@$(PY) gatecount.py maj3 maj3.sv alt/maj3_min.sv alt/maj3_mux.sv

# 这几道练习除了功能，还要看用了什么、用了多少，所以先过一遍 judge.py
ex-demorgan ex-xor_nand ex-segb ex-aoi21_sw: ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)/$*.sv
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/ex_$*.vvp $(EXDIR)/$*.sv ex/tb_$*.sv)
	$(VVP) -n $(B)/ex_$*.vvp
