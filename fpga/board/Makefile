# 上板：三块板子，一条命令生成位流。*这些位流都没有上板试过*，接上以前先对照板子自己的原理图核对引脚。
#   make sim                   在仿真里先跑一遍 first（闪灯、说话）
#   make first-icesugar        它的位流。另外两块：first-ulx3s、first-tangnano20k
#   make back                  生成一份位流，再读回来仿真：灯和串口都要对
#   make sim-ulx3s             整块 ULX3S 的仿真：通电、PLL、引导程序、从串口装程序。SKEW=6 让电脑的波特率快 6%
#   make sim-icesugar          整块 iCESugar 的仿真
#   make skews                 两头的波特率差多少还听得懂：从慢 6% 试到快 6%
#   make soc-ulx3s             整个系统的位流，从串口装程序（布局布线要一两分钟）
#   make soc-icesugar          小系统的位流，程序直接装在里面；APP=hello 换一个程序（只能用 rv32i，8 KiB 以内）
#   make back-soc              小系统的位流读回来仿真：处理器、程序、串口全从配置位里来；FLIP=1 先把程序改错一位
#   make net-ulx3s             整块 ULX3S 换成综合以后的网表，在同一个测试台上再走一遍；FLIP=1 先把启动 ROM 改错一位
#   make synth-soc-ulx3s       只综合，不布局布线；另一块：synth-soc-icesugar
#   make load-first-ulx3s      用 openFPGALoader 下载到板子上（写 SRAM，断电就没了）；FLASH=1 写进 flash。iCESugar 是拷进它的 U 盘
#   make baud CLK=12000000 BAUD=115200    这个时钟凑得出这个波特率吗
#   make pll                   PLL 怎样从 25 MHz 变成 40 MHz
#   make check                 全部，只差 ULX3S 整个系统的布局布线
# 时序不过，nextpnr 会报错停下，不会生成位流。
OWN_CHECK = 1
include ../../labs/common.mk
.PHONY: sim back back-soc net-ulx3s baud pll sim-ulx3s sim-icesugar skews check FORCE
.SECONDARY:
.DELETE_ON_ERROR:
SEED ?= 1
APP  ?= hello
SKEW ?= 0
SOCB  = $(MAKE) -s -C ../../soc B=$(abspath $(B))
BIT_icesugar = bin
BIT_ulx3s = bit
BIT_tangnano20k = fs

FIRST = rtl/por.sv rtl/first.sv
FILES_soc-icesugar = $(shell python3 -B ../../soc/sim/build.py --list --cpu multi) rtl/por.sv rtl/soc_fpga.sv rtl/first.sv
FILES_soc-ulx3s    = $(shell python3 -B ../../soc/sim/build.py --list -GHAS_ROM=1 -GHAS_LA=1) rtl/por.sv rtl/soc_fpga.sv rtl/first.sv

# 程序和启动 ROM：在 soc/ 里编译，用自己的 build 目录
# 小系统的程序直接进位流，所以把 2048 个字补满，见 fill.py
PROG_soc-icesugar = $(SOCB) hex-$(APP) CPU=multi RAM=8K && $(PY) fill.py $(B)/$(APP).hex 2048
PROG_soc-ulx3s    = $(SOCB) rom image-$(APP) RAM=64K
prog = $(if $(PROG_$(1)),{ $(PROG_$(1)); } > $(B)/prog.log 2>&1 || { cat $(B)/prog.log; exit 1; },true)

