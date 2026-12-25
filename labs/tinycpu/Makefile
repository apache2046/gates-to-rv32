# 第一颗处理器。sim- / lint- / synth- / fmax- / ex- 等目标的含义见 ../common.mk 开头，这个目录另外有：
#   make asm-sum          把 prog/sum.asm 翻译成机器码，打印对照表
#   make run-sum          在处理器上运行它，每执行一条打印一行；MAX=5 只看前 5 个周期
#   make paper-sum        不用处理器，由 tinyemu.py 照着指令表做一遍，打印纸上那张表
#   make compare-sum      处理器和 tinyemu.py 逐条对照
#                         以上几个都可以加 SRC=bugs/sum_order.asm 换一份程序，加 DUT=bugs/set_signext.sv 换一颗处理器
#   make step1 … step4    处理器一步一步长大：每一步运行一段小程序，再用已经点亮的指令做随机测试
#   make sim-tinycpu      500 段随机程序，处理器和指令表逐条比较
#   make bugs             bugs/ 和 hunt/ 里每一颗写错的处理器都要被抓住
DESIGNS = tinycpu sum_fixed
EX      = decode mul replay sub hunt twostep
DEPS_tiny_top = tinycpu.sv
include ../common.mk

CPU = $(or $(DUT),tinycpu.sv)
ASM = $(or $(SRC),prog/$*.asm)

asm-%: | $(B)
	$(PY) tinyasm.py $(ASM) $(B)/$*.hex

run-%: | $(B)
	@$(PY) tinyasm.py $(ASM) $(B)/$*.hex > $(B)/$*.lst
	$(call iv,$(IVFLAGS) -s tb_run -o $(B)/tb_run.vvp $(CPU) tb_run.sv)
	$(VVP) -n $(B)/tb_run.vvp +prog=$(B)/$*.hex $(if $(MAX),+max=$(MAX)) $(PLUS)

paper-%: | $(B)
	@$(PY) tinyasm.py $(ASM) $(B)/$*.hex > $(B)/$*.lst
	$(PY) tinyemu.py $(B)/$*.hex

compare-%: | $(B)
	@rm -f $(B)/$*.hex $(B)/$*.trace
	@$(MAKE) -s run-$* PLUS=+trace=$(B)/$*.trace > $(B)/$*.log 2>&1 || true
	$(PY) tinyemu.py $(B)/$*.hex $(B)/$*.trace

# ── 一步一步长大 ──  LIT_n：第 n 步已经点亮了几条指令；MAX_n：小程序有几条
step1: | $(B)
	@$(PY) tinyasm.py prog/sum.asm $(B)/sum.hex > $(B)/sum.lst
	$(call iv,$(IVFLAGS) -s tb_step1 -o $(B)/tb_step1.vvp steps/step1.sv tb_step1.sv)
	$(VVP) -n $(B)/tb_step1.vvp

LIT_2 = 1
LIT_3 = 2
LIT_4 = 3
MAX_2 = 4
MAX_3 = 5
MAX_4 = 5
step2 step3 step4: step%: | $(B)
	@$(PY) tinyasm.py prog/step$*.asm $(B)/step$*.hex > $(B)/step$*.lst
	$(call iv,$(IVFLAGS) -s tb_run -o $(B)/run_step$*.vvp steps/step$*.sv tb_run.sv)
	$(VVP) -n $(B)/run_step$*.vvp +prog=$(B)/step$*.hex +max=$(MAX_$*)
	$(call iv,$(IVFLAGS) -s tb_tinycpu -o $(B)/tb_step$*.vvp steps/step$*.sv tb_tinycpu.sv)
	$(VVP) -n $(B)/tb_step$*.vvp +lit=$(LIT_$*)

# tiny_top 的 ROM 里装的是 build/sum.hex，综合之前要先有它
synth-tiny_top fmax-tiny_top depth-tiny_top lint-tiny_top ex-twostep: $(B)/sum.hex
$(B)/sum.hex: prog/sum.asm tinyasm.py isa.txt | $(B)
	@$(PY) tinyasm.py prog/sum.asm $@ > $(B)/sum.lst

# ── 练习 ──
$(addprefix ex-,$(EX)): ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

# ── make check 除了通常的几项，还要：四步都通过，每段程序都和标准答案一致，写错的处理器一颗也不放行 ──
PROGRAMS = sum sum3 pow2 fib three mul_line mul_loop step2 step3 step4
BUGS     = $(sort $(wildcard bugs/*.sv hunt/*.sv))
.PHONY: programs bugs
check: step1 step2 step3 step4 programs lint-tiny_top bugs

programs: | $(B)
	@for p in $(filter-out step%,$(PROGRAMS)); do $(MAKE) -s compare-$$p || exit 1; done

bugs: | $(B)
	@for f in $(BUGS); do \
	  if $(MAKE) -s sim-tinycpu DUT=$$f > $(B)/bug.log 2>&1 || ! grep -q "对不上" $(B)/bug.log; \
	  then cat $(B)/bug.log; echo "FAIL  随机测试没有抓住 $$f"; exit 1; \
	  else echo "PASS  随机测试抓住了 $$f"; fi; done
