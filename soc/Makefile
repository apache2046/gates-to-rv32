# soc/ —— 第 15 章：片上系统与 C 程序
#   make sw-hello             编译 sw/hello.c → build/hello.elf、hello.hex、hello.lst（反汇编）
#   make sections-hello       各个段的地址和大小；make dis-hello FN=main 反汇编一个函数
#   make iss-hello            在指令集模拟器 rvsim 上运行
#   make run-hello            在 SoC 上运行（Icarus Verilog）
#   make cosim-hello          同上，并逐条指令与模拟器对拍
#   make vrun-hello           在 SoC 上运行（Verilator）
#   make wave-blink           写波形 build/blink.vcd
#   make speed                同一个程序，比较三种运行方式的速度
#   make lint | check | clean
# 程序：hello primes blink（sw/ 下每个 .c 文件一个）。SRC=路径 换一份源文件（比如 sw/solutions/ex_hex.c）。
# SYNC=1：RAM 改成在时钟下降沿读写（第 16 章，为了能用 FPGA 的块 RAM）。
ROOT := $(abspath ..)

# 工具装在课程目录的 .tools/ 里时，把它们放到 PATH 最前面
empty :=
space := $(empty) $(empty)
LOCALBIN := $(wildcard $(ROOT)/.tools/oss-cad-suite/bin) $(wildcard $(ROOT)/.tools/node/node_modules/.bin)
ifneq ($(strip $(LOCALBIN)),)
export PATH := $(subst $(space),:,$(strip $(LOCALBIN))):$(PATH)
endif

IVERILOG  ?= iverilog
VVP       ?= vvp
VERILATOR ?= verilator
IVFLAGS   ?= -g2012 -Wall -Wno-timescale
VLFLAGS   ?= -Wall -Wno-DECLFILENAME --quiet
PY        ?= python3 -B
B         := build

# ── 交叉编译器：在 x86 / ARM 的电脑上，产生 RISC-V 的机器码 ──
CROSS   ?= riscv64-elf-
CC      := $(CROSS)gcc
OBJCOPY := $(CROSS)objcopy
OBJDUMP := $(CROSS)objdump
SIZE    := $(CROSS)size
#   -march=rv32i_zicsr -mabi=ilp32   只许用 RV32I 和 CSR 指令；int、long、指针都是 32 位
#   -ffreestanding -nostdlib         没有操作系统，也没有 C 标准库；启动代码用我们自己的
#   -lgcc                            但要编译器自带的那一小撮辅助函数（比如软件除法）
CFLAGS  := -march=rv32i_zicsr -mabi=ilp32 -Os -g -Wall -Wextra -ffreestanding -fno-builtin -Isw
LDSCRIPT ?= sw/link.ld
LDFLAGS := -nostdlib -nostartfiles -T $(LDSCRIPT) -Wl,--no-warn-rwx-segments

CPU := $(ROOT)/cpu/rtl
RTL := $(CPU)/alu_pkg.sv $(CPU)/rv_pkg.sv $(CPU)/alu.sv $(CPU)/regfile.sv $(CPU)/decoder.sv $(CPU)/lsu.sv $(CPU)/csr.sv $(CPU)/rv32_core.sv \
       rtl/ram.sv rtl/uart_tx.sv rtl/timer.sv rtl/soc.sv
PROGS := hello primes blink

.SECONDARY:
.PHONY: FORCE check lint speed clean

$(B):
	@mkdir -p $(B)

# ── 软件：.c → .elf → .bin → .hex ──
$(B)/%.elf: FORCE | $(B)
	@$(CC) $(CFLAGS) $(LDFLAGS) sw/crt0.S $(if $(SRC),$(SRC),sw/$*.c) sw/lib.c -lgcc -o $@

$(B)/%.hex: $(B)/%.elf FORCE
	@$(OBJCOPY) -O binary $< $(B)/$*.bin
	@$(PY) $(ROOT)/tools/bin2hex.py $(B)/$*.bin $@
	@$(OBJDUMP) -d -M no-aliases,numeric $< > $(B)/$*.lst

