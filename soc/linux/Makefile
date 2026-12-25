# 启动 Linux。内核由 tools/setup_linux.py 下载（GPL-2.0，不随课分发），第一次用到时自动去取。
#
# 在指令集模拟器上，一次一两秒：
#   make iss                    启动，登录，执行几条命令，关机
#   make iss LAB="…"            给 lab 的选项，例如 LAB="--cut timer"；全部选项：build/lab --help
#   make iss EDIT="…"           先改设备树的一行，例如 EDIT='--set "/cpus:timebase-frequency=<20000000>"'，写法见 dts.py
#   make iss TREE=文件.dts       换一份设备树
#   make iss PROG=user/hello.c SCRIPT=hello.txt    把自己写的程序带进去，放在 /root 里；SCRIPT 是敲什么命令
#   make missing                处理器和平台少了一样，会停在哪里        make wrong    设备树写错一行，会停在哪里
#   make stale                  内核里有没有“改写以后没有 fence.i 就执行”的指令；IMAGE=raw 查没有修过的内核
# 在自己的芯片上（Verilator，第一次要先编译半分钟）：
#   make hello                  从复位到内核报出机器的名字，逐条对照
#   make shell                  从 checkpoint 接着跑，很快就到提示符。键盘就是串口，先按 Ctrl-A 再按 x 退出；KEYS=commands.txt 照剧本敲
#   make boot                   从复位到关机，全程逐条对照，要几分钟
#   make story                  没有修过的内核，从出错前不远的 checkpoint 开始，逐条对照；LOCKSTEP=0 不对照，只看屏幕
#   上面几条都可以加：HW="-GIC_BYTES=8192" 改硬件参数，PLUS="--stats" 给仿真程序的选项，IMAGE=raw 换内核，BOOT=bugs/boot_plain.S 换固件
# 录音（跑一次要几分钟的仿真，结果存在 rec/ 里）：
#   make current                录音还是不是现在这套硬件的样子          make record   全部重录
#   make check                  检查这个目录里的一切，不含完整的启动
OWN_CHECK = 1
EX = firmware fixtree addunless stalecheck lines sv32
include ../../labs/common.mk

GCC := $(firstword $(wildcard $(ROOT)/.tools/xpack-riscv-none-elf-gcc-*/bin/riscv-none-elf-gcc))
ifneq ($(GCC),)
export PATH := $(dir $(GCC)):$(PATH)
endif
CROSS  ?= $(if $(GCC),riscv-none-elf-,riscv64-unknown-elf-)
ifeq ($(GCC)$(shell command -v riscv64-unknown-elf-gcc),)
$(warning 没有找到 RISC-V 编译器；运行 python3 tools/setup.py --riscv 安装)
endif
CXX    ?= c++
ISSLIB  = $(ROOT)/iss/build/libiss.a
KERNEL  = $(ROOT)/.tools/linux/6.1.14/Image
RVGCC   = $(CROSS)gcc -march=rv32ima_zicsr_zifencei -mabi=ilp32 -nostdlib -Wl,--no-warn-rwx-segments

.PHONY: image dtb lab iss missing wrong stale hello shell boot story current record FORCE $(EX:%=ex-%)
.SECONDARY:

# ───────────────────────── 映像 = 内核 + 固件 + 设备树 ─────────────────────────
$(KERNEL):
	$(PY) $(ROOT)/tools/setup_linux.py

# 6.1.14 漏了一条 fence.i，在有 cache 的处理器上会出错。fixed 是补上了的，raw 是原样的
$(B)/fixed.bin: $(KERNEL) $(ROOT)/cpu/sys/linux_fix.py | $(B)
	@cp $(KERNEL) $@
	$(PY) $(ROOT)/cpu/sys/linux_fix.py $@
$(B)/raw.bin: $(KERNEL) | $(B)
	@cp $(KERNEL) $@
$(B)/soc.dtb: soc.dts dts.py | $(B)
	$(PY) dts.py $< -o $@
dtb: $(B)/soc.dtb

IMAGE  ?= linux
BOOT   ?= boot.S
elf     = $(RVGCC) -T boot.ld -DKERNEL='"$(1)"' -DTREE='"$(B)/soc.dtb"' $(2) -o $@
$(B)/linux.elf: boot.S boot.ld $(B)/fixed.bin $(B)/soc.dtb
	$(call elf,$(B)/fixed.bin,boot.S)
$(B)/raw.elf: boot.S boot.ld $(B)/raw.bin $(B)/soc.dtb
	$(call elf,$(B)/raw.bin,boot.S)
$(B)/plain.elf: bugs/boot_plain.S boot.ld $(B)/fixed.bin $(B)/soc.dtb
	$(call elf,$(B)/fixed.bin,bugs/boot_plain.S)
image: $(B)/linux.elf
ELF     = $(B)/$(if $(filter bugs/boot_plain.S,$(BOOT)),plain,$(IMAGE)).elf

# 换一份设备树，带上自己的程序：映像不用重做，装完以后把新的设备树盖在原来那一份上，程序包放在固件后面
ifneq ($(EDIT)$(PROG)$(TREE),)
LOADS = --load $(B)/edit.dtb@0x80380040 $(if $(PROG),--load $(EXTRA))
endif
EXTRA = $(B)/extra.cpio@0x80390000
FORCE:
# --no-relax：链接的起点是 0，不关掉的话，链接器会把近处的 pc 相对寻址改写成绝对地址，搬了家就不对了
$(B)/extra.cpio: $(PROG) user/start.S user/flat.ld user/sys.h pack.py FORCE | $(B)
	@for p in $(PROG); do $(RVGCC) -O2 -Wall -Wextra -ffreestanding -mcmodel=medany -Wl,--emit-relocs,--no-relax -T user/flat.ld user/start.S $$p -lgcc -o $(B)/$$(basename $$p .c).elf || exit 1; done
	$(PY) pack.py $(addprefix $(B)/,$(notdir $(PROG:.c=.elf))) -o $@
$(B)/edit.dtb: soc.dts dts.py $(if $(PROG),$(B)/extra.cpio) FORCE | $(B)
	@$(PY) dts.py $(or $(TREE),soc.dts) $(EDIT) $(if $(PROG),--initrd $(EXTRA)) -o $@

# ───────────────────────── 指令集模拟器这一边 ─────────────────────────
$(ISSLIB):
	$(MAKE) -C $(ROOT)/iss
$(B)/resume.inc: resume.S | $(B)
	@$(RVGCC) -Ttext=0x80388000 -e resume resume.S -o $(B)/resume.elf
	@$(CROSS)objcopy -O binary $(B)/resume.elf $(B)/resume.code
	@$(PY) -c "import sys; d = open(sys.argv[1], 'rb').read(); open(sys.argv[2], 'w').write(','.join(map(str, d)))" $(B)/resume.code $@
$(B)/lab: lab.cpp caches.h $(B)/resume.inc $(ISSLIB)
	$(CXX) -std=c++17 -O2 -Wall -Wextra -I. -I$(ROOT)/iss lab.cpp $(ISSLIB) -o $@
lab: $(B)/lab

SCRIPT ?= session.txt
iss: $(ELF) $(B)/lab $(if $(LOADS),$(B)/edit.dtb)
	$(B)/lab --script $(SCRIPT) $(LOADS) $(LAB) $(ELF)
missing: $(B)/linux.elf $(B)/lab
	@$(PY) whatif.py missing
wrong: $(B)/linux.elf $(B)/lab
	@$(PY) whatif.py tree
stale: $(ELF) $(B)/lab
	$(B)/lab --script $(SCRIPT) --quiet --stale $(ELF)

# checkpoint：在模拟器上跑到某处，把整台机器存成一个 64 MiB 的文件
$(B)/shell.bin: $(B)/linux.elf $(B)/lab
	@$(B)/lab --quiet --script login.txt --until "on 'console'" --save $@ $<
NEAR = 30450000
$(B)/near_raw.bin: $(B)/raw.elf $(B)/lab
	@$(B)/lab --quiet --at $(NEAR) --save $@ $<
$(B)/near_fixed.bin: $(B)/linux.elf $(B)/lab
	@$(B)/lab --quiet --at $(NEAR) --save $@ $<

# ───────────────────────── 自己的芯片这一边 ─────────────────────────
# 64 MiB 放不进片上的 SRAM，只能是片外的 DRAM，读第一个字要等十来个周期
CHECKED = $(if $(filter 0,$(LOCKSTEP)),,--lockstep)
HWOPT = -GRAM_BYTES=67108864 -GRAM_LATENCY=10 $(HW)
rtl   = @sim=../`cd .. && $(PY) sim/build.py $(HWOPT)` && echo "$$sim $(subst ",\",$(1))" && { $$sim $(1); rc=$$?; [ $$rc -eq 0 ] || [ $$rc -eq 3 ]; }
hello: $(ELF)
	$(call rtl,--lockstep --until "Machine model: soc_top" --max 5M --stuck 200K $(PLUS) $(ELF))
boot: $(ELF)
	$(call rtl,--lockstep --script $(SCRIPT) --stats $(PLUS) $(ELF))
shell: $(B)/shell.bin
	$(call rtl,$(if $(KEYS),--script $(KEYS)) $(PLUS) $(B)/shell.bin)
story: $(B)/near_raw.bin
	$(call rtl,$(CHECKED) --max 20M $(PLUS) $(B)/near_raw.bin)

current: $(B)/linux.elf $(B)/raw.elf
	@$(PY) record.py --check
record: $(B)/linux.elf $(B)/raw.elf
	@$(PY) record.py all

# ───────────────────────── 练习与检查 ─────────────────────────
ex-firmware: $(B)/lab $(B)/fixed.bin $(B)/soc.dtb
	@$(RVGCC) -T boot.ld -DKERNEL='"$(B)/fixed.bin"' -DTREE='"$(B)/soc.dtb"' $(EXDIR)/firmware.S -o $(B)/ex_firmware.elf
	@sim=../`cd .. && $(PY) sim/build.py $(HWOPT)` && $(PY) ex/t_firmware.py $(B)/ex_firmware.elf $$sim
ex-fixtree: $(B)/lab $(B)/linux.elf
	@$(PY) ex/t_fixtree.py $(EXDIR)/fixtree.dts
ex-addunless:
	@$(MAKE) -s -C .. iss-addunless
ex-stalecheck: $(B)/linux.elf $(B)/plain.elf $(B)/near_raw.bin $(B)/near_fixed.bin
	@$(PY) ex/t_stalecheck.py $(EXDIR)
ex-lines: $(B)/lab $(B)/linux.elf
	@$(MAKE) -s $(B)/edit.dtb PROG=$(EXDIR)/lines.c
	@$(PY) ex/t_lines.py
ex-sv32:
	@$(PY) ex/t_sv32.py $(EXDIR)

check: $(B)/linux.elf $(B)/raw.elf $(B)/plain.elf $(B)/lab
	@$(PY) check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：linux"
