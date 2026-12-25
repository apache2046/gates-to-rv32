# 比较、移位与 ALU。目标的含义见 ../common.mk 开头，这一章常用的有：
#   make sim-cmp  sim-lt_ways  sim-shifter  sim-alu  sim-add64    仿真；后面加 DUT=bugs/xxx.sv 换一份写错的设计
#   make bugtable                 七份写错的 ALU，边界值、随机数、lint 各抓到几份
#   make copy                     参考模型抄自设计的那份测试台（同样可以加 DUT=）
#   make area-shifter  area-alu  area-sel8  area-eq32             同一件事的几种写法，各有多大、多深
#   make area-parts  area-plus    ALU 的面积花在哪一部分；再加几种运算要多花多少
#   make ex-cmp8                  检查练习 ex/cmp8.sv；其余练习：abs8 clz32 shift4 vectors alu1
#   make check                    全部设计、全部写法、全部参考答案；并确认 bugs/ 里每一份都会被抓住
DESIGNS       = cmp lt_ways shifter alu add64 sel8 alu_plus
EX            = cmp8 abs8 clz32 shift4 vectors alu1
DEPS_alu      = alu_pkg.sv
DEPS_add64    = alu_pkg.sv alu.sv
DEPS_alu_plus = alu_pkg.sv
include ../common.mk

bugtable: | $(B)
	@$(PY) bugtable.py $(B)

copy: | $(B)
	$(call iv,$(IVFLAGS) -s tb_alu_copy -o $(B)/tb_alu_copy.vvp alu_pkg.sv $(or $(DUT),alu.sv) tb_alu_copy.sv)
	$(call vv,$(B)/tb_alu_copy.vvp)
area-shifter:
	@$(PY) area.py shifter:shifter.sv shifter:alt/shifter_ops.sv shifter:alt/shifter_two.sv shifter:alt/shifter_funnel.sv
area-alu:
	@$(PY) area.py alu:alu_pkg.sv,alt/alu_flat.sv alu:alu_pkg.sv,alu.sv alu:alu_pkg.sv,shifter.sv,alt/alu_oneshift.sv
area-sel8:
	@$(PY) area.py sel8_code:sel8.sv sel8_hot:sel8.sv
area-eq32:
	@$(PY) area.py eq32_sub:eq32.sv eq32_xor:eq32.sv
area-clz32:
	@$(PY) area.py clz32:sol/clz32.sv clz32:sol/clz32_half.sv
area-shift4:
	@$(PY) area.py shifter:shifter.sv shift4:sol/shift4.sv
area-alu1:
	@$(PY) area.py alu1:ex/alu1.sv alu1:sol/alu1.sv
area-parts:
	@$(PY) area.py $(if $(JSON),--json) --parts alu:alu_pkg.sv,alt/alu_parts.sv
OFF := INVLOGIC=0,MINMAX=0,CLZ=0,CPOP=0,ROTATE=0
area-plus:
	@$(PY) area.py $(if $(JSON),--json) $(foreach p,NONE INVLOGIC MINMAX CLZ CPOP ROTATE,alu_plus:alu_pkg.sv,alu_plus.sv:$(subst $(p)=0,$(p)=1,$(OFF)))

# 同一个电路的另外几种写法，也都要通过同一份测试台
ALTS = sim-shifter@alt/shifter_ops.sv sim-shifter@alt/shifter_two.sv sim-shifter@alt/shifter_funnel.sv \
       sim-alu@alt/alu_flat.sv sim-alu@alt/alu_parts.sv
.PHONY: alts caught
alts: | $(B)
	@for t in $(ALTS); do $(MAKE) -s $${t%@*} DUT=$${t#*@} > $(B)/alt.log 2>&1 && echo "PASS  $${t#*@}" || { cat $(B)/alt.log; exit 1; }; done
	@$(MAKE) -s sim-alu DUT="shifter.sv alt/alu_oneshift.sv" > $(B)/alt.log 2>&1 && echo "PASS  alt/alu_oneshift.sv" || { cat $(B)/alt.log; exit 1; }
	@$(MAKE) -s clz32-half > $(B)/alt.log 2>&1 && echo "PASS  sol/clz32_half.sv" || { cat $(B)/alt.log; exit 1; }
clz32-half: | $(B)
	$(call iv,$(IVFLAGS) -s tb_clz32 -o $(B)/clz32_half.vvp sol/clz32_half.sv ex/tb_clz32.sv)
	$(call vv,$(B)/clz32_half.vvp)
check: alts

# 反过来：每份写错的设计都必须让它的测试台报错。哪一份被放过，这里就停下
CAUGHT = sim-cmp@cmp_sign sim-lt_ways@lt_ways_ovf sim-shifter@shifter_fill sim-add64@add64_slt sim-sel8@sel8_order sim-alu_plus@alu_plus_clz \
         $(addprefix sim-alu@,alu_lt alu_sra alu_shamt alu_cin alu_wires alu_or alu_half)
caught: | $(B)
	@for t in $(CAUGHT); do if $(MAKE) -s $${t%@*} DUT=bugs/$${t#*@}.sv > $(B)/bug.log 2>&1; then echo "FAIL  bugs/$${t#*@}.sv 没有被抓住"; exit 1; else grep -q "^FAIL" $(B)/bug.log && echo "抓住了 bugs/$${t#*@}.sv" || { cat $(B)/bug.log; exit 1; }; fi; done
check: caught

# 三道练习除了功能，还要数用了多少硬件
ex-cmp8: | $(B)
	$(call iv,$(IVFLAGS) -s tb_cmp8 -o $(B)/ex_cmp8.vvp $(EXDIR)/cmp8.sv ex/tb_cmp8.sv)
	$(call vv,$(B)/ex_cmp8.vvp)
	@$(PY) limit.py cmp8 $(EXDIR)/cmp8.sv SB_CARRY 9 进位单元
ex-shift4: | $(B)
	$(call iv,$(IVFLAGS) -s tb_shift4 -o $(B)/ex_shift4.vvp $(EXDIR)/shift4.sv ex/tb_shift4.sv)
	$(call vv,$(B)/ex_shift4.vvp)
	@$(PY) limit.py shift4 $(EXDIR)/shift4.sv SB_LUT4 350 查找表
ex-alu1: | $(B)
	$(call iv,$(IVFLAGS) -s tb_alu1 -o $(B)/ex_alu1.vvp $(EXDIR)/alu1.sv ex/tb_alu1.sv)
	$(call vv,$(B)/ex_alu1.vvp)
	@$(PY) limit.py alu1 $(EXDIR)/alu1.sv SB_CARRY 34 进位单元

# 练习 vectors：你交的是一组测试向量，由脚本拿它去测一份正确的和七份写错的 ALU
ex-vectors: | $(B)
	@$(PY) judge_vectors.py $(EXDIR)/vectors.sv $(B)
