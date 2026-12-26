# 小电脑 G1。芯片在 rtl/，单个模块的测试台在 tb/，整台机器的仿真在 sim/，程序在 sw/，FPGA 在 fpga/，故意写错的地方在 bugs/。
# CHIP=f 是变体 F（iCE40UP5K），CHIP=c 是变体 C（自己的芯片），不写就是 f。
#
# 整台机器（Verilator）
#   make desk CHIP=f            开机，你坐在它面前：终端就是它的显示器和键盘；Ctrl-A x 退出
#   make play CHIP=f            开机，你坐在 USB 线那头的电脑前；Ctrl-A x 退出
#   make run CHIP=c PLAY=snake  照 sim/play/snake.txt 操作：看屏幕，敲键盘，按键。截图在 build/shots/c/
#   make machines               六个剧本 × 两种变体
#   make linux                  变体 C 从 flash 启动 Linux，在屏幕上登录、敲命令、关机（第一次要下载内核；仿真约 4 分钟）
#                               G=-GIC_BYTES=8192 换一个 I-cache，再量一次；参数的名字见 rtl/g1_chip.sv
# 整块板，只看引脚（Icarus）
#   make board PLUS=+quick      每个器件一个模型，每只引脚一个端口：配置、自检程序把每根线用一遍、复位键、用 USB 烧写（约 4 分钟）
#                               NET=文件 换掉手工接的板子 tb/g1_board.sv，路径从课程根目录写起
#                               CHIP=c 座子里换成我们自己的芯片，板子一根线也不改（约 20 分钟）
#   make caught-board           把板子的线接错一处，看上面这个剧情发现不发现：11 处，每处仿真一次（约 8 分钟）
#   make parts                  器件的引脚表
# 单个模块
#   make sim-qspi_mem           flash 和 PSRAM 的控制器；PLUS=+mhz=12 换成 12.5 MHz
#   make sim-term               终端：随机的字节流，看出来的画面和参考模型逐点比较
#   make sim-ps2_kbd            键盘            make sim-line_merge   键盘和 USB 线共用一根串口线
#   make sim-g1_chip            变体 C 的引脚：复位时放开 flash 的线，JTAG 停住处理器、读写内存，扩展口要回来
#                               GATES="网表.v 单元库.v" 换成综合以后的网表
#   make formal                 qspi_mem 的归纳证明；T=cover 看它不是空的（约 4 分钟）
#   make lint                   两种变体的静态检查
#   make bug-NAME               照 bugs/bugs.txt 改错一处，看测试台抓不抓得住；make bugs 列出名字；make caught 全部试一遍
# 软件（要 RISC-V 编译器：python3 tools/setup.py --riscv）
#   make rom                    编译启动 ROM，写到 rtl/boot.hex
#   make app-NAME               编译 sw/apps/NAME：monitor snake colors check
#   make flash                  拼一片 flash 的内容：build/flash.bin；make slots 打印哪一格放了什么
#   make dis-NAME FN=main       反汇编一个函数
# FPGA（*没有上板试过*）
#   make pins                   从 pins.csv 生成引脚约束 build/g1.pcf 和 U1 的仿真模型
#   make fit                    综合、布局布线：用了多少，能跑多快。SEED=2 换一个种子；make seeds 试六个
#   make bits                   位流 build/g1.bin；make image 把它和程序拼成一整片 flash：build/g1_flash.bin
#   make back                   位流读回来，变成门级网表，放进整台机器的仿真里再开一次机；FLIP=1 先改错几位，应当起不来
# 练习（裁判在 judge/，题目在教程“项目 7：一台自己的小电脑”里）
#   make ex-prog                反应计时器：把 ex/prog.S 编成机器码，裁判坐在键盘前一个字一个字敲进去；make words 打印要敲的几行
#   make ex-follow ex-ps2 ex-fat ex-status ex-slim      游戏 · 键盘接收器 · 从存储卡读文件 · 状态行 · 状态行要装得进 FPGA
#                               SOL=1 检查参考答案；make caught-ex 把参考答案各改错一处，看裁判抓不抓得住
#   make my-machine CHIP=f       把自己写的零件和程序全部装进机器，开机；MINE= 只加程序，MINE=ps2 只换键盘接收器
# 检查
#   make check-ex               练习的参考答案，加上 make desk-test：一个假的终端替你坐一会儿，看画面和颜色（约 3 分钟）
#   make check                  模块、证明、静态检查、六个剧本、故意写错的地方，再加 check-ex（约 7 分钟）
#   make check-long             再加上 T=cover、fit、back、board、linux、改错的参考答案、录音过期没有、页面上的小部件对不对（约 20 分钟）