# 硬件的源代码、程序、种子、芯片，换了哪一样，位流都要重做。后三样是变量，把它们的值记在文件里，变了才改写
SRC = $(wildcard ../../soc/rtl/*.sv ../../soc/alt/*.sv ../../cpu/sys/rtl/*.sv ../../cpu/common/*.sv ../../cpu/multi/*.sv ../../soc/sw/boot/* ../../soc/sw/lib/* ../../soc/sw/apps/$(APP)/*)
$(B)/app.var:  VALUE = $(APP)
$(B)/seed.var: VALUE = $(SEED) $(ULX)
$(B)/app.var $(B)/seed.var: FORCE | $(B)
	@echo '$(VALUE)' | cmp -s - $@ || echo '$(VALUE)' > $@
$(B)/soc-icesugar.json: $(SRC) $(B)/app.var fill.py
$(B)/soc-ulx3s.json: $(SRC)

# ───────────────────────── iCESugar ─────────────────────────
$(B)/%-icesugar.json: tops/icesugar.sv $(FIRST) rtl/soc_fpga.sv | $(B)
	@$(call prog,$*-icesugar)
	@$(YOSYS) -q -l $(B)/$*-icesugar.log -p 'read_verilog -sv $(if $(filter soc,$*),$(FILES_soc-icesugar),$(FIRST) rtl/soc_stub.sv) $<; chparam -set SOC $(if $(filter soc,$*),1 -set RAM_INIT "$(B)/$(APP).hex",0) $(P) icesugar; synth_ice40 -device u -dsp -top icesugar -json $@'
$(B)/%-icesugar.bin: $(B)/%-icesugar.json tops/icesugar.pcf $(B)/seed.var
	@nextpnr-ice40 --up5k --package sg48 --json $< --pcf tops/icesugar.pcf --asc $(B)/$*-icesugar.asc --seed $(SEED) --log $(B)/$*-icesugar.pnr --quiet > /dev/null 2>&1 || { grep -E "^ERROR|Max freq" $(B)/$*-icesugar.pnr; exit 1; }
	@icepack $(B)/$*-icesugar.asc $@

# ───────────────────────── ULX3S ─────────────────────────
# 85F 换成 ULX=85k。12F 和 25F 是同一种硅片
ULX ?= 25k
$(B)/pll_40.v: | $(B)
	@ecppll -i 25 -o 40 --clkin_name clkin --clkout0_name clkout0 --module pll_40 --file $@ > $(B)/pll.log
$(B)/%-ulx3s.json: tops/ulx3s.sv $(FIRST) rtl/soc_fpga.sv $(B)/pll_40.v | $(B)
	@$(call prog,$*-ulx3s)
	@$(YOSYS) -q -l $(B)/$*-ulx3s.log -p 'read_verilog -sv $(if $(filter soc,$*),$(FILES_soc-ulx3s),$(FIRST) rtl/soc_stub.sv) $(B)/pll_40.v $<; chparam -set SOC $(if $(filter soc,$*),1 -set ROM_INIT "$(B)/boot.hex",0) ulx3s; synth_ecp5 -top ulx3s -json $@'
$(B)/%-ulx3s.bit: $(B)/%-ulx3s.json tops/ulx3s.lpf $(B)/seed.var
	@nextpnr-ecp5 --$(ULX) --package CABGA381 --speed 6 --json $< --lpf tops/ulx3s.lpf --textcfg $(B)/$*-ulx3s.config --seed $(SEED) --log $(B)/$*-ulx3s.pnr --quiet > /dev/null 2>&1 || { grep -E "^ERROR|Max freq" $(B)/$*-ulx3s.pnr; exit 1; }
	@ecppack --compress $(B)/$*-ulx3s.config --bit $@

# ───────────────────────── Tang Nano 20K ─────────────────────────
$(B)/first-tangnano20k.fs: tops/tangnano20k.sv tops/tangnano20k.cst $(FIRST) $(B)/seed.var | $(B)
	@$(YOSYS) -q -l $(B)/first-tangnano20k.log -p 'read_verilog -sv $(FIRST) $<; synth_gowin -family gw2a -top tangnano20k -json $(B)/first-tangnano20k.json'
	@nextpnr-himbaechel --device GW2AR-LV18QN88C8/I7 --vopt family=GW2A-18C --vopt cst=tops/tangnano20k.cst --json $(B)/first-tangnano20k.json --write $(B)/first-tangnano20k.pnr.json --freq 27 --seed $(SEED) --log $(B)/first-tangnano20k.pnr --quiet > /dev/null 2>&1 || { grep -E "^ERROR|Max freq" $(B)/first-tangnano20k.pnr; exit 1; }
	@PYTHONWARNINGS=ignore gowin_pack -d GW2A-18C -o $@ $(B)/first-tangnano20k.pnr.json

define said
	@grep "Max frequency" $(1).pnr | tail -1 | sed -E "s/^(Info|Warning): //"
	@echo "位流 $(2)，$$(wc -c < $(2) | tr -d ' ') 个字节。没有上板试过"
endef
first-icesugar soc-icesugar: %-icesugar: $(B)/%-icesugar.bin
	$(call said,$(B)/$*-icesugar,$<)
first-ulx3s soc-ulx3s: %-ulx3s: $(B)/%-ulx3s.bit
	$(call said,$(B)/$*-ulx3s,$<)
first-tangnano20k: $(B)/first-tangnano20k.fs
	$(call said,$(B)/first-tangnano20k,$<)
synth-soc-icesugar synth-soc-ulx3s: synth-%: $(B)/%.json
	@echo "综合好了：$<"
.PHONY: first-icesugar soc-icesugar first-ulx3s soc-ulx3s first-tangnano20k synth-soc-icesugar synth-soc-ulx3s

# iCESugar 的下载器会冒充一个叫 iCELink 的 U 盘，把 .bin 拷进去就行（写的是 flash）。openFPGALoader 不认得这块板子
ICELINK ?= $(firstword $(wildcard /Volumes/iCELink /media/$(USER)/iCELink /run/media/$(USER)/iCELink))
load-first-icesugar load-soc-icesugar: load-%:
	@test -n "$(ICELINK)" || { echo "没有找到 iCELink 这个盘。板子插上了吗？WSL 里看不见它，在 Windows 里拷"; exit 1; }
	cp $(B)/$*.bin "$(ICELINK)/"
# 不写 -f 就是写 SRAM：马上生效，断电就没了，写坏了拔掉重来
load-%:
	openFPGALoader -b $(word 2,$(subst -, ,$*)) $(if $(FLASH),-f) $(B)/$*.$(BIT_$(word 2,$(subst -, ,$*)))

# 波特率差多少：soc_fpga 自己会算，差过 2% 就不让综合通过。CLK=时钟 BAUD=波特率
CLK  ?= 12000000
BAUD ?= 115200
baud: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(FILES_soc-ulx3s); chparam -set CLK_HZ $(CLK) -set BAUD $(BAUD) soc_fpga; hierarchy -top soc_fpga" > $(B)/baud.log 2>&1; rc=$$?; \
	    grep -m1 -o "BAUD: .*" $(B)/baud.log; [ $$rc -eq 0 ] && echo "$(CLK) Hz 可以跑 $(BAUD) 波特"; exit $$rc

pll: $(B)/pll_40.v
	@cat $(B)/pll.log

# ───────────────────────── 仿真 ─────────────────────────
sim: | $(B)
	$(call iv,$(IVFLAGS) -s tb_first -o $(B)/tb_first.vvp rtl/first.sv tb_first.sv)
	@$(VVP) -n $(B)/tb_first.vvp

# 整块板子。电脑那一头（sim/pc.sv）按真实的时间收发，不看芯片的时钟
VL = $(VERILATOR) --binary --timing -O3 -j 2 -Wno-fatal -Wno-lint -Wno-style -o sim
EXPECT = +expect=../../soc/sw/apps/$(APP)/expect.txt
SIM_ulx3s = sim/ehxplll.sv sim/pc.sv tb_ulx3s.sv
sim-ulx3s: $(B)/pll_40.v
	@$(call prog,soc-ulx3s)
	@$(VL) --top-module tb_ulx3s -Mdir $(B)/v_ulx3s '-GROM_INIT="$(B)/boot.hex"' $(FILES_soc-ulx3s) tops/ulx3s.sv $(B)/pll_40.v $(SIM_ulx3s) > $(B)/v_ulx3s.log 2>&1 || { tail -20 $(B)/v_ulx3s.log; exit 1; }
	@$(B)/v_ulx3s/sim +image=$(B)/$(APP).img $(EXPECT) +skew=$(SKEW)
sim-icesugar: | $(B)
	@$(call prog,soc-icesugar)
	@$(VL) --top-module tb_icesugar -Mdir $(B)/v_icesugar '-GRAM_INIT="$(B)/$(APP).hex"' $(FILES_soc-icesugar) tops/icesugar.sv sim/pc.sv tb_icesugar.sv > $(B)/v_icesugar.log 2>&1 || { tail -20 $(B)/v_icesugar.log; exit 1; }
	@$(B)/v_icesugar/sim $(EXPECT) +skew=$(SKEW)

skews:
	@$(MAKE) -s sim-icesugar > $(B)/skews.log 2>&1 || { cat $(B)/skews.log; exit 1; }
	@for s in -6 -5 -4 -3 3 4 5 6; do \
	    if $(B)/v_icesugar/sim $(EXPECT) +skew=$$s > $(B)/skews.log 2>&1; then r="一字不差"; else r="$$(grep -o '第 .* 个字不对' $(B)/skews.log)"; fi; \
	    case $$s in -*) echo "电脑慢 $${s#-}%  $$r";; *) echo "电脑快 $$s%  $$r";; esac; done

# 同一份顶层、同一套引脚，只把“时钟有多快”改小，免得仿真等一整秒
back: | $(B)
	@rm -f $(B)/first-icesugar.bin $(B)/first-icesugar.json
	@$(MAKE) -s $(B)/first-icesugar.bin P="-set CLK_HZ 230400"
	@iceunpack $(B)/first-icesugar.bin $(B)/back.asc
	@icebox_vlog -p tops/icesugar.pcf -s $(B)/back.asc > $(B)/back.v
	@$(PY) ../cell/show.py tidy $(B)/back.v
	@rm -f $(B)/first-icesugar.bin $(B)/first-icesugar.json
	@$(IVERILOG) -g2012 -DBACK -s tb_first -o $(B)/back.vvp $(B)/back.v tb_first.sv && $(VVP) -n $(B)/back.vvp

# 小系统的位流：处理器、内存里的程序、串口，全部从配置位里读回来。块 RAM 用 Yosys 自带的模型
CELLS = $$(dirname $$(command -v $(YOSYS)))/../share/yosys/ice40/cells_sim.v
back-soc: $(B)/soc-icesugar.bin
	@iceunpack $< $(B)/back_soc.asc
	@icebox_vlog -p tops/icesugar.pcf -s $(B)/back_soc.asc > $(B)/back_soc.v
	@$(PY) ../cell/show.py tidy $(B)/back_soc.v
	@$(if $(FLIP),$(PY) flipram.py $(B)/back_soc.v,true)
	@$(VL) --top-module tb_icesugar -Mdir $(B)/v_back -DBACK -DNO_ICE40_DEFAULT_ASSIGNMENTS $(B)/back_soc.v $(CELLS) sim/pc.sv tb_icesugar.sv > $(B)/v_back.log 2>&1 || { tail -20 $(B)/v_back.log; exit 1; }
	@$(B)/v_back/sim $(EXPECT)

# ULX3S 的位流读不回来：这套工具能把 iCE40 的位流变回 Verilog，ECP5 的还不能。退一步，仿真综合以后的网表。
# 小单元用 Yosys 自带的模型，块 RAM 和 PLL 它没有，用自己写的
LATTICE = $$(dirname $$(command -v $(YOSYS)))/../share/yosys/lattice
net-ulx3s: $(B)/soc-ulx3s.json
	@$(call prog,soc-ulx3s)
	@$(YOSYS) -q -p 'read_json $<; write_verilog -noattr $(B)/net_ulx3s.v'
	@$(if $(FLIP),$(PY) flipram.py $(B)/net_ulx3s.v u_rom,true)
	@$(VL) --top-module tb_ulx3s -Mdir $(B)/v_net -DNET -DNO_INCLUDES -I$(LATTICE) $(LATTICE)/common_sim.vh $(LATTICE)/ccu2c_sim.vh ../soc/ecp5_big.sv $(B)/net_ulx3s.v $(SIM_ulx3s) > $(B)/v_net.log 2>&1 || { tail -20 $(B)/v_net.log; exit 1; }
	@$(B)/v_net/sim +image=$(B)/$(APP).img $(EXPECT)

check: | $(B)
	@$(VERILATOR) $(VLFLAGS) --top-module first rtl/first.sv
	@$(VERILATOR) $(VLFLAGS) --top-module por rtl/por.sv
	@$(MAKE) -s sim
	@$(MAKE) -s back
	@$(MAKE) -s baud CLK=40000000
	@if $(MAKE) -s baud > /dev/null 2>&1; then echo "FAIL  12 MHz 配 115200 应当被拒绝"; exit 1; else echo "拒绝了 12 MHz 配 115200"; fi
	@$(MAKE) -s first-icesugar
	@$(MAKE) -s first-ulx3s
	@$(MAKE) -s first-tangnano20k
	@$(MAKE) -s sim-icesugar
	@$(MAKE) -s sim-ulx3s
	@if $(MAKE) -s sim-ulx3s SKEW=6 > $(B)/skew.log 2>&1; then echo "FAIL  波特率差了 7%，没有发现"; exit 1; else grep -q "^FAIL" $(B)/skew.log && sed -n 's/^FAIL/抓住 /p' $(B)/skew.log; fi
	@$(MAKE) -s back-soc
	@if $(MAKE) -s back-soc FLIP=1 > $(B)/flipram.log 2>&1; then echo "FAIL  程序改错了一位，没有发现"; exit 1; else grep -q "^FAIL" $(B)/flipram.log && sed -n 's/^FAIL/抓住 /p' $(B)/flipram.log; fi
	@$(MAKE) -s net-ulx3s
	@echo "CHECK PASS：fpga/board"
