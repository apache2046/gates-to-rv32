# 整个系统放进 FPGA：综合、数资源、门级仿真、看它在芯片上的样子
#   make synth                综合 ../board/rtl/soc_fpga.sv（SoC 加上电复位），打印每一部分用了多少
#   make rtl                  RTL 仿真：上电，跑 hello，看串口
#   make gate                 门级仿真：同一个测试台，电路换成综合出来的网表；FLIP=1 把网表改错一位
#   make gatex                同上，改用 Icarus：慢得多（几分钟），但是认得 x
#   make place                布局布线一次（大的系统要几分钟），报告用了多少、能跑多快；SEED=2 换一个种子
#   make plan                 把布局的结果画成图
#   make check                除了布局布线和 gatex 以外的全部
# 上面每一条都可以加：CPU=multi 换成多周期处理器，RAMK=8 内存只要 8 KiB，CHIP=up5k 换一种芯片（ecp5-25 up5k）
OWN_CHECK = 1
include ../../labs/common.mk
.PHONY: hex synth parts rtl gate gatex place plan check
.DELETE_ON_ERROR:

CHIP ?= ecp5-25
RAMK ?= 64
APP  ?= hello
SEED ?= 1
SYNTH_ecp5-25 = synth_ecp5
SYNTH_up5k    = synth_ice40 -device u -dsp
PNR_ecp5-25   = nextpnr-ecp5 --25k --package CABGA381 --speed 6 --lpf-allow-unconstrained --freq 50
PNR_up5k      = nextpnr-ice40 --up5k --package sg48 --pcf-allow-unconstrained --freq 12

# 文件清单和 SoC 共用一份 soc/rtl/soc.f，没有装的外设不在里面
RTL  := $(shell python3 -B ../../soc/sim/build.py --list $(if $(CPU),--cpu $(CPU))) ../board/rtl/por.sv ../board/rtl/soc_fpga.sv
TAG   = $(CHIP)$(if $(CPU),_$(CPU))
OUT   = $(B)/$(TAG)
HEX   = $(B)/$(APP)_$(RAMK)k$(CPU).hex
# 仿真时串口每一位只有 16 个周期，不必等真的 115 200 波特
SET   = -set RAM_BYTES $(shell expr $(RAMK) '*' 1024) -set CLK_HZ 25000000 -set BAUD 1562500
CELLS = $$(dirname $$(command -v $(YOSYS)))/../share/yosys/lattice
EXPECT = +expect=../../soc/sw/apps/$(APP)/expect.txt

# 程序：在 soc/ 里编译，用自己的 build 目录，不碰别人的
$(HEX): $(wildcard ../../soc/sw/apps/$(APP)/*.c ../../soc/sw/lib/*) | $(B)
	@$(MAKE) -s -C ../../soc hex-$(APP) RAM=$(RAMK)K CPU=$(CPU) B=$(abspath $(B)) > $(B)/hex.log 2>&1 || { cat $(B)/hex.log; exit 1; }
	@mv $(B)/$(APP).hex $@
hex: $(HEX)

$(OUT).json: $(RTL) $(HEX) | $(B)
	@$(YOSYS) -q -l $(OUT).log -p 'read_verilog -sv $(RTL); chparam $(SET) -set RAM_INIT "$(HEX)" soc_fpga; $(SYNTH_$(CHIP)) -top soc_fpga -json $@; write_verilog -noattr $(OUT)_gate.v; tee -q -o $(OUT).stat stat'

synth: $(OUT).json
	@$(PY) parts.py $<

parts: $(OUT).json
	@$(PY) parts.py $< --json

VL = $(VERILATOR) --binary --timing -O3 -Wno-fatal -Wno-lint -Wno-style --top-module tb_gate -o sim
rtl: $(HEX)
	@$(VL) -Mdir $(B)/v_rtl -DRTL -GRAM_INIT='"$(HEX)"' $(RTL) tb_gate.sv > $(B)/v_rtl.log 2>&1 || { tail -20 $(B)/v_rtl.log; exit 1; }
	@$(B)/v_rtl/sim $(EXPECT) | grep -v "^- " | tee $(B)/rtl.out; grep -q "^PASS" $(B)/rtl.out && ! grep -q FAIL $(B)/rtl.out

# 网表里的 LUT4、触发器、进位、小 RAM 用 Yosys 自带的模型；DP16KD 和乘法器它没有模型，用 ecp5_big.sv
$(B)/run.v: $(OUT).json FORCE
	@cp $(OUT)_gate.v $@
	@$(if $(FLIP),$(PY) ../style/flip.py $@ u_uart.u_tx,true)
FORCE:
gate: $(B)/run.v
	@$(VL) -Mdir $(B)/v_gate -DNO_INCLUDES -I$(CELLS) $(CELLS)/common_sim.vh $(CELLS)/ccu2c_sim.vh ecp5_big.sv $(B)/run.v tb_gate.sv > $(B)/v_gate.log 2>&1 || { tail -20 $(B)/v_gate.log; exit 1; }
	@$(B)/v_gate/sim $(EXPECT) | grep -v "^- " | tee $(B)/gate.out; grep -q "^PASS" $(B)/gate.out && ! grep -q FAIL $(B)/gate.out

gatex: $(B)/run.v
	@$(IVERILOG) -g2012 -DNO_INCLUDES -I $(CELLS) -s tb_gate -o $(B)/gate.vvp $(CELLS)/common_sim.vh $(CELLS)/ccu2c_sim.vh ecp5_big.sv $(B)/run.v tb_gate.sv 2> $(B)/gate.log || { head -20 $(B)/gate.log; exit 1; }
	@$(VVP) -n $(B)/gate.vvp $(EXPECT) | grep -v "finish called" | tee $(B)/gatex.out; grep -q "^PASS" $(B)/gatex.out && ! grep -q FAIL $(B)/gatex.out

$(OUT)_s$(SEED).json: $(OUT).json
	@$(PNR_$(CHIP)) --json $< --seed $(SEED) --timing-allow-fail --write $@ --report $(OUT)_s$(SEED).report --log $(OUT)_s$(SEED).pnr --quiet > /dev/null 2>&1 || { tail -5 $(OUT)_s$(SEED).pnr; exit 1; }
place: $(OUT)_s$(SEED).json
	@$(PY) plan.py $(CHIP) $< --text $(OUT)_s$(SEED).report

plan: $(OUT)_s$(SEED).json
	@$(PY) plan.py $(CHIP) $< -o $(OUT).svg

check: | $(B)
	@$(MAKE) -s synth > $(B)/check.log && tail -1 $(B)/check.log
	@$(MAKE) -s rtl
	@$(MAKE) -s gate
	@if $(MAKE) -s gate FLIP=1 > $(B)/flip.log 2>&1; then echo "FAIL  网表改错了一位，没有发现"; exit 1; else grep -q "^FAIL" $(B)/flip.log && sed -n 's/^FAIL/抓住 /p' $(B)/flip.log; fi
	@echo "CHECK PASS：fpga/soc"