sw-%: $(B)/%.hex
	@$(SIZE) $(B)/$*.elf

# 各个段放在哪里、有多大
sections-%: $(B)/%.hex
	@$(OBJDUMP) -h $(B)/$*.elf | $(PY) $(ROOT)/tools/sections.py

# 反汇编一个函数：make dis-hello FN=main
FN ?= main
dis-%: $(B)/%.hex
	@$(OBJDUMP) -d -M no-aliases --no-show-raw-insn --disassemble=$(FN) $(B)/$*.elf | grep -E "^ +[0-9a-f]+:|>:$$"

# ── 三种运行方式 ──
iss-%: $(B)/%.hex
	@$(PY) $(ROOT)/tools/rvsim.py $< --traps --max 20000000

$(B)/tb_soc.vvp: FORCE | $(B)
	@$(IVERILOG) $(IVFLAGS) $(if $(SYNC),-Ptb_soc.RAM_SYNC=$(SYNC),) -s tb_soc -o $@ $(RTL) tb/tb_soc.sv > $(B)/iverilog.log 2>&1 || (cat $(B)/iverilog.log; false)
	@grep -v "sorry: constant selects" $(B)/iverilog.log || true

# 仿真器的输出先存到文件里，去掉 $finish 那一行再显示；仿真失败时 make 也跟着失败
SIM = $(VVP) -n $(B)/tb_soc.vvp +hex=$< $(1) $(PLUS) > $(B)/$*.raw; rc=$$?; grep -v 'finish called' $(B)/$*.raw > $(B)/$*.out; cat $(B)/$*.out; exit $$rc

run-%: $(B)/%.hex $(B)/tb_soc.vvp
	@$(call SIM,)
	@$(if $(wildcard sw/$*.expect),$(PY) $(ROOT)/tools/expect.py $(B)/$*.out sw/$*.expect,true)

cosim-%: $(B)/%.hex $(B)/tb_soc.vvp
	@$(call SIM,+trace=$(B)/$*.trace)
	@$(PY) $(ROOT)/tools/rvcheck.py $< --traps --trace $(B)/$*.trace --max 20000000

wave-%: $(B)/%.hex $(B)/tb_soc.vvp
	@$(call SIM,+vcd=$(B)/$*.vcd)

# Verilator：先把整个 SoC 翻译成 C++，和 sim/main.cpp 一起编译成一个可执行文件
VL_CPB ?= 4
$(B)/simsoc: FORCE | $(B)
	@$(VERILATOR) --cc --exe --build -j 0 -O3 $(VLFLAGS) --top-module soc -GCLKS_PER_BIT=$(VL_CPB) $(if $(SYNC),-GRAM_SYNC=$(SYNC),) -CFLAGS "-O2 -DCLKS_PER_BIT=$(VL_CPB)" \
	    --Mdir $(B)/obj_dir -o ../simsoc $(RTL) sim/main.cpp > $(B)/verilator.log 2>&1 || (cat $(B)/verilator.log; false)

vrun-%: $(B)/%.hex $(B)/simsoc
	@$(B)/simsoc +hex=$< $(PLUS)

# ── 同一个程序，三种跑法各要多久 ──
SPEED_PROG ?= primes
speed: $(B)/$(SPEED_PROG).hex $(B)/tb_soc.vvp $(B)/simsoc
	@$(PY) $(ROOT)/tools/simspeed.py $(B)/$(SPEED_PROG).hex $(B)/tb_soc.vvp $(B)/simsoc $(SPEEDFLAGS)

lint:
	$(VERILATOR) --lint-only $(VLFLAGS) --top-module soc $(RTL)

check: lint $(addprefix cosim-,$(PROGS))
	@echo "CHECK PASS：soc"

clean:
	rm -rf $(B)

FORCE:
