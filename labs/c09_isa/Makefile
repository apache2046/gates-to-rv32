# 第 9 章 · RV32I：汇编器 rvasm 与指令集模拟器 rvsim
#   make asm-sum      汇编 sum.s，打印“地址 机器码 源代码”对照表，生成 build/sum.hex
#   make run-sum      汇编后在模拟器里运行
#   make trace-sum    运行并打印每一条指令做了什么
#   make check        本目录的示例程序全部运行一遍并核对结果
ROOT   := $(abspath ../..)
PY     ?= python3 -B
RVASM  := $(PY) $(ROOT)/tools/rvasm.py
RVSIM  := $(PY) $(ROOT)/tools/rvsim.py
B      := build

# 每个程序结束时应当满足的条件（rvsim --expect）
EXPECT_sum    = a0=55
EXPECT_fib    = a0=144
EXPECT_li     = a0=5,a1=0x12345000,a2=0xdeadbeef,a3=0xffffffff
EXPECT_bytes  = a0=0xffffff80,a1=0x80,a2=0xffff8000,a3=0x12345678,a4=0x78
EXPECT_call   = a0=40
EXPECT_hello  = a0=0
EXPECT_max    = a0=93
EXPECT_strlen = a0=12

PROGRAMS  = sum fib li bytes call hello
EXERCISES = max strlen

$(B):
	@mkdir -p $(B)

# 源文件：默认是 foo.s，可用 SRC=solutions/foo.s 换成另一份
src = $(if $(SRC),$(SRC),$*.s)

$(B)/%.hex: FORCE | $(B)
	@$(RVASM) $(src) -o $@

asm-%: | $(B)
	$(RVASM) $(src) -o $(B)/$*.hex --listing

run-%: $(B)/%.hex
	$(RVSIM) $(B)/$*.hex --expect $(EXPECT_$*)

trace-%: $(B)/%.hex
	$(RVSIM) $(B)/$*.hex --trace

regs-%: $(B)/%.hex
	$(RVSIM) $(B)/$*.hex --regs

check: $(addprefix run-,$(PROGRAMS))
	@echo "CHECK PASS：$(PROGRAMS)"

solutions:
	@for e in $(EXERCISES); do $(MAKE) -s run-$$e SRC=solutions/$$e.s || exit 1; done

clean:
	rm -rf $(B)

.PHONY: FORCE check solutions clean
.SECONDARY:
FORCE:
