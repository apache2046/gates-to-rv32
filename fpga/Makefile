# fpga/ —— 第 16 章：综合、布局布线与时序
#   make synth                Yosys 综合 SoC，统计用了哪些单元
#   make pnr                  nextpnr 布局布线，报告资源、最高频率、最慢的路径
#   make timing               再看一遍上次布线的时序（加 PATH_DETAIL=1 列出路径途经的信号）
#   make bit                  生成位流 build/top.bit
#   make gatesim              门级仿真：在综合后的网表上运行 hello
#   make fmax CORE=rv32_pipe  只量一个处理器核本身能跑多快（不带块 RAM）
#   make clean
# 可调：PROG=blink（装进 RAM 的程序）  FREQ=25（要求的时钟频率，MHz）  SEED=1（布局的随机种子）
#       RAM_SYNC=1（块 RAM 的接法，见第 16 章）
ROOT := $(abspath ..)

empty :=
space := $(empty) $(empty)
LOCALBIN := $(wildcard $(ROOT)/.tools/oss-cad-suite/bin)
ifneq ($(strip $(LOCALBIN)),)
export PATH := $(subst $(space),:,$(strip $(LOCALBIN))):$(PATH)
endif

YOSYS   ?= yosys
NEXTPNR ?= nextpnr-ecp5
ECPPACK ?= ecppack
PY      ?= python3 -B
B       := build

PROG     ?= blink
FREQ     ?= 25
SEED     ?= 1
RAM_SYNC ?= 0
# 器件：Lattice ECP5 LFE5U-25F，381 脚 BGA 封装
DEVICE  := --25k --package CABGA381
LPF     ?= ulx3s.lpf

CPU := $(ROOT)/cpu/rtl
SOC := $(ROOT)/soc/rtl
RTL := $(CPU)/alu_pkg.sv $(CPU)/rv_pkg.sv $(CPU)/alu.sv $(CPU)/regfile.sv $(CPU)/decoder.sv $(CPU)/lsu.sv $(CPU)/csr.sv $(CPU)/rv32_core.sv \
       $(SOC)/ram.sv $(SOC)/uart_tx.sv $(SOC)/timer.sv $(SOC)/soc.sv top.sv
TAG := $(PROG)_s$(RAM_SYNC)$(if $(RAM_WORDS),_w$(RAM_WORDS),)$(if $(PRECISE),_p$(PRECISE),)_seed$(SEED)

.PHONY: FORCE synth pnr timing bit fmax gatesim memlog clean
.SECONDARY:

$(B):
	@mkdir -p $(B)

# 要装进块 RAM 的程序：用第 15 章的工程编译
$(B)/$(PROG).hex: FORCE | $(B)
	@$(MAKE) -s -C $(ROOT)/soc sw-$(PROG) > /dev/null
	@cp $(ROOT)/soc/build/$(PROG).hex $@

# ── 综合：RTL → 这块 FPGA 上有的单元（LUT4、触发器、进位链、块 RAM）──
$(B)/$(TAG).json: $(B)/$(PROG).hex FORCE
	@$(YOSYS) -q -l $(B)/$(TAG).synth.log -p "read_verilog -sv $(RTL); chparam -set RAM_INIT \"$(B)/$(PROG).hex\" -set RAM_SYNC $(RAM_SYNC) $(if $(RAM_WORDS),-set RAM_WORDS $(RAM_WORDS),) top; $(if $(PRECISE),chparam -set PRECISE_USES $(PRECISE) rv32_core;,) synth_ecp5 -top top -json $@; tee -o $(B)/$(TAG).stat stat"

synth: $(B)/$(TAG).json
	@grep -E "^ +[0-9]+ +(cells|LUT4|TRELLIS_FF|CCU2C|DP16KD|TRELLIS_DPR16X4|PFUMX|L6MUX21)$$" $(B)/$(TAG).stat

# ── 布局布线：给每个单元找位置，把线连上，然后算每条路径的延迟 ──
$(B)/$(TAG).config: $(B)/$(TAG).json $(LPF)
	@$(NEXTPNR) $(DEVICE) --json $< --lpf $(LPF) --freq $(FREQ) --seed $(SEED) --textcfg $@ --report $(B)/$(TAG).report.json -q -l $(B)/$(TAG).pnr.log || (grep -E "ERROR" $(B)/$(TAG).pnr.log; false)