.DEFAULT_GOAL := usage
OWN_CHECK = 1
include ../labs/common.mk
.PHONY: usage
usage:                                          # 只写 make：打印上面这一段
	@sed -e '/^$$/q' -e 's/^# \{0,1\}//' Makefile
.PHONY: play run machines linux board parts formal lint bugs caught caught-board rom rom-check apps flash pins fit seeds bits image back check check-long

CHIP ?= f
PLAY ?= monitor
MS   ?= 20000
SW   ?= $(B)
C    := $(abspath $(B))
S     = $(abspath $(SW))
listed = $(shell sed -e '/^\/\//d' -e '/^ *$$/d' rtl/g1_$(1).f)

ROMS  = rtl/boot.hex rtl/font.hex rtl/keys.hex

# ───────────────────────── 单个模块 ─────────────────────────
SOC              = ../soc/rtl
FILES_qspi_mem   = $(SOC)/mbus_pkg.sv $(SOC)/mbus_rules.sv ../soc/bus/tb/mbus_watch.sv ../soc/bus/tb/mbus_master.sv \
                   rtl/qspi_mem.sv sim/parts/flash_w25q128.sv sim/parts/psram_aps6404l.sv
FILES_ps2_kbd    = rtl/mem/rom8.sv rtl/ps2_kbd.sv
FILES_line_merge = $(SOC)/uart16_rx.sv $(SOC)/uart16_tx.sv rtl/line_merge.sv
FILES_term       = $(SOC)/uart16_rx.sv rtl/mem/mem_1r1w.sv rtl/mem/rom8.sv rtl/vga_text.sv rtl/term_ctl.sv rtl/term.sv
FILES_g1_chip    = $(if $(GATES),+define+NETLIST $(GATES),$(addprefix ../,$(call listed,c))) \
                   sim/parts/flash_w25q128.sv sim/parts/psram_aps6404l.sv sim/parts/usb_uart.sv ../soc/debug/tb/jtag_host.sv tb/tb_g1_chip.sv
# DUT=…/term_ctl__scroll.sv 顶替同名的那一个文件（两个下划线后面的不算）
swap = $(if $(DUT),$(foreach f,$(1),$(if $(filter $(basename $(notdir $(f))),$(firstword $(subst __, ,$(basename $(notdir $(DUT)))))),$(DUT),$(f))),$(1))

sim-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/tb_$*.vvp $(call swap,$(FILES_$*)) tb/tb_$*.sv)
	$(call vv,$(B)/tb_$*.vvp $(PLUS))

# 终端的参考模型是 C++ 写的，所以用 Verilator
sim-term: | $(B)
	@$(VERILATOR) --cc --exe --build -j 2 -O3 -Wno-fatal -Wno-lint -Wno-style --x-initial unique --top-module term -GDIV=16 -GFONT='"rtl/font.hex"' \
	    -Mdir $(B)/v_term -o term_tb -CFLAGS "-std=c++17 -O2 -I$(ROOT)/soc/sim" $(call swap,$(FILES_term)) sim/term_tb.cpp \
	    > $(B)/v_term.log 2>&1 || { cat $(B)/v_term.log; false; }
	@$(B)/v_term/term_tb $(PLUS)

# 变体 C 的处理器，Icarus 读不了（有几处枚举赋值没有写类型转换），所以这一个也用 Verilator。上电时寄存器里的随机数换三次
sim-g1_chip: | $(B)
	@$(VERILATOR) --binary --timing -j 2 -O3 -Wno-fatal -Wno-lint -Wno-style --x-initial unique --top-module tb_g1_chip -Mdir $(B)/v_g1_chip -o sim \
	    $(call swap,$(FILES_g1_chip)) > $(B)/v_g1_chip.log 2>&1 || { tail -20 $(B)/v_g1_chip.log; false; }
	@for s in 1 2 3; do $(B)/v_g1_chip/sim +verilator+rand+reset+2 +verilator+seed+$$s $(PLUS) 2>&1 | grep -v "^- " > $(B)/g1_chip.log; \
	    grep -q "^PASS" $(B)/g1_chip.log || { cat $(B)/g1_chip.log; exit 1; }; done; cat $(B)/g1_chip.log

