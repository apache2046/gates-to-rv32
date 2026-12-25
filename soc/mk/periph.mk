# 外设这一章：SPI 与 flash、PWM、DMA、显示、启动 ROM。
# 单个外设的测试台：make sim-spi、sim-pwm、sim-dma、sim-video、sim-bootrom（DUT=bugs/… 换一份写错的）
#   make vsim-video PLUS=+frames=3      同一个测试台改用 Verilator：编译要多等一会儿，跑起来快几十倍
# 从 flash 启动
#   make rom                            编译启动 ROM（sw/boot/），写成 build/boot.hex
#   make image-NAME                     把程序包成启动 ROM 认得的映像 build/NAME.img
#   make boot-NAME                      RAM 里全是随机数，复位后从 ROM 开始，把 NAME 从 flash 搬进 RAM 再执行
#   make serial-NAME                    flash 是空的，从串口把 NAME 送进去
#   make twice-NAME                     开机两次，flash 里的内容留到第二次
#   make periph-check                   整机的实验全部跑一遍：该对的要对，故意弄错的要出错

DESIGNS += spi pwm dma video bootrom
# 能和指令集模拟器逐条对照的程序。处理器会去读 DMA 写过的内存的，不行：模拟器不知道内存被别人改过
APPS    += typing sending prio flashid boots picture
CHECKS  += periph-check
EX      += ring wdt blit wordbuf align
MB  = rtl/mbus_pkg.sv
MTB = rtl/mbus_rules.sv bus/tb/mbus_watch.sv bus/tb/mbus_master.sv bus/tb/mbus_lazy.sv

DEPS_spi   = $(MB) rtl/sfifo.sv $(or $(SHIFT),rtl/spi_shift.sv)
TB_spi     = $(MTB) tb/flash_model.sv
DEPS_dma   = $(MB)
TB_dma     = rtl/arb_rr.sv rtl/mbus_port.sv rtl/mbus_err.sv rtl/mbus_xbar.sv rtl/mbus_ram.sv $(MTB)
DEPS_video = $(MB)
TB_video   = rtl/mbus_ram.sv $(MTB)

VSIM = vsim-spi vsim-pwm vsim-dma vsim-video
$(VSIM): vsim-%: | $(B)
	$(VERILATOR) --binary --timing --assert -j 2 -Wno-fatal -Wno-lint -Wno-style --trace --top-module tb_$* -Mdir $(B)/v_$* -o sim $(DEPS_$*) $(or $(DUT),rtl/$*.sv) $(TB_$*) tb/apb_master.sv tb/tb_$*.sv > $(B)/v_$*.log 2>&1 || (cat $(B)/v_$*.log; false)
	$(B)/v_$*/sim $(PLUS)
.PHONY: $(VSIM) rom periph-check

# ───────────────────────── 从 flash 启动 ─────────────────────────
rom: | $(B)
	@$(HAVECC)
	$(CROSS)gcc -march=rv32i_zicsr_zifencei -mabi=ilp32 -Os -Wall -Wextra -ffreestanding -nostdlib -ffunction-sections -Isw/lib $(ROM_DEFS) \
	  -T sw/boot/boot.ld -Wl,--defsym=__ram_size=$(RAMSZ) -Wl,--gc-sections -Wl,--no-warn-rwx-segments sw/boot/start.S sw/boot/boot.c sw/lib/uart.c -o $(B)/boot.elf
	$(CROSS)objcopy -O verilog --verilog-data-width=4 --change-addresses=-0x1000 --gap-fill 0 --pad-to 0x1000 $(B)/boot.elf $(B)/boot.hex

image-%: elf-%
	$(CROSS)objcopy -O binary $(B)/$*.elf $(B)/$*.bin
	$(PY) sw/image.py $(B)/$*.bin -o $(B)/$*.img $(IMAGE)

# 复位后从 ROM 开始。仿真程序总要一个文件装进 RAM，这里给它 4 个字节的 0：别处全是随机数
BOOTHW = -GHAS_SPI=1 -GHAS_ROM=1 -GRESET_PC=4096 '-GROM_INIT="$(B)/boot.hex"'
boot-%: rom image-%
	@head -c 4 /dev/zero > $(B)/empty.bin
	@sim=`$(BUILDSIM) $(BOOTHW)` && $$sim --flash $(B)/$*.img@0x100000 $(PLUS_$*) $(PLUS) $(B)/empty.bin

# flash 里什么也没有（全是 ff），从串口送。--gap 3：仿真里串口快得过头，按键之间留点空，ROM 里的程序才跟得上
serial-%: rom image-%
	@head -c 4 /dev/zero > $(B)/empty.bin
	@sim=`$(BUILDSIM) $(BOOTHW)` && $(PY) sw/upload.py $(B)/$*.img --no-terminal --sim $$sim --gap 3 $(PLUS) $(B)/empty.bin

# 第一次开机的时候 flash 是空的，关机时把内容存下来，第二次接着用
twice-%: | $(B)
	@: > $(B)/$*.flash
	@$(MAKE) -s run-$* PLUS="--flash $(B)/$*.flash --flash-out $(B)/$*.flash $(PLUS)"
	@$(MAKE) -s run-$* PLUS="--flash $(B)/$*.flash --flash-out $(B)/$*.flash $(PLUS)"

periph-check: | $(B)
	@$(PY) periph_check.py

# ───────────────────────── 练习 ─────────────────────────
DEPS_ex_wdt = tb/apb_master.sv
ex-ring:
	@$(MAKE) -s run-ex_ring APP=ex/tb_ring.c LIBSRC_ex_ring="$(filter-out %/serial.c %/syscalls.c,$(wildcard sw/lib/*.S sw/lib/*.c))" DEFS="-iquote $(EXDIR)/ring" PLUS="--max 3M --script ex/tb_ring_keys.txt --expect ex/tb_ring.txt" $(EXPASS)
ex-blit:
	@$(MAKE) -s run-ex_blit APP=ex/tb_blit.c LIBSRC_ex_blit="$(filter-out %/syscalls.c,$(wildcard sw/lib/*.S sw/lib/*.c)) $(EXDIR)/blit.c" DEFS=-Iex RAM=256K HW=-GHAS_DMA=1 PLUS="--max 20M --expect ex/tb_blit.txt" $(EXPASS)
ex-wordbuf:
	@$(MAKE) -s sim-spi DUT=$(EXDIR)/wordbuf/spi.sv PLUS=+wordbuf B=$(B)/ex_wordbuf $(EXPASS)
ex-align:
	@$(MAKE) -s sim-dma DUT=$(EXDIR)/align/dma.sv PLUS=+align B=$(B)/ex_align $(EXPASS)
