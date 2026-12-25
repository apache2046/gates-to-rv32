# RV32I 指令集：汇编器 rvasm 和指令集模拟器 rvsim（两个 Python 脚本，都在课程的 tools/ 里）
#   make asm-sum       汇编 sum.s，打印“地址  机器码  源代码”对照表，机器码写进 build/sum.hex
#   make run-sum       汇编，在模拟器里运行，核对结果
#   make trace-sum     汇编，运行，打印每一条指令做了什么（最多 200 条，MAX=1000 可以改）
#   make regs-sum      汇编，运行，最后打印全部 32 个寄存器
#                      都可以加 SRC=bugs/call_nora.s 换一份源文件
#   make try-max       试跑练习 ex/max.s 里的 main，打印每一条指令
#   make ex-max        检查练习 ex/max.s；加 SOL=1 改为检查参考答案 sol/max.s
#   make sim-immgen    立即数拼装电路和汇编器对照（lint-immgen、synth-immgen 见 ../common.mk）
#   make immcost       两种立即数编码各要多大的电路
#   make memcpy-cost   三种 memcpy 抄一个字节各用几条指令（需要 RISC-V GCC）
#   make density       同一段 C 程序，五种指令集各编译成多大；加 STYLE=1 看同一句话各写成什么（需要 clang 和 RISC-V GCC）
#   make check         示例程序、电路、参考答案都要通过，bugs/ 里写错的版本都要被抓住
OWN_CHECK = 1
DESIGNS   = immgen
EX        = encode max strlen sort puthex map memcpy
include ../common.mk

RVASM := $(PY) $(ROOT)/tools/rvasm.py
RVSIM := $(PY) $(ROOT)/tools/rvsim.py
MAX   ?= 200

# 每个程序停机时应当满足的条件
EXPECT_first  = a3=10
EXPECT_sum    = a0=55
EXPECT_li     = a0=5,a1=0x12345000,a2=0xdeadbeef,a3=0xffffffff
EXPECT_ifelse = a2=8
EXPECT_loop   = a1=10
EXPECT_array  = a0=14
EXPECT_struct = a0=1230
EXPECT_switch = a3=2
EXPECT_bytes  = a0=0xffffff80,a1=0x80,a2=0xffff8000,a3=0x12345678,a4=0x78
EXPECT_call   = a0=40,sp=0x1000
EXPECT_fact   = a0=6,sp=0x1000
EXPECT_bits   = a0=16,a1=0b01010000,a2=0b00001000,a3=37
EXPECT_add64  = a0=1,a1=2
EXPECT_hello  = a0=0
PROGRAMS = first sum li ifelse loop array struct switch bytes call fact bits add64 hello

asm-%: | $(B)
	$(RVASM) $(or $(SRC),$*.s) -o $(B)/$*.hex --listing

run-% trace-% regs-%: | $(B)
	@$(RVASM) $(or $(SRC),$*.s) -o $(B)/$*.hex
	$(RVSIM) $(B)/$*.hex $(if $(filter trace-%,$@),--trace --max $(MAX),--max 100000 $(if $(filter regs-%,$@),--regs,$(addprefix --expect ,$(EXPECT_$*))))

try-%: | $(B)
	@$(RVASM) $(EXDIR)/$*.s -o $(B)/try_$*.hex
	$(RVSIM) $(B)/try_$*.hex --trace --max $(MAX)

# ── 练习：由 judge.py 逐个调用你写的函数 ──
$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge.py $* $(wildcard $(EXDIR)/$*.s $(EXDIR)/$*.txt)

# ── 立即数电路 ──
sim-immgen: $(B)/immvec.txt
$(B)/immvec.txt: immvec.py $(ROOT)/tools/rvasm.py | $(B)
	@$(PY) immvec.py $@

immcost: | $(B)
	@$(PY) immcost.py $(if $(JSON),--json) immgen.sv alt/immgen_straight.sv

memcpy-cost: | $(B)
	@$(PY) memcpy_cost.py $(B)

density: | $(B)
	@$(PY) density.py $(B) $(if $(STYLE),--style) $(if $(JSON),--json)

# ── 全部检查 ──  bugs/ 里的每一份都必须露馅：练习的裁判要报错，程序的结果要不对，电路要对不上
BAD_EX = max_unsigned strlen_plus1 sort_unsigned puthex_noletter map_temps memcpy_over
.PHONY: programs caught immcost density memcpy-cost
programs: $(addprefix run-,$(PROGRAMS))
caught: | $(B)
	@for b in $(BAD_EX); do if $(PY) judge.py $${b%%_*} bugs/$$b.s > $(B)/bug.log 2>&1; then echo "FAIL  bugs/$$b.s 没有被抓住"; exit 1; else echo "抓住了 bugs/$$b.s"; fi; done
	@for b in call_nora fact_nos0; do if $(MAKE) -s run-$${b%%_*} SRC=bugs/$$b.s > $(B)/bug.log 2>&1; then echo "FAIL  bugs/$$b.s 没有被抓住"; exit 1; else echo "抓住了 bugs/$$b.s"; fi; done
	@if $(MAKE) -s sim-immgen DUT=bugs/immgen_b11.sv > $(B)/bug.log 2>&1; then echo "FAIL  bugs/immgen_b11.sv 没有被抓住"; exit 1; else echo "抓住了 bugs/immgen_b11.sv"; fi

check: programs sim-immgen lint-immgen solutions caught
	@echo "CHECK PASS：isa"