T ?= prove
formal: | $(B)
	@sed 's#^qspi_mem.sv .*#qspi_mem.sv $(or $(DUT),rtl/qspi_mem.sv)#' fv/qspi_mem.sby > $(B)/qspi_mem.sby
	@$(SBY) -f -d $(B)/fv_$(T) $(B)/qspi_mem.sby $(T) > $(B)/fv_$(T).log 2>&1; rc=$$?; \
	if [ $$rc -eq 0 ]; then echo "PASS  qspi_mem 的形式验证（$(T)）"; else \
	    echo "FAIL  qspi_mem 的证明不成立：$$(grep -o 'assertion qspi_fv\.[a-z0-9_]*' $(B)/fv_$(T).log | sed 's/.*\.//' | sort -u | tr '\n' ' ')"; exit $$rc; fi

LINT = $(VERILATOR) --lint-only -Wall -Wno-DECLFILENAME --quiet --timing --top-module g1_chip
lint:
	@cd $(ROOT) && $(LINT) -GCHIP=0 computer/rtl/lint.vlt $(call listed,f)
	@cd $(ROOT) && $(LINT) -GCHIP=1 computer/rtl/lint.vlt $(call listed,c)
	@echo "PASS  两种变体的静态检查都干净"

# ───────────────────────── 整台机器 ─────────────────────────
MACHINE = $(PY) sim/build.py $(CHIP) --out $(B) $(if $(DUT),--swap $(DUT)) $(G) --
WIRES   = --flash $(S)/flash.bin --sd $(S)/card.img --files $(S) --shots $(C)/shots/$(CHIP)
IMAGES  = $(SW)/flash.bin $(SW)/card.img $(SW)/bad.img $(SW)/colors.img $(SW)/snake.img
PLAYS   = monitor colors snake serial burn check

play: $(IMAGES)
	@$(MACHINE) $(WIRES) --tty
run: $(IMAGES)
	@mkdir -p $(B)/shots/$(CHIP)
	@$(MACHINE) $(WIRES) --script $(CURDIR)/sim/play/$(PLAY).txt --max-ms $(MS) $(ARGS)
# run-f-snake 这样的名字：给 machines 用，几个一起跑；平时只打印一行，出了错才打印全部
RUNS = $(foreach p,$(PLAYS),$(foreach c,f c,run-$(c)-$(p)))
$(RUNS): run-%: $(IMAGES)
	@$(MAKE) -s run CHIP=$(word 1,$(subst -, ,$*)) PLAY=$(word 2,$(subst -, ,$*)) ARGS=--quiet > $(B)/$@.log 2>&1 || { cat $(B)/$@.log; exit 1; }
	@echo "$$(grep '^PASS' $(B)/$@.log)，剧本 $(word 2,$(subst -, ,$*))"
machines: $(IMAGES)
	@$(PY) sim/build.py f --out $(B) > /dev/null && $(PY) sim/build.py c --out $(B) > /dev/null
	@$(MAKE) -s -j3 $(RUNS)

linux: $(SW)/linuxflash.bin
	@mkdir -p $(B)/shots/c
	@$(PY) sim/build.py c --out $(B) $(G) -- --flash $(S)/linuxflash.bin --shots $(C)/shots/c \
	    --script $(CURDIR)/sim/play/linux.txt --max-ms 90000 --log $(C)/linux.log --stats

# ───────────────────────── 整块板 ─────────────────────────
PARTS = $(sort $(wildcard sim/parts/*.sv))
NET  ?= $(if $(filter g1_board__%,$(notdir $(DUT))),$(abspath $(DUT)),computer/tb/g1_board.sv)
U1_f  = $(call listed,f) computer/rtl/g1_fpga.sv computer/sim/parts/ice40up5k_sg48.sv
U1_c  = $(C)/g1c_sg48.v
OTHER = $(addprefix computer/,$(filter-out %/ice40up5k_sg48.sv,$(PARTS)))
$(B)/g1c_sg48.v: sim/own_chip.py fpga/pins.py pins.csv $(addprefix ../,$(call listed,c)) $(ROMS) | $(B)
	@$(PY) sim/own_chip.py -o $@
board: $(SW)/flash.hex $(SW)/card.hex $(SW)/snake.img $(if $(filter c,$(CHIP)),$(B)/g1c_sg48.v) | $(B)
	@cd $(ROOT) && $(IVERILOG) $(IVFLAGS) -s tb_board -o $(C)/tb_board_$(CHIP).vvp $(U1_$(CHIP)) $(OTHER) $(NET) computer/tb/tb_board.sv \
	    2> $(C)/iv_board_$(CHIP).log; rc=$$?; grep -vE "sorry: constant selects in always_|g1c_sg48.v" $(C)/iv_board_$(CHIP).log >&2; exit $$rc
	@cd $(ROOT) && set -o pipefail && $(VVP) -n $(C)/tb_board_$(CHIP).vvp $(if $(filter c,$(CHIP)),+own) \
	    +flash=$(S)/flash.hex +sdcard=$(S)/card.hex +burn=$(S)/snake.img $(PLUS) | tee $(C)/board_$(CHIP).log
parts:
	@$(PY) sim/parts/ports.py

# ───────────────────────── 故意写错的 ─────────────────────────
bugs:
	@$(PY) bugs/plant.py
bug-%: $(IMAGES)
	@$(PY) bugs/plant.py --build $(B) $*
caught: $(IMAGES)
	@$(PY) bugs/plant.py --build $(B) all
caught-board: $(IMAGES)
	@$(PY) bugs/plant.py --build $(B) board

# ───────────────────────── 软件 ─────────────────────────
GCC := $(firstword $(wildcard $(ROOT)/.tools/xpack-riscv-none-elf-gcc-*/bin/riscv-none-elf-gcc))
ifneq ($(GCC),)
export PATH := $(dir $(GCC)):$(PATH)
endif
CROSS ?= $(if $(GCC),riscv-none-elf-,riscv64-unknown-elf-)
HAVECC = command -v $(CROSS)gcc > /dev/null || { echo "没有找到 RISC-V 编译器；运行 python3 tools/setup.py --riscv 安装"; exit 1; }

# 两种芯片跑同一份程序，所以只用两边都有的指令：RV32I，没有乘法，没有 CSR
APPS   = monitor snake colors check
SOCLIB = $(ROOT)/soc/sw/lib
CFLAGS = -march=rv32i -mabi=ilp32 -Os -g -Wall -Wextra -ffreestanding -ffunction-sections -fdata-sections -Isw/lib -I$(SOCLIB)
LIBSRC = $(addprefix $(SOCLIB)/,crt0.S uart.c printf.c exit.c spi.c) $(wildcard sw/lib/*.c sw/lib/*.S)
LDAPP  = -nostartfiles -T $(SOCLIB)/link.ld -Wl,--defsym=__ram_size=128K -Wl,--defsym=__stack_size=8K -Wl,--gc-sections -Wl,--no-warn-rwx-segments

$(B)/boot.elf: sw/boot/start.S sw/boot/boot.c sw/boot/boot.ld sw/lib/g1.h | $(B)
	@$(HAVECC)
	@$(CROSS)gcc $(subst rv32i,rv32i_zicsr_zifencei,$(CFLAGS)) -nostartfiles -nostdlib -T sw/boot/boot.ld -Wl,--gc-sections -Wl,--no-warn-rwx-segments \
	    sw/boot/start.S sw/boot/boot.c $(SOCLIB)/uart.c -lgcc -o $@

$(B)/%.bin: $(B)/%.elf
	@$(CROSS)objcopy -O binary $< $@

rom: $(B)/boot.bin
	@$(PY) sw/rom.py $< -o rtl/boot.hex
# 换一个版本的编译器，机器码就不一样了，那时比较没有意义
rom-check: $(if $(GCC),$(B)/boot.bin)
	@$(if $(GCC),$(PY) sw/rom.py $< --check rtl/boot.hex,echo "跳过：rtl/boot.hex 要用课程自己装的编译器才能核对")

$(foreach a,$(APPS),$(B)/$(a).elf): $(B)/%.elf: $(LIBSRC) $(wildcard sw/lib/*.h $(SOCLIB)/*.h sw/apps/*/*.c) | $(B)
	@$(HAVECC)
	@$(CROSS)gcc $(CFLAGS) $(LDAPP) $(LIBSRC) $(wildcard sw/apps/$*/*.c sw/apps/$*/*.S) -o $@
	@$(CROSS)size $@ | tail -1 | awk '{ printf "%-10s 代码和常数 %d，变量 %d 个字节\n", "$*", $$1 + $$2, $$3 }'

app-%: $(B)/%.bin
	@true

$(B)/%.img: $(B)/%.bin
	@$(PY) $(ROOT)/soc/sw/image.py $< -o $@ > /dev/null
$(B)/bad.img: $(B)/colors.bin
	@$(PY) $(ROOT)/soc/sw/image.py $< -o $@ --break > /dev/null
$(B)/card.img: sim/sdcard.py | $(B)
	@$(PY) sim/sdcard.py -o $@ --hex $(B)/card.hex
$(B)/card.hex: $(B)/card.img
	@true

apps: $(addprefix app-,$(APPS))

# 1 号位开机时自动运行；4 – 7 号留给 Linux，所以板子的自检放在 8 号
SLOTS = $(addprefix $(B)/,monitor.bin snake.bin colors.bin) 8=$(B)/check.bin
BINS  = $(foreach a,$(APPS),$(B)/$(a).bin)
flash: $(B)/flash.bin
$(B)/flash.bin: $(BINS) sw/flash.py
	@$(PY) sw/flash.py -o $@ --hex $(B)/flash.hex $(SLOTS)
$(B)/flash.hex: $(B)/flash.bin
	@true
# 哪一格放了什么：不管 flash.bin 是不是现成的，都打印
.PHONY: slots
slots: $(BINS)
	@$(PY) sw/flash.py -o $(B)/slots.bin $(SLOTS)

# ── Linux，只有变体 C 装得下 ── 内核是课程里现成的那一份（GPL-2.0，不随课分发，第一次用到时自动去取）
KERNEL = $(ROOT)/.tools/linux/6.1.14/Image
LUSER  = $(ROOT)/soc/linux/user
$(KERNEL):
	$(PY) $(ROOT)/tools/setup_linux.py
$(B)/init.elf: sw/linux/init.c $(LUSER)/start.S $(LUSER)/flat.ld $(LUSER)/sys.h | $(B)
	@$(HAVECC)
	@$(CROSS)gcc -march=rv32ima_zicsr_zifencei -mabi=ilp32 -nostdlib -Os -Wall -Wextra -ffreestanding -mcmodel=medany -I$(LUSER) \
	    -Wl,--no-warn-rwx-segments,--emit-relocs,--no-relax -T $(LUSER)/flat.ld $(LUSER)/start.S $< -lgcc -o $@
$(B)/stub.elf: sw/linux/stub.S sw/linux/load.c sw/linux/stub.ld sw/lib/g1.h | $(B)
	@$(HAVECC)
	@$(CROSS)gcc $(subst rv32i,rv32i_zicsr_zifencei,$(CFLAGS)) -nostartfiles -nostdlib -T sw/linux/stub.ld \
	    -Wl,--no-relax,--no-warn-rwx-segments sw/linux/stub.S sw/linux/load.c $(SOCLIB)/uart.c -lgcc -o $@
$(B)/linux.img: $(B)/init.elf $(B)/stub.bin sw/linux/linux.py sw/linux/files.txt $(ROOT)/soc/linux/soc.dts $(KERNEL)
	@$(PY) sw/linux/linux.py --init $(B)/init.elf --stub $(B)/stub.bin -o $@
$(B)/linuxflash.bin: $(B)/linux.img $(BINS) sw/flash.py
	@$(PY) sw/flash.py -o $@ $(SLOTS) 4=$(B)/linux.img

FN ?= main
dis-%: $(B)/%.elf
	@$(CROSS)objdump -d --no-show-raw-insn --disassemble=$(FN) $< | grep -E "^ *[0-9a-f]+:|>:$$"

# ───────────────────────── FPGA ─────────────────────────
SEED  ?= 1
SEEDS ?= 1 2 3 4 5 6
FPGA   = $(call listed,f) computer/rtl/g1_fpga.sv
pins: $(B)/g1.pcf
	@$(PY) fpga/pins.py --package
$(B)/g1.pcf: pins.csv fpga/pins.py | $(B)
	@$(PY) fpga/pins.py > $@
# -defer：先记下全部模块，等知道参数再展开；不然没有写参数默认值的地方会当成错误。
# -w：顶层的引脚写成“值或者 z”，Yosys 每次都提醒它对三态的支持有限；引脚上的三态它做得对，make back 看得出来
$(B)/g1.json: $(addprefix $(ROOT)/,$(FPGA)) $(ROMS) | $(B)
	@cd $(ROOT) && $(YOSYS) -q -w "limited support for tri-state" -l $(C)/g1.log \
	    -p 'read_verilog -sv -defer $(FPGA); synth_ice40 -device u -dsp -abc9 -top g1_fpga -json $(C)/g1.json'
$(B)/g1_s%.asc: $(B)/g1.json $(B)/g1.pcf
	@nextpnr-ice40 --up5k --package sg48 --json $(B)/g1.json --pcf $(B)/g1.pcf --asc $@ --seed $* --log $(B)/g1_s$*.pnr --quiet \
	    > /dev/null 2>&1 || { grep -E "^ERROR|Max freq" $(B)/g1_s$*.pnr; rm -f $@; exit 1; }
MHZ   = s/.*'([A-Za-z0-9_.]*[A-Za-z0-9]).*: ([0-9.]+) MHz \((PASS|FAIL) at ([0-9.]+) MHz\)/\1 能跑 \2 MHz，要 \4；/
speed = $$(grep "Max frequency" $(B)/g1_s$(1).pnr | tail -2 | sed -E "$(MHZ)" | tr '\n' ' ')
fit: $(B)/g1_s$(SEED).asc
	@grep -A 22 "Device utilisation" $(B)/g1_s$(SEED).pnr | grep -E "ICESTORM_(LC|RAM|SPRAM|DSP):|SB_IO:|SB_GB:" | sed -E 's/^Info:[[:space:]]*/  /'
	@echo "  $(call speed,$(SEED))"
seeds: $(B)/g1.json $(B)/g1.pcf
	@$(MAKE) -s -j3 $(foreach s,$(SEEDS),$(B)/g1_s$(s).asc)
	@$(foreach s,$(SEEDS),echo "种子 $(s)：$(call speed,$(s))";)
bits: $(B)/g1.bin
	@echo "位流 $<，$$(wc -c < $< | tr -d ' ') 个字节。没有上板试过"
$(B)/g1.bin: $(B)/g1_s$(SEED).asc
	@icepack $< $@
# 位流读回来，变成门级网表，放进整台机器的仿真里：处理器、内存、启动 ROM、字库、键盘表，全部从配置位里来。
# FLIP=1 先把每块 ROM 的第一个字改错一位，应当起不来
$(B)/g1_back.v: $(B)/g1.bin fpga/readback.py
	@$(PY) fpga/readback.py $(B)/g1.bin $(B)/g1.pcf -o $@
back: $(B)/g1_back.v $(IMAGES)
	@mkdir -p $(B)/shots/back
	@$(if $(FLIP),$(PY) fpga/readback.py $(B)/g1.bin $(B)/g1.pcf -o $(B)/g1_flip.v --flip,true)
	@$(PY) sim/build.py f --out $(B) --back $(B)/g1_$(if $(FLIP),flip,back).v -- --flash $(S)/flash.bin --sd $(S)/card.img --files $(S) --shots $(C)/shots/back \
	    --script $(CURDIR)/sim/play/$(PLAY).txt --max-ms $(if $(FLIP),200,$(MS)) --stats $(ARGS)
image: $(B)/g1_flash.bin
$(B)/g1_flash.bin: $(B)/g1.bin $(BINS) sw/flash.py
	@$(PY) sw/flash.py -o $@ --bits $(B)/g1.bin --hex $(B)/g1_flash.hex $(SLOTS)

# ───────────────────────── 检查 ─────────────────────────
check: | $(B)
	@$(PY) fpga/pins.py --check
	@$(PY) rtl/font.py --check
	@$(PY) rtl/keys.py --check
	@$(MAKE) -s rom-check
	@$(MAKE) -s lint
	@$(MAKE) -s -j3 sim-qspi_mem sim-ps2_kbd sim-line_merge sim-term sim-g1_chip
	@$(MAKE) -s sim-qspi_mem PLUS=+mhz=12
	@$(MAKE) -s formal
	@$(MAKE) -s machines
	@$(MAKE) -s caught
	@$(MAKE) -s check-ex
	@echo "CHECK PASS：computer"
check-long: check
	@$(MAKE) -s formal T=cover
	@$(MAKE) -s fit
	@$(MAKE) -s back
	@$(MAKE) -s board PLUS=+quick
	@$(MAKE) -s linux
	@$(MAKE) -s ex-slim SOL=1
	@$(MAKE) -s caught-ex
	@$(PY) page/record.py --check
	@$(PY) page/widget_check.py
	@echo "CHECK PASS：computer，全部"

# ───────────────────────── 练习 ─────────────────────────
# 读者写 ex/ 里的文件，SOL=1 换成 sol/ 里的参考答案，SRC=文件 换成任意一份（judge/wrong.py 用它送进写错的）
my    = $(if $(SRC),$(SRC),$(EXDIR)/$(1))
JUDGE = $(PY) judge/run.py --out $(B) --sw $(SW)
.PHONY: words caught-ex
$(B)/ex_prog.bin: $(call my,prog.S) FORCE | $(B)
	@$(HAVECC)
	@$(CROSS)gcc -march=rv32i -mabi=ilp32 -nostdlib -Wl,-Ttext=0x80010000,--no-warn-rwx-segments -Wl,-e,start $< -o $(B)/ex_prog.elf
	@$(CROSS)objcopy -O binary -j .text $(B)/ex_prog.elf $@
.PHONY: FORCE
FORCE:
words: $(B)/ex_prog.bin
	@$(JUDGE) words $<
ex-prog: $(B)/ex_prog.bin $(IMAGES)
	@$(JUDGE) prog $<

ex-follow: $(IMAGES) | $(B)
	@$(HAVECC)
	@$(CROSS)gcc $(CFLAGS) $(LDAPP) $(LIBSRC) $(call my,follow.c) -o $(B)/ex_follow.elf
	@$(CROSS)objcopy -O binary $(B)/ex_follow.elf $(B)/ex_follow.bin
	@$(PY) $(ROOT)/soc/sw/image.py $(B)/ex_follow.bin -o $(B)/ex_follow.img > /dev/null
	@$(JUDGE) follow $(B)/ex_follow.img

# 答案就是机器里的那一份 rtl/ps2_kbd.sv。先用原来的测试台单独查，再放进整台机器，在键盘上敲两条命令
PS2 = $(or $(SRC),$(if $(SOL),rtl/ps2_kbd.sv,ex/ps2/ps2_kbd.sv))
ex-ps2: $(IMAGES) | $(B)
	@$(MAKE) -s sim-ps2_kbd DUT=$(PS2) B=$(B)
	@$(JUDGE) kbd $(PS2)

# 先在自己的电脑上查几千张随机的卡，再编译成 G1 的程序，从一张 FAT16 的卡里装一个程序来运行
CC_HERE  ?= cc
CXX_HERE ?= c++
$(B)/fat.img: judge/mkfat.py judge/card.txt $(SW)/colors.img $(SW)/snake.img | $(B)
	@$(PY) judge/mkfat.py -o $@ README.TXT=judge/card.txt SNAKE.IMG=$(SW)/snake.img COLORS.IMG=$(SW)/colors.img > /dev/null
ex-fat: $(IMAGES) $(B)/fat.img | $(B)
	@$(CC_HERE) -std=c11 -O1 -g -Wall -Wextra -Ijudge -c $(call my,fat.c) -o $(B)/ex_fat.o
	@$(CXX_HERE) -std=c++17 -O2 -Ijudge judge/fat_test.cpp $(B)/ex_fat.o -o $(B)/ex_fat_test
	@$(B)/ex_fat_test $(or $(CARDS),2000)
	@$(HAVECC)
	@$(CROSS)gcc $(CFLAGS) -Ijudge $(LDAPP) $(LIBSRC) judge/card.c $(call my,fat.c) -o $(B)/ex_card.elf
	@$(CROSS)objcopy -O binary $(B)/ex_card.elf $(B)/ex_card.bin
	@$(PY) $(ROOT)/soc/sw/image.py $(B)/ex_card.bin -o $(B)/ex_card.img > /dev/null
	@$(JUDGE) card $(B)/ex_card.img $(B)/fat.img