pnr: $(B)/$(TAG).config
	@$(PY) $(ROOT)/tools/pnrsum.py $(B)/$(TAG).report.json $(if $(PATH_DETAIL),--path,) $(PNRFLAGS)

timing:
	@$(PY) $(ROOT)/tools/pnrsum.py $(B)/$(TAG).report.json $(if $(PATH_DETAIL),--path,) $(PNRFLAGS)

# ── 位流：可以下载到板子上的文件 ──
bit: $(B)/$(TAG).config
	@$(ECPPACK) --compress $< $(B)/top.bit
	@ls -l $(B)/top.bit | awk '{print "build/top.bit：" $$5 " 字节"}'

# ── 门级仿真：综合出来的网表 + 各种 FPGA 单元的仿真模型，再跑一遍程序 ──
# Yosys 自带的 ECP5 仿真库里没有块 RAM（DP16KD）的行为模型，所以这里把 RAM 缩到 1 KiB 并且不许用块 RAM（-nobram），
# 让它落到有模型的分布式 RAM 上；串口也调快，免得等。除此之外，走的是和 make synth 一样的综合流程。
DATDIR := $(shell $(YOSYS)-config --datdir 2>/dev/null)
GATE_PROG ?= hello
gatesim: | $(B)
	@$(MAKE) -s -C $(ROOT)/soc sw-$(GATE_PROG) > /dev/null
	@cp $(ROOT)/soc/build/$(GATE_PROG).hex $(B)/gate.hex
	@$(YOSYS) -q -l $(B)/gate.synth.log -p "read_verilog -sv $(RTL); chparam -set RAM_INIT \"$(B)/gate.hex\" -set RAM_WORDS 256 -set CLKS_PER_BIT 4 top; synth_ecp5 -nobram -top top; tee -o $(B)/gate.stat stat; write_verilog -noattr $(B)/gate.v"
	@grep -E "^ +[0-9]+ +(cells|LUT4|TRELLIS_FF|TRELLIS_DPR16X4)$$" $(B)/gate.stat
	@iverilog -g2012 -I $(DATDIR)/ecp5 -s tb_gate -o $(B)/gate.vvp $(B)/gate.v tb_gate.sv $(DATDIR)/ecp5/cells_sim.v > $(B)/gate.iv.log 2>&1 || (cat $(B)/gate.iv.log; false)
	@vvp -n $(B)/gate.vvp $(PLUS) | grep -v 'finish called'

# ── 只量处理器核：核 + 64 个字的小存储器（cpu/tb/depth_top.sv），不接引脚 ──
# 目标定在一个够不着的 100 MHz，让工具尽力而为，看最后能到多少
CORE ?= rv32_pipe
CORE_RTL := $(CPU)/alu_pkg.sv $(CPU)/rv_pkg.sv $(CPU)/alu.sv $(CPU)/regfile.sv $(CPU)/decoder.sv $(CPU)/lsu.sv $(if $(filter rv32_core,$(CORE)),$(CPU)/csr.sv,) $(CPU)/$(CORE).sv $(ROOT)/cpu/tb/depth_top.sv
fmax: | $(B)
	@$(YOSYS) -q -l $(B)/core_$(CORE).synth.log -p "read_verilog -sv -DCORE=$(CORE) $(if $(filter rv32_core,$(CORE)),-DPIPE_TRAPS,) $(CORE_RTL); synth_ecp5 -top depth_top -json $(B)/core_$(CORE).json"
	@$(NEXTPNR) $(DEVICE) --json $(B)/core_$(CORE).json --lpf-allow-unconstrained --freq 100 --timing-allow-fail --seed $(SEED) --report $(B)/core_$(CORE).report.json -q -l $(B)/core_$(CORE).pnr.log 2> /dev/null
	@$(PY) $(ROOT)/tools/pnrsum.py $(B)/core_$(CORE).report.json --nolimit $(if $(PATH_DETAIL),--path,) $(PNRFLAGS)

# 综合日志里，Yosys 处理存储器的那几行（它把哪些触发器并进了存储器）
memlog:
	@grep -A 16 "Executing MEMORY_DFF" $(B)/$(TAG).synth.log | grep -E "Checking|merg|no output"

clean:
	rm -rf $(B)

FORCE:
