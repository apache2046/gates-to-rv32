# 写一个指令集模拟器（只要 Python），再看 C 怎样变成指令（要 RISC-V GCC：python3 tools/setup_riscv.py）
#
# 一、你的模拟器：六个小文件 ex/step1.py … ex/step6.py，一步接一步
#   make ex-step1      检查第 1 步（ex-step2 … ex-step6 同样）；加 SOL=1 改为检查参考答案 sol/
#   make steps         六步各做到哪里了
#   make my-fact       用你的模拟器运行上一章的 fact.s；加 TRACE=1 看每一条指令，加 SOL=1 用参考答案，加 MEXT=1 接上 ex/mext.py
#   make lockstep      和 rvsim 逐条对照随机程序；SWAP=bugs/step3_jalr.py 把第 3 步换成一个有错的版本
#   make official      只跑 41 个官方测试；同样可以加 SWAP=
#   make mutants       故意改错十几处，看三种检查各抓得住哪些
#   make ex-mext       挑战：乘除法；make ex-stats 指令统计；make ex-guess 从汇编猜回 C
#   make stats-fact    用 ex/stats.py 统计上一章的 fact.s（SOL=1 用参考答案）
# 二、几个模拟器比一比
#   make speed         同一个程序，各要多久（C++ 版要先 make -C ../../iss）
# 三、工具链。ARCH=rv32im、OPT=-O2 可以换指令集和优化级别，产物在 build/rv32i-O1/ 这样的目录里
#   make pre-demo      预处理之后的 c/demo.c        make asm-demo FN=sum   编译器给出的汇编（RAW=1 连伪指令一起看）
#   make obj-demo      目标文件里的机器码           make elf-demo      链接成一个程序
#   make sections-demo 各个段                       make symbols-demo  符号表
#   make mixed-idioms FN=array   C 和指令混在一起看（目标文件里要有调试信息，所以多一个 -g）
#   make dis-demo FN=main    反汇编一个函数          make run-demo      在 rvsim 上运行；make my-demo 在你的模拟器上运行
#   make opt           同一个函数，四种优化级别各要执行几条指令
#   make softmul       没有乘除法指令时，库函数要执行多少条
#   make mix           四段 C 程序里，各类指令占多少
#
#   make check         参考答案、错误版本、工具链的例子，全部检查一遍
OWN_CHECK = 1
EX = step1 step2 step3 step4 step5 step6 stats guess mext
include ../common.mk

GCCBIN := $(lastword $(sort $(wildcard $(ROOT)/.tools/xpack-riscv-none-elf-gcc-*/bin)))
ifneq ($(GCCBIN),)
export PATH := $(GCCBIN):$(PATH)
endif
CROSS ?= riscv-none-elf-
ARCH  ?= rv32i
OPT   ?= -O1
FROM   = $(if $(SOL),sol,ex)
STEPS  = step1 step2 step3 step4 step5 step6

# ── 你的模拟器 ──
$(addprefix ex-,$(STEPS)): ex-%:
	@$(PY) check.py $* --from $(FROM)
ex-stats ex-guess ex-mext: ex-%: | $(B)
	@$(PY) check_more.py $* --from $(FROM)
steps:
	@for s in $(STEPS); do $(PY) check.py $$s --from $(FROM) | tail -1; done
lockstep:
	@$(PY) lockstep.py --from $(FROM) $(if $(SWAP),--swap $(SWAP)) $(if $(COUNT),--count $(COUNT))
official:
	@$(PY) official.py --from $(FROM) $(if $(SWAP),--swap $(SWAP))
mutants:
	@$(PY) mutants.py $(if $(JSON),--json)
my-%: | $(B)
	@$(if $(wildcard ../isa/$*.s),,$(MAKE) -s $(D)/$*.hex)
	@$(PY) mysim.py $(or $(wildcard ../isa/$*.s),$(D)/$*.hex) --from $(FROM) $(if $(TRACE),--trace) $(if $(MEXT),--mext)
stats-%: | $(B)
	@$(if $(wildcard ../isa/$*.s),,$(MAKE) -s $(D)/$*.hex)
	@$(PY) show_stats.py $(or $(wildcard ../isa/$*.s),$(D)/$*.hex) --from $(FROM)
speed: | $(B)
	@$(PY) speed.py $(B) --from $(FROM) $(if $(JSON),--json)

