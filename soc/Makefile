# 片上系统。硬件在 rtl/，单个外设的测试台在 tb/，整个系统的仿真程序在 sim/，C 程序在 sw/。
#
# 整个系统：NAME 是 sw/apps/ 下面的一个目录
#   make run-NAME               编译程序，在 RTL 上运行（Verilator）。屏幕和键盘就是串口
#   make run-NAME LOCKSTEP=1    同时让指令集模拟器跑同一个程序，每条指令的结果逐项对照
#   make run-NAME PLUS="…"      给仿真程序的选项，例如 --stats、--keys "abc\n"；全部选项：make options
#   make run-NAME HW="…"        改硬件的参数，例如 HW="-GDC_BYTES=0 -GRAM_LATENCY=10"；有哪些参数，看 rtl/soc_top.sv 开头
#   make run-NAME CPU=multi     换一颗核：同一个系统，里面装的是多周期处理器 core_multi（程序按 RV32I 编译）
#   make run-NAME SWAP=文件     用这个文件顶替硬件里同名的那一个，文件名里两个下划线后面的部分不算：uart16550__dlab.sv 顶替 uart16550.sv
#   make wave-NAME              再跑一遍，波形写到 build/NAME.vcd；PLUS="--from 1000 --to 3000" 只要一段
#   make icarus-NAME            改用 Icarus Verilog：慢得多，但是认得 x；PLUS="+vcd=build/x.vcd" 写波形
#   make mini-NAME              换成四十行的测试台 sim/mini/main.cpp，看懂它就会自己写
#   make iss-NAME               只在指令集模拟器上运行：先看软件自己对不对，不必等硬件编译
#   make elf-NAME               只编译           make sections-NAME   每一段的地址和大小
#   make dis-NAME FN=main       反汇编一个函数    make lst-NAME        反汇编全部，写到 build/NAME.lst
#   make usage-NAME             每个函数在栈上占多少
#   make where-NAME PC=0x8000033c     这个地址是哪个函数、哪一行（异常报告里的 mepc）
#   make hex-NAME               build/NAME.hex，给 $readmemh 用（Icarus、FPGA）
#   选项：NEWLIB=1 用 C 标准库自己的 printf、malloc；OPT=-O2；MARCH=rv32im_zicsr；RAM=1M；STACK=8K
# 单个外设
#   make sim-uart16550          测试台 tb/tb_uart16550.sv；DUT=bugs/… 换一份写错的
#   make lint-uart16550         静态检查          make synth-uart16550   综合，看有多大
# 全部
#   make lint                   整个系统的静态检查          make map    核对软件、硬件两边的地址
#   make check                  全部外设、全部程序的逐条对照、练习的参考答案
#
# 往这里加东西不用改这个文件：外设、程序各有自己的目录，另外的规则在 mk/ 里放一个 名字.mk。

.DEFAULT_GOAL := help

# 有自己测试台的外设；DEPS_foo 是它用到的其他文件
DESIGNS = uart16550 clint plic gpio finisher
DEPS_uart16550 = rtl/sfifo.sv rtl/uart16_tx.sv rtl/uart16_rx.sv
# make check 要在 RTL 上逐条对照地跑一遍的程序。有 expect.txt 的，输出还要和它一字不差
APPS = hello bytereg primes blink blink_attr echo linkcheck irqtest
EX   = binary hexdump crash badlink adapter

include $(wildcard mk/*.mk)
OWN_CHECK = 1
# 程序和外设都能看波形：sw/apps/ 里有的是程序，其余的是外设。这条要写在 common.mk 前面，否则先轮到它的 wave-%
wave-%:
	@$(MAKE) -s $(if $(or $(APP),$(SRC_$*),$(wildcard sw/apps/$*/*)),vcd-$*,view-$*)
include ../labs/common.mk
.PHONY: options lint map apps units uart1 caught

# ───────────────────────── 软件 ─────────────────────────
# 交叉编译器：在这台电脑上运行，产生 RISC-V 的机器码
GCC := $(firstword $(wildcard $(ROOT)/.tools/xpack-riscv-none-elf-gcc-*/bin/riscv-none-elf-gcc))
ifneq ($(GCC),)
export PATH := $(dir $(GCC)):$(PATH)
endif
CROSS ?= $(if $(GCC),riscv-none-elf-,riscv64-unknown-elf-)
# 还没有装编译器，就说清楚要装什么
HAVECC = command -v $(CROSS)gcc > /dev/null || { echo "没有找到 RISC-V 编译器；运行 python3 tools/setup.py --riscv 安装"; exit 1; }

# 每个程序可以有自己的设置：在 sw/apps/NAME/app.mk 里写 HW_NAME = …、RAM_NAME = …、NEWLIB_NAME = 1、PLUS_NAME = …
-include $(wildcard sw/apps/*/app.mk)
MARCH  ?= $(if $(CPU),rv32i,$(or $(MARCH_$*),rv32imac_zicsr_zifencei))
OPT    ?= $(or $(OPT_$*),-Os)
RAMSZ   = $(or $(RAM),$(RAM_$*),128K)
STACK  ?= $(or $(STACK_$*),4K)
NEWLIB ?= $(NEWLIB_$*)
# 源文件：APP= 临时换一份；SRC_NAME、LIBSRC_NAME 让一个程序用自己的清单（比如小内核有自己的中断入口，不要 lib/trap.S）
SRC     = $(or $(APP),$(SRC_$*),$(wildcard sw/apps/$*/*.S sw/apps/$*/*.c))
LIBSRC  = $(or $(LIBSRC_$*),$(filter-out $(if $(filter 1,$(NEWLIB)),%/printf.c,%/syscalls.c),$(wildcard sw/lib/*.S sw/lib/*.c)))

CFLAGS  = -march=$(MARCH) -mabi=ilp32 $(OPT) -g -Wall -Wextra -ffunction-sections -fdata-sections -Isw/lib $(if $(filter 1,$(NEWLIB)),-DNEWLIB,-ffreestanding) $(DEFS) $(DEFS_$*)
LDFLAGS = -nostartfiles -T $(or $(LDSCRIPT),$(LDSCRIPT_$*),sw/lib/link.ld) -Wl,--defsym=__ram_size=$(RAMSZ) -Wl,--defsym=__stack_size=$(STACK) \
          -Wl,--gc-sections -Wl,--no-warn-rwx-segments

# 一条命令编译加链接。每次都重新做，一秒钟的事
elf-%: | $(B)
	@$(HAVECC)
	@test -n "$(SRC)" || { echo "没有这个程序：sw/apps/$*/ 里没有 .c 或 .S"; exit 1; }
	$(CROSS)gcc $(CFLAGS) $(LDFLAGS) $(LIBSRC) $(SRC) $(LIBS) $(LIBS_$*) -o $(B)/$*.elf

sections-%: elf-%
	@$(CROSS)size -A -x $(B)/$*.elf | grep -E "^section|^\.(text|rodata|data|bss)"
	@$(CROSS)size $(B)/$*.elf

# 几个要紧的名字各在什么地址
symbols-%: elf-%
	@$(CROSS)nm -n $(B)/$*.elf | grep -E " (_start|trap_entry|main|printf|__global_pointer.|__bss_start|__bss_end|__stack_top|[a-z_]+)$$"

lst-%: elf-%
	@$(CROSS)objdump -d -S $(B)/$*.elf > $(B)/$*.lst
	@echo "写到 $(B)/$*.lst"

# 每个函数在栈上占多少：编译器自己算的（-fstack-usage），只算它自己，不算它调用的函数
usage-%:
	@$(MAKE) -s elf-$* DEFS="$(DEFS) -fstack-usage"
	@cat $(B)/$*.elf-*.su | sed -E "s/^.*[/]([^/:]+):[0-9]+:[0-9]+:/\1 /" | sort -k3 -n -r | awk '{ printf "%-12s %-20s %5d 字节\n", $$1, $$2, $$3 }'

# 一个地址是哪个文件的哪一行：异常报告里的 mepc 就这样查
where-%: elf-%
	$(CROSS)addr2line -e $(B)/$*.elf -f -s $(PC)

FN ?= main
dis-%: elf-%
	@$(CROSS)objdump -d --no-show-raw-insn --disassemble=$(FN) $(B)/$*.elf | grep -E "^ *[0-9a-f]+:|>:$$"

# ───────────────────────── 在模拟器上跑、在 RTL 上跑 ─────────────────────────
EXPECT = $(wildcard sw/apps/$*/expect.txt)
RAMARG = -GRAM_BYTES=$(shell echo $$(($(subst K,*1024,$(subst M,*1048576,$(RAMSZ))))))
BUILDSIM = $(PY) sim/build.py $(if $(CPU),--cpu $(CPU)) $(addprefix --swap ,$(SWAP) $(SWAP_$*)) $(RAMARG) $(HW_$*) $(HW)
SIMOPT = $(if $(LOCKSTEP),--lockstep) $(if $(EXPECT),--expect $(EXPECT)) $(PLUS_$*) $(PLUS)

# 模拟器里只有 CLINT、PLIC、串口、关机口；GPIO 用一段“读出 0、写了不管”的地址顶替
ISSDEV = --device 0x10010000:0x1000
$(ROOT)/iss/build/iss: $(wildcard $(ROOT)/iss/*.cpp $(ROOT)/iss/*.h)
	@$(MAKE) -s -C $(ROOT)/iss all > /dev/null
iss-%: elf-% $(ROOT)/iss/build/iss
	$(ROOT)/iss/build/iss --ram $(RAMSZ) --quiet $(ISSDEV) $(ISSOPT_$*) $(ISSOPT) $(B)/$*.elf

run-%: elf-%
	@sim=`$(BUILDSIM)` && $$sim $(SIMOPT) $(B)/$*.elf

vcd-%: elf-%
	@sim=`$(BUILDSIM) --trace` && $$sim --vcd $(B)/$*.vcd $(SIMOPT) $(B)/$*.elf && echo "波形写到 $(B)/$*.vcd，用 surfer 或 gtkwave 打开"

view-%: sim-%
	@if command -v surfer > /dev/null; then surfer $(B)/$*.vcd; else gtkwave $(B)/$*.vcd; fi

# $readmemh 用的文件：每个数是一个 32 位的字，@ 后面是第几个字（减掉 0x80000000，RAM 从第 0 个字数起）
hex-%: elf-%
	$(CROSS)objcopy -O verilog --verilog-data-width=4 --change-addresses=-0x80000000 $(B)/$*.elf $(B)/$*.hex

# 同一个系统改用 Icarus Verilog：慢几百倍，但是认得 x。只支持默认参数
RTL = $(shell $(PY) sim/build.py --list $(if $(CPU),--cpu $(CPU)))
icarus-%: hex-%
	$(call iv,$(IVFLAGS) -s tb_soc -o $(B)/tb_soc_$*.vvp $(RTL) tb/tb_soc.sv)
	$(call vv,$(B)/tb_soc_$*.vvp +hex=$(B)/$*.hex $(PLUS))

# 四十行的测试台 sim/mini/main.cpp，和完整的那条 verilator 命令
mini-%: elf-%
	cd .. && $(VERILATOR) --cc --exe --build -O3 -Wno-lint -Wno-style --top-module soc_top -Mdir soc/$(B)/mini \
	    -f soc/rtl/soc.f soc/sim/mini/main.cpp -o soc_mini > soc/$(B)/mini.log 2>&1 || { tail -20 soc/$(B)/mini.log; false; }
	@$(CROSS)objcopy -O binary $(B)/$*.elf $(B)/$*.bin
	$(B)/mini/soc_mini $(B)/$*.bin

options:
	@sim=`$(PY) sim/build.py $(HW)` && $$sim --help

# ───────────────────────── 单个外设 ─────────────────────────
src = $(or $(DUT),rtl/$*.sv)

sim-%: | $(B)
	$(call iv,$(IVFLAGS) $(P) -s tb_$* -o $(B)/tb_$*.vvp $(DEPS_$*) $(src) $(TB_$*) tb/apb_master.sv tb/tb_$*.sv)
	$(call vv,$(B)/tb_$*.vvp $(PLUS))

# ───────────────────────── 练习 ─────────────────────────
# 读者改 ex/ 里的文件；SOL=1 检查 sol/ 里的参考答案。程序都在 RTL 上跑，输出和 ex/名字.txt 比较
EXPASS = && echo "PASS  练习 $(@:ex-%=%)"
EXLIB  = $(filter-out %/printf.c %/syscalls.c,$(wildcard sw/lib/*.S sw/lib/*.c))
ex-binary:
	@$(MAKE) -s run-ex_binary APP=ex/tb_binary.c LIBSRC_ex_binary="$(EXLIB) $(EXDIR)/binary/printf.c" PLUS="--max 2M --expect ex/tb_binary.txt" $(EXPASS)
ex-hexdump ex-crash: ex-%:
	@$(MAKE) -s run-ex_$* APP=$(EXDIR)/$*.c PLUS="--max 2M --expect ex/tb_$*.txt" $(EXPASS)
ex-badlink:
	@$(MAKE) -s run-linkcheck LDSCRIPT=$(EXDIR)/badlink.ld PLUS="--max 2M" $(EXPASS)
# 再加一个串口：读者直接改 rtl/soc_top.sv；SOL=1 时，sol/uart1.py 在它的一份拷贝上改四处，写到 build/uart1/ 里
ex-uart1:
	@$(if $(SOL),$(PY) sol/uart1.py)
	@$(MAKE) -s run-ex_uart1 APP=ex/tb_uart1.c SWAP="$(if $(SOL),build/uart1/soc_top.sv)" PLUS="--max 2M --expect ex/tb_uart1.txt" $(EXPASS)
# 先单独考适配器，再把它装进系统
ex-adapter: | $(B)
	$(call iv,$(IVFLAGS) -s tb_mem2mbus -o $(B)/ex_adapter.vvp $(BUSTB) $(EXDIR)/adapter/mem2mbus.sv ex/tb_mem2mbus.sv)
	$(call vv,$(B)/ex_adapter.vvp)
	@$(MAKE) -s run-hello CPU=multi SWAP=$(EXDIR)/adapter/mem2mbus.sv LOCKSTEP=1 PLUS="--max 2M" $(EXPASS)
BUSTB = rtl/mbus_pkg.sv rtl/mbus_rules.sv rtl/mbus_ram.sv bus/tb/mbus_watch.sv bus/tb/mbus_lazy.sv

# ───────────────────────── 全部 ─────────────────────────
# 静态检查两遍：什么都不装，和全部都装
ALL = -GHAS_SPI=1 -GHAS_PWM=1 -GHAS_DMA=1 -GHAS_VIDEO=1 -GHAS_ACCEL=1 -GHAS_LA=1 -GHAS_ROM=1 -GHAS_JTAG=1
lint:
	cd $(ROOT) && $(VERILATOR) $(VLFLAGS) --top-module soc_top $(HW) soc/rtl/lint.vlt -f soc/rtl/soc.f
	cd $(ROOT) && $(VERILATOR) $(VLFLAGS) --top-module soc_top $(ALL) soc/rtl/lint.vlt -f soc/rtl/soc.f

map:
	@$(PY) sw/check_map.py

units: $(addprefix sim-,$(DESIGNS)) $(addprefix lint-,$(DESIGNS))

apps: | $(B)
	@for a in $(APPS); do $(MAKE) -s run-$$a LOCKSTEP=1 PLUS="--max 200M" > $(B)/check_$$a.log 2>&1 && echo "PASS  $${a}，逐条对照" || { cat $(B)/check_$$a.log; echo "FAIL  $$a"; exit 1; }; done
	@for a in hello bytereg; do $(MAKE) -s run-$$a CPU=multi LOCKSTEP=1 PLUS="--max 1M" > $(B)/check_multi_$$a.log 2>&1 && echo "PASS  $${a}，换成多周期处理器" || { cat $(B)/check_multi_$$a.log; echo "FAIL  $$a CPU=multi"; exit 1; }; done

# 故意写错的外设，每一份都要被自己的测试台抓住；bugs/ 里的名字是 外设_错在哪
BUGS += uart16550_thre uart16550_dlab uart16550_iir uart16550_stale clint_late clint_low plic_tie plic_forget gpio_w1c gpio_lost finisher_last finisher_narrow
caught: | $(B)
	@for b in $(BUGS); do if $(MAKE) -s sim-$${b%%_*} DUT=bugs/$$b.sv > $(B)/bug_$$b.log 2>&1 || ! grep -q "FAIL" $(B)/bug_$$b.log; \
	then echo "FAIL  bugs/$$b.sv 没有被抓住"; exit 1; fi; done; echo "PASS  $(words $(BUGS)) 份写错的外设，每一份都被抓住"

uart1:
	@$(MAKE) -s ex-uart1 SOL=1 > $(B)/check_uart1.log 2>&1 && echo "PASS  再加一个串口" || { cat $(B)/check_uart1.log; exit 1; }

check: units caught lint map apps solutions uart1 $(CHECKS)
	@echo "CHECK PASS：soc"
