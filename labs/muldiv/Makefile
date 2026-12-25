# 乘法、除法与小数。目标的含义见 ../common.mk 开头，这一章常用的有：
#   make sim-mul  sim-mul_rows  sim-mul_tree           三种乘法器，同一个测试台 tb_mul.sv
#   make sim-div  sim-div_restoring  sim-div_nonrest   三种除法器，同一个测试台 tb_div.sv
#   make sim-rvmul  sim-rvdiv                          RISC-V 的四条乘法指令、四条除法指令
#   make sim-fixmul  sim-round3  sim-c2f               定点数：乘法、三种舍入、摄氏换华氏
#   make steps  steps DIV=div_nonrest  steps X=100 Y=9  把除法的每一步打印出来看
#   make drift                                         三种舍入，误差会不会越积越多
#   make sim-fp16mul                                   fp16 乘法，和 Python 算的结果逐位比；加 FULL=1 试遍一百多万种尾数组合
#   仿真目标后面加 DUT=bugs/xxx.sv，换一份写错的设计；压缩树写错的那份用 TREE=bugs/csa_tree_carry.sv
#   make area-mul  area-div  area-size  area-div10  area-fp  dsp      各种写法有多大、多深
#   make ex-sdiv4                                      检查练习 ex/sdiv4.sv；其余练习：qmul booth div10 fp16add
#   make check                                         全部设计、全部参考答案；并确认 bugs/ 里每一份都会被抓住
MULS    = mul mul_rows mul_tree
DIVS    = div div_restoring div_nonrest
DESIGNS = $(MULS) $(DIVS) rvmul rvdiv fixmul round3 c2f fp16mul
EX      = sdiv4 qmul booth div10 fp16add
TREE          = csa_tree.sv
DEPS_mul_tree = $(TREE)
DEPS_rvdiv    = div_restoring.sv
include ../common.mk

$(addprefix sim-,$(MULS)): sim-%: | $(B)
	$(call iv,$(IVFLAGS) -DMUL=$* -s tb_mul -o $(B)/tb_$*.vvp $(DEPS_$*) $(src) tb_mul.sv)
	$(call vv,$(B)/tb_$*.vvp)

$(addprefix sim-,$(DIVS)): sim-%: | $(B)
	$(call iv,$(IVFLAGS) -DDIV=$* -s tb_div -o $(B)/tb_$*.vvp $(DEPS_$*) $(src) tb_div.sv)
	$(call vv,$(B)/tb_$*.vvp)

# 浮点：先由 Python 写出测试向量和标准答案，再仿真
sim-fp16mul: sim-%: | $(B)
	@$(PY) fpvec.py $(if $(FULL),full,mul) $(B)/fp16mul.hex
	$(call iv,$(IVFLAGS) -DFP=fp16mul -s tb_fp16 -o $(B)/tb_fp16mul.vvp $(src) tb_fp16.sv)
	$(call vv,$(B)/tb_fp16mul.vvp +vec=$(B)/fp16mul.hex)
ex-fp16add: ex-%: | $(B)
	@$(PY) fpvec.py add $(B)/fp16add.hex
	$(call iv,$(IVFLAGS) -DFP=fp16add -s tb_fp16 -o $(B)/ex_fp16add.vvp $(EXDIR)/fp16add.sv tb_fp16.sv)
	$(call vv,$(B)/ex_fp16add.vvp +vec=$(B)/fp16add.hex)

DIV ?= div_restoring
steps: | $(B)
	@$(IVERILOG) $(IVFLAGS) -DDIV=$(DIV) -s tb_steps -o $(B)/steps.vvp $(DIV).sv tb_steps.sv
	@$(VVP) -n $(B)/steps.vvp $(if $(X),+a=$(X)) $(if $(Y),+b=$(Y))
drift: | $(B)
	@$(IVERILOG) $(IVFLAGS) -s tb_drift -o $(B)/drift.vvp round3.sv tb_drift.sv
	@$(VVP) -n $(B)/drift.vvp

# 量大小用的是上一章的 area.py。加 RAW=1：不让综合器合并连在一起的加法，看代码本来的结构
AREA = $(PY) ../alu/area.py $(if $(JSON),--json) $(if $(RAW),--raw,--quick)
GATE = $(PY) ../alu/area.py $(if $(JSON),--json) --gates
area-mul:
	@$(AREA) mul_rows:mul_rows.sv:N=16 mul_tree:csa_tree.sv,mul_tree.sv:N=16 mul:mul.sv:N=16
area-booth:
	@$(AREA) mul_tree:csa_tree.sv,mul_tree.sv:N=16 booth:csa_tree.sv,sol/booth.sv:N=16
area-div:
	@$(GATE) div:div.sv:N=16 div_restoring:div_restoring.sv:N=16 div_nonrest:div_nonrest.sv:N=16
area-size:
	@$(GATE) $(foreach n,8 16 32,add:add.sv:N=$(n) mul:mul.sv:N=$(n) div:div.sv:N=$(n))
dsp:
	@$(PY) dsp.py 8 16 18 32
area-div10:
	@$(AREA) div10:alt/div10_op.sv div10:sol/div10.sv
area-sdiv4:
	@$(AREA) sdiv4:alt/sdiv4_op.sv sdiv4:sol/sdiv4.sv
area-fp:
	@$(AREA) add:add.sv:N=16 fp16add:sol/fp16add.sv mul:mul.sv:N=16 fp16mul:fp16mul.sv

# 这几道练习除了功能，还要确认没有偷用乘号、除号：综合的第一步就把它们变成 $mul、$div、$mod 单元，一数便知
NOCELL = $(YOSYS) -q -p "read_verilog -sv $(2); hierarchy -top $(1); proc; $(foreach c,$(3),select -assert-none */t:\$$$(c);)" > $(B)/nocell.log 2>&1 \
         && echo "PASS  $(1)：没有用到$(4)" || { echo "FAIL  $(1)：用到了$(4)"; exit 1; }
ex-sdiv4: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_sdiv4 -o $(B)/ex_sdiv4.vvp $(EXDIR)/sdiv4.sv ex/tb_sdiv4.sv)
	$(call vv,$(B)/ex_sdiv4.vvp)
	@$(call NOCELL,sdiv4,$(EXDIR)/sdiv4.sv,div mod divfloor,除号)
ex-booth: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_booth -o $(B)/ex_booth.vvp csa_tree.sv $(EXDIR)/booth.sv ex/tb_booth.sv)
	$(call vv,$(B)/ex_booth.vvp)
	@$(call NOCELL,booth,csa_tree.sv $(EXDIR)/booth.sv,mul,乘号)
ex-div10: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_div10 -o $(B)/ex_div10.vvp $(EXDIR)/div10.sv ex/tb_div10.sv)
	$(call vv,$(B)/ex_div10.vvp)
	@$(call NOCELL,div10,$(EXDIR)/div10.sv,div mod divfloor modfloor,除号和取余)

# 每份写错的设计都必须让它的测试台报错。哪一份被放过，这里就停下
CAUGHT = sim-mul_rows@DUT=bugs/mul_rows_cut.sv sim-mul_tree@TREE=bugs/csa_tree_carry.sv sim-rvmul@DUT=bugs/rvmul_unsigned.sv \
         sim-div_restoring@DUT=bugs/div_restoring_norestore.sv sim-rvdiv@DUT=bugs/rvdiv_zero.sv sim-rvdiv@DUT=bugs/rvdiv_rem.sv \
         sim-fixmul@DUT=bugs/fixmul_low.sv sim-round3@DUT=bugs/round3_even.sv sim-c2f@DUT=bugs/c2f_unsigned.sv \
         sim-fp16mul@DUT=bugs/fp16mul_tie.sv sim-fp16mul@DUT=bugs/fp16mul_carry.sv
.PHONY: caught demos
caught: | $(B)
	@for t in $(CAUGHT); do if $(MAKE) -s $${t%@*} $${t#*@} > $(B)/bug.log 2>&1; then echo "FAIL  $${t#*=} 没有被抓住"; exit 1; else grep -q "^FAIL" $(B)/bug.log && echo "抓住了 $${t#*=}" || { cat $(B)/bug.log; exit 1; }; fi; done
# 只打印、不属于某个设计的几个目标，也确认它们跑得通、结论没有变
demos: | $(B)
	@{ $(MAKE) -s steps && $(MAKE) -s steps DIV=div_nonrest && $(MAKE) -s drift && $(PY) magic.py 10 16 && $(PY) fpdemo.py; } > $(B)/demos.log 2>&1 \
	  && [ $$(grep -c "商 00011100 = 28，余数 4" $(B)/demos.log) = 2 ] && grep -q "19   52429    没有，全部正确" $(B)/demos.log \
	  && echo "PASS  steps、drift、magic.py、fpdemo.py" || { cat $(B)/demos.log; exit 1; }
check: caught demos