# ── 工具链：每一步一条命令 ──  FORCE：不管文件在不在，每次都重做，这样总能看到用的是哪条命令
D       := $(B)/$(ARCH)$(OPT)
CFLAGS   = -march=$(ARCH) -mabi=ilp32 $(OPT) -ffreestanding -Wall
LDFLAGS  = -nostdlib -nostartfiles -T c/link.ld -Wl,--no-warn-rwx-segments
$(D):
	@mkdir -p $(D)
FORCE:
$(D)/%.i: c/%.c FORCE | $(D)
	$(CROSS)gcc $(CFLAGS) -E $< -o $@
$(D)/%.s: c/%.c FORCE | $(D)
	$(CROSS)gcc $(CFLAGS) -S $< -o $@
$(D)/%.o: c/%.c FORCE | $(D)
	$(CROSS)gcc $(CFLAGS) -c $< -o $@
$(D)/%.g.o: c/%.c FORCE | $(D)
	$(CROSS)gcc $(CFLAGS) -g -c $< -o $@
$(D)/%.elf: c/start.s $(D)/%.o c/link.ld
	$(CROSS)gcc -march=$(ARCH) -mabi=ilp32 $(LDFLAGS) c/start.s $(D)/$*.o -lgcc -o $@
$(D)/%.hex: $(D)/%.elf
	$(CROSS)objcopy -O binary $< $(D)/$*.bin
	@$(PY) bin2hex.py $(D)/$*.bin $@
.PRECIOUS: $(D)/%.i $(D)/%.s $(D)/%.o $(D)/%.g.o $(D)/%.elf $(D)/%.hex

pre-%: $(D)/%.i
	@tail -$(or $(N),14) $<
comma := ,
asm-%: $(D)/%.s
	@$(if $(FN),sed -n '/^$(FN):/$(comma)/\.size/p',cat) $< $(if $(RAW),,| grep -v '^[[:space:]]*\.[a-z]')
obj-%: $(D)/%.o
	@$(CROSS)objdump -dr --no-show-raw-insn $(if $(FN),--disassemble=$(FN)) $< | sed '1,/^Disassembly/d' | grep -v '^$$'
mixed-%: $(D)/%.g.o
	@$(CROSS)objdump -dS --no-show-raw-insn $(if $(FN),--disassemble=$(FN)) $< | sed '1,/^Disassembly/d' | grep -v -e '^$$' -e '<\.LM[0-9]*>:$$'
lines-%: $(D)/%.g.o
	@$(CROSS)objdump -dlr --no-show-raw-insn $<
elf-%: $(D)/%.elf ;
sections-%: $(D)/%.elf
	$(CROSS)size -A $<
symbols-%: $(D)/%.elf
	$(CROSS)nm -n $<
dis-%: $(D)/%.elf
	@$(CROSS)objdump -d $(if $(FN),--disassemble=$(FN)) $< | sed '1,/^Disassembly/d' | grep -v '^$$'
run-%: $(D)/%.hex
	$(PY) $(ROOT)/tools/rvsim.py $< --isa $(ARCH)
opt: | $(B)
	@$(PY) opt.py $(B) $(if $(JSON),--json)
softmul: | $(B)
	@$(PY) softmul.py $(B)
mix: | $(B)
	@$(PY) mix.py $(B) $(if $(JSON),--json)

# ── 全部检查 ──  bugs/ 里的每一份都要被它那一步的小检查抓住
.PHONY: steps lockstep official mutants speed opt softmul mix caught toolchain $(addprefix ex-,$(EX))
caught: | $(B)
	@for b in bugs/step*.py; do n=$${b#bugs/}; if $(PY) check.py $${n%%_*} --swap $$b > $(B)/bug.log 2>&1; then echo "FAIL  $$b 没有被抓住"; exit 1; else echo "抓住了 $$b"; fi; done
toolchain: run-demo
	@$(MAKE) -s my-demo SOL=1
	@$(MAKE) -s my-demo SOL=1 ARCH=rv32im MEXT=1
	@$(PY) um_build.py --check
	@$(MAKE) -s opt softmul mix

check: $(B) solutions caught lockstep-sol mutants toolchain
	@echo "CHECK PASS：iss"
lockstep-sol:
	@$(MAKE) -s lockstep SOL=1