ex-status: $(IMAGES) | $(B)
	@$(JUDGE) status $(call my,status/vga_text.sv)
# 先查功能，再综合、布局布线。答案就是 status 的那一份
ex-slim: $(IMAGES) $(B)/g1.pcf | $(B)
	@$(JUDGE) status $(or $(SRC),$(if $(SOL),sol/status,ex/slim)/vga_text.sv)
	@$(PY) judge/fit.py --out $(B) $(or $(SRC),$(if $(SOL),sol/status,ex/slim)/vga_text.sv)

caught-ex: $(IMAGES)
	@$(PY) judge/wrong.py --build $(B)

# 把自己写的东西全部装进机器：接收器、状态行，游戏放在 flash 的 9 号，从卡里装程序的放在 10 号（先做过 ex-follow、ex-fat 才有）
# MINE= 芯片一样也不换，只加程序（在监控程序里敲 r 9、r a）；MINE=ps2 只换接收器。写了 PLAY=名字 就照剧本操作，不写就是你自己来
MINE  ?= ps2 status
MYKBD  = $(if $(SOL),rtl/ps2_kbd.sv,ex/ps2/ps2_kbd.sv)
MYSWAP = $(if $(filter status,$(MINE)),$(foreach f,$(EXDIR)/status/vga_text.sv $(addprefix $(B)/plumbed/,ps2_kbd.sv g1_soc.sv term.sv),--swap $(f)),$(if $(filter ps2,$(MINE)),--swap $(MYKBD)))
.PHONY: my-machine
my-machine: $(IMAGES)
	@$(PY) judge/plumb.py -o $(B)/plumbed $(if $(filter ps2,$(MINE)),--kbd $(MYKBD))
	@$(PY) sw/flash.py -o $(B)/myflash.bin $(SLOTS) $(if $(wildcard $(B)/ex_follow.bin),9=$(B)/ex_follow.bin) $(if $(wildcard $(B)/ex_card.bin),10=$(B)/ex_card.bin) > /dev/null
	@mkdir -p $(B)/shots/$(CHIP)
	@$(if $(filter command,$(firstword $(origin PLAY))),$(PY) sim/build.py $(CHIP) --out $(B) $(MYSWAP) -- --flash $(C)/myflash.bin --sd $(MYCARD) --shots $(C)/shots/$(CHIP) \
	    --script $(CURDIR)/sim/play/$(PLAY).txt --max-ms $(MS) $(ARGS),$(PY) judge/machine.py $(CHIP) desk.cpp --out $(B) $(MYSWAP) --run --flash $(C)/myflash.bin --sd $(MYCARD))
MYCARD = $(or $(wildcard $(C)/fat.img),$(S)/card.img)

# 坐到机器前面：你的终端就是显示器和键盘
.PHONY: desk
desk: $(IMAGES)
	@$(PY) judge/machine.py $(CHIP) desk.cpp --out $(B) --run --flash $(S)/flash.bin --sd $(S)/card.img
# 一个假的终端替你坐一会儿：招呼、256 种颜色搭配、好好离开
.PHONY: desk-test
desk-test: $(IMAGES)
	@$(PY) judge/desk_test.py $(CHIP) --out $(B) --run --flash $(S)/flash.bin --sd $(S)/card.img

# 练习的参考答案都要通过（slim 要综合，放在 check-long 里），每份只打印最后一行
.PHONY: check-ex
check-ex: $(IMAGES)
	@$(PY) judge/plumb.py
	@$(MAKE) -s desk-test CHIP=f
	@for e in prog follow ps2 fat status; do $(MAKE) -s ex-$$e SOL=1 > $(B)/ex_$$e.log 2>&1 && tail -1 $(B)/ex_$$e.log || { cat $(B)/ex_$$e.log; echo "FAIL  练习 $$e 的参考答案"; exit 1; }; done
