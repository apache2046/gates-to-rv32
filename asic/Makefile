# asic/ —— 第 17 – 19、21 章：工艺库和标准单元（17）、综合到 sky130 或 55 nm 的 ICsprout55（18）、静态时序分析（19）、上电复位（21）
#   make census              工艺库里有多少单元，各是哪一类
#   make flops               库里的触发器、锁存器、时钟门控单元
#   make cell C=nand2_1      一个单元：面积、引脚、延时表
#   make lef C=nand2_1       它的外形和引脚位置；make spice C=nand2_1  它里面的晶体管
#   make corners C=dfxtp_1   同一个单元在三个工艺角下的数字
#   make synth TOP=alu       把一个设计综合成标准单元。TOP：alu regfile regfile_latch rv32_single rv32_pipe rv32_core ram1k por
#       CORNER=tt|ss|ff        用哪个工艺角的库（默认 tt）      DETAIL=1  列出最长路径上的每一级
#   make sram                开源的 SRAM 硬宏有多大（sky130）
#   make sim-rflatch         锁存器版寄存器堆的仿真（Icarus）
#   make check               上面几样各跑一遍（sky130）；make check-ics55  ICsprout55 的几样
#   以上都可以加 PDK=ics55，换成 ICsprout55（单元名也换成它的，比如 C=NAND2X1、C=DFFQX1）
# 先要有工艺库：在课程根目录运行 python3 tools/setup.py --pdk（sky130）、python3 tools/setup.py --ics55（ICsprout55）
ROOT := $(abspath ..)

empty :=
space := $(empty) $(empty)
LOCALBIN := $(wildcard $(ROOT)/.tools/oss-cad-suite/bin)
ifneq ($(strip $(LOCALBIN)),)
export PATH := $(subst $(space),:,$(strip $(LOCALBIN))):$(PATH)
endif

YOSYS ?= yosys
PY    ?= python3 -B
B     := build

PDK    ?= sky130
CORNER ?= tt
ifeq ($(PDK),ics55)
# ICsprout55：9T 标准阈值（SVT）库；三个工艺角 1.2 V 25 °C / 1.08 V 125 °C / 1.32 V −40 °C
PDKDIR     := $(ROOT)/.tools/pdk/icsprout55
LIBNAME_tt := ICsprout55_9TSVT_tt_v1p2_25c_basic_nldm
LIBNAME_ss := ICsprout55_9TSVT_ss_v1p08_125c_basic_nldm
LIBNAME_ff := ICsprout55_9TSVT_ff_v1p32_-40c_basic_nldm
LIB        := $(PDKDIR)/liberty/$(LIBNAME_$(CORNER)).lib
SETUP      := python3 tools/setup.py --ics55
# 时钟树用的（CLK*、CKGT*）、修保持时间用的延迟单元（DEL*），以及库里已标了 dont_use 的 G* 单元
DONT       := -dont_use CLK* -dont_use CKGT* -dont_use DEL* -dont_use G*
CONSTR     := ics55.constr
TIE        := -hicell TIEHIX1_9TSVT Y -locell TIELOX1_9TSVT Y
C          ?= NAND2X1
LATCHMAP   := latch_map_ics55.v
PDKTAG     := _ics55
else
PDKDIR     := $(ROOT)/.tools/pdk/sky130_fd_sc_hd
LIBNAME_tt := sky130_fd_sc_hd__tt_025C_1v80
LIBNAME_ss := sky130_fd_sc_hd__ss_100C_1v60
LIBNAME_ff := sky130_fd_sc_hd__ff_n40C_1v95
LIB        := $(PDKDIR)/timing/$(LIBNAME_$(CORNER)).lib
SETUP      := python3 tools/setup.py --pdk
# 不让综合拿来当普通逻辑用的单元：低功耗设计专用的（lpflow_*）和时钟树专用的（clk*）
DONT       := -dont_use sky130_fd_sc_hd__lpflow* -dont_use sky130_fd_sc_hd__clk*
CONSTR     := sky130.constr
TIE        := -hicell sky130_fd_sc_hd__conb_1 HI -locell sky130_fd_sc_hd__conb_1 LO
C          ?= nand2_1
LATCHMAP   := latch_map.v
PDKTAG     :=
endif
PDKARG := --pdk $(PDK)
# 交给 ABC 的目标延迟（ps）。故意定得够不着，让它尽量往快里做
TARGET ?= 1000

# ── 可以综合的几个设计 ──
CPU  := $(ROOT)/cpu/rtl
CORE := $(CPU)/alu_pkg.sv $(CPU)/rv_pkg.sv $(CPU)/alu.sv $(CPU)/regfile.sv $(CPU)/decoder.sv $(CPU)/lsu.sv
TOP  ?= alu
SRC_alu         := $(CPU)/alu_pkg.sv $(CPU)/alu.sv
SRC_regfile     := $(CPU)/regfile.sv
SRC_rv32_single := $(CORE) $(CPU)/rv32_single.sv $(ROOT)/cpu/tb/core_top.sv
SRC_rv32_pipe   := $(CORE) $(CPU)/rv32_pipe.sv $(ROOT)/cpu/tb/core_top.sv
SRC_rv32_core   := $(CORE) $(CPU)/csr.sv $(CPU)/rv32_core.sv $(ROOT)/cpu/tb/core_top.sv
SRC_ram1k       := $(ROOT)/soc/rtl/ram.sv
SRC_por         := por.sv
SRC_regfile_latch := regfile_latch.sv
# 第 19 章“重定时与借时间”：同一段逻辑的三种安排（borrow.sv）。锁存器版要把通用锁存器换成库里的单元
SRC_pipe_ff     := borrow.sv
SRC_pipe_rt     := borrow.sv
SRC_pipe_latch  := borrow.sv
YTOP_pipe_ff    := pipe_ff
YTOP_pipe_rt    := pipe_rt
YTOP_pipe_latch := pipe_latch
MAP_pipe_latch  := techmap -map $(LATCHMAP);
YTOP_alu := alu
YTOP_regfile := regfile
YTOP_rv32_single := core_top
YTOP_rv32_pipe := core_top
YTOP_rv32_core := core_top
YTOP_ram1k := ram
YTOP_por := por
YTOP_regfile_latch := regfile_latch
DEFS_rv32_single := -DCORE=rv32_single
DEFS_rv32_pipe   := -DCORE=rv32_pipe
# FWD=early：rv32_core 的转发选择信号提前一拍在 ID 段算好（宏 CORE_EARLY_FWD，第 19 章）
FWD ?=
DEFS_rv32_core   := -DCORE=rv32_core -DPIPE_TRAPS $(if $(filter early,$(FWD)),-DCORE_EARLY_FWD,)
# 锁存器版寄存器堆：时钟门控直接用库里的单元（先把库读进来当黑盒），锁存器用 latch_map.v 换成库里的锁存器
DEFS_regfile_latch := $(if $(filter ics55,$(PDK)),-DICS55,-DSKY130)
PRE_regfile_latch  := read_liberty -lib $(LIB);
MAP_regfile_latch  := techmap -map $(LATCHMAP);
# ram1k：第 15 章的 RAM，缩到 256 个字（1 KiB），看“用触发器搭存储器”要多大
PRE_ram1k := chparam -set WORDS 256 ram;

# 加法、减法、比较里的进位链怎么搭：默认是 Yosys 的行波进位；ADDER=ks 换成 Kogge-Stone 并行前缀（第 4 章）
ADDER ?=
ifeq ($(ADDER),ks)
SYNTH := synth -top $(YTOP_$(TOP)) -flatten -run :fine; techmap -map +/techmap.v -map +/choices/kogge-stone.v; synth -top $(YTOP_$(TOP)) -flatten -run fine:;
ADDERTAG := _ks
else
SYNTH := synth -top $(YTOP_$(TOP)) -flatten;
ADDERTAG :=
endif
TAG := $(TOP)_$(CORNER)$(PDKTAG)$(ADDERTAG)$(if $(filter early,$(FWD)),_ef,)$(if $(filter-out 1000,$(TARGET)),_d$(TARGET),)

.PHONY: FORCE census flops cell lef spice corners synth sta sram sim-rflatch check check-ics55 check-sta clean
.SECONDARY:

$(B):
	@mkdir -p $(B)

$(LIB):
	@echo "没有找到工艺库 $(LIB)"; echo "请先在课程根目录运行：$(SETUP)"; false

# ── 看工艺库 ──
census: $(LIB)
	@$(PY) $(ROOT)/tools/libview.py census $(CORNER) $(PDKARG)
flops: $(LIB)
	@$(PY) $(ROOT)/tools/libview.py seq $(CORNER) $(PDKARG)
cell: $(LIB)
	@$(PY) $(ROOT)/tools/libview.py cell $(C) $(CORNER) $(PDKARG)
corners: $(LIB)
	@$(PY) $(ROOT)/tools/libview.py corners $(C) $(PDKARG)
lef: $(LIB)
	@$(PY) $(ROOT)/tools/lefview.py lef $(C) $(PDKARG)
spice: $(LIB)
	@$(PY) $(ROOT)/tools/lefview.py spice $(C) $(PDKARG)
tech: $(LIB)
	@$(PY) $(ROOT)/tools/lefview.py tech $(PDKARG)

# ── 综合到标准单元 ──
#   synth        RTL → 和工艺无关的门、触发器
#   dfflibmap    触发器 → 库里的触发器单元
#   abc          组合逻辑 → 库里的门，并报告最长的路径
#   stat         统计每种单元的个数和面积
#   然后写出门级网表 $(B)/$(TAG).v，给静态时序分析（make sta）用：常数接到库里的 tie 单元上，
#   触发器按它驱动的寄存器改名（rename -wire），时序报告里就能看到 RTL 里的寄存器名
$(B)/$(TAG).log: $(LIB) FORCE | $(B)
	@$(YOSYS) -q -l $@ -p "read_verilog -sv $(DEFS_$(TOP)) $(SRC_$(TOP)); $(PRE_$(TOP)) $(SYNTH) $(MAP_$(TOP)) dfflibmap -liberty $(LIB) $(DONT); abc -liberty $(LIB) -constr $(CONSTR) -D $(TARGET) $(DONT); opt_clean; tee -o $(B)/$(TAG).stat stat -liberty $(LIB); setundef -zero; hilomap $(TIE); rename -wire -suffix _reg; write_verilog -noattr -noexpr -nohex -nodec $(B)/$(TAG).v"

synth: $(B)/$(TAG).log
	@$(PY) $(ROOT)/tools/asicsum.py $(B)/$(TAG).log $(B)/$(TAG).stat --name $(TOP) --corner $(CORNER) $(PDKARG) $(if $(DETAIL),--path,) $(SUMFLAGS)

# ── 静态时序分析（OpenSTA；先运行 python3 tools/build_sta.py）──
#   make sta TOP=rv32_core PERIOD=10    时钟周期 PERIOD ns；约束在 core.sdc
#       DETAIL=1  最慢的路径一级一级列出来    HOLD=1  再查保持时间    IN_DELAY=  输入端口的延迟（ns）
#       RAW=1     附上 OpenSTA 自己的报告原文
PERIOD   ?= 10
IN_DELAY ?= 0
PATHS    ?= 8
sta: $(B)/$(TAG).log
	@$(PY) $(ROOT)/tools/starun.py $(B)/$(TAG).v --top $(YTOP_$(TOP)) --period $(PERIOD) --in-delay $(IN_DELAY) --corner $(CORNER) $(PDKARG) \
		--paths $(PATHS) --rtl "$(SRC_$(TOP))" $(if $(DETAIL),--detail,) $(if $(HOLD),--hold,) $(if $(RAW),--raw,) $(SUMFLAGS)

# 换进位链之后功能还一样吗：Yosys 的 equiv_opt 把替换前后的两份电路逐点比较，证明它们等价。
# KSMAP=ks_wrong.v 换成一份故意写错的 Kogge-Stone，看看这个检查能不能发现
KSMAP ?= +/choices/kogge-stone.v
equiv-ks: | $(B)
	@$(YOSYS) -q -l $(B)/equiv_ks_$(TOP).log -p "read_verilog -sv $(DEFS_$(TOP)) $(SRC_$(TOP)); $(PRE_$(TOP)) synth -top $(YTOP_$(TOP)) -flatten -run :fine; memory_map; opt -fast; equiv_opt -assert techmap -map +/techmap.v -map $(KSMAP)" > /dev/null 2>&1; \
	rc=$$?; grep -E "unproven \\\$$equiv cells in module|are proven and|successfully proven|ERROR" $(B)/equiv_ks_$(TOP).log; exit $$rc

sram:
	@$(PY) $(ROOT)/tools/sramsum.py $(SUMFLAGS)

sim-rflatch: | $(B)
	@iverilog -g2012 -Wall -Wno-timescale -s tb_regfile_latch -o $(B)/tb_regfile_latch.vvp regfile_latch.sv tb_regfile_latch.sv
	@vvp -n $(B)/tb_regfile_latch.vvp | grep -v "finish called"

# borrow.sv 的三种安排功能相同吗（Icarus）
sim-borrow: | $(B)
	@iverilog -g2012 -Wall -Wno-timescale -s tb_borrow -o $(B)/tb_borrow.vvp borrow.sv tb_borrow.sv
	@vvp -n $(B)/tb_borrow.vvp | grep -v "finish called"

# 综合时 Yosys 对“触发器的初值”说了什么（第 21 章：流片的设计不能靠初值）
initlog: $(B)/$(TAG).log
	@grep -i -E "init" $(B)/$(TAG).log | sort -u | head -n 8

check: $(LIB)
	@$(MAKE) -s census > /dev/null && echo "PASS  census"
	@$(MAKE) -s flops > /dev/null && echo "PASS  flops"
	@$(MAKE) -s cell C=nand2_1 > /dev/null && $(MAKE) -s corners C=dfxtp_1 > /dev/null && echo "PASS  cell / corners"
	@$(MAKE) -s lef C=nand2_1 > /dev/null && $(MAKE) -s spice C=dfxtp_1 > /dev/null && echo "PASS  lef / spice"
	@$(MAKE) -s synth TOP=alu | grep -q "最长的组合路径" && echo "PASS  synth alu"
	@$(MAKE) -s synth TOP=rv32_pipe | grep -q "其中时序单元" && echo "PASS  synth rv32_pipe"
	@$(MAKE) -s synth TOP=regfile_latch | grep -q "dlxtp" && echo "PASS  synth regfile_latch"
	@$(MAKE) -s sim-rflatch | grep -q "PASS" && echo "PASS  sim-rflatch"
	@$(MAKE) -s sim-borrow | grep -q "PASS" && echo "PASS  sim-borrow"
	@$(MAKE) -s sram > /dev/null && echo "PASS  sram"
	@echo "CHECK PASS：asic"

# 静态时序分析：要先 python3 tools/build_sta.py
check-sta:
	@$(MAKE) -s sta TOP=rv32_core PERIOD=10 | grep -q "最慢的路径：mem_wb.rd" && echo "PASS  sta rv32_core"
	@$(MAKE) -s sta TOP=rv32_core PERIOD=4 | grep -q "不满足" && echo "PASS  sta 违例能报出来"
	@$(MAKE) -s sta TOP=alu PERIOD=10 | grep -q "最差余量" && echo "PASS  sta alu"
	@$(MAKE) -s sta TOP=rv32_core PERIOD=10 FWD=early | grep -q "最慢的路径：mem_wb.wb_data" && echo "PASS  sta rv32_core FWD=early"
	@$(MAKE) -s sta TOP=pipe_ff PERIOD=10 | grep -q "不满足" && echo "PASS  sta pipe_ff（不满足）"
	@$(MAKE) -s sta TOP=pipe_rt PERIOD=10 | grep -q "，满足" && echo "PASS  sta pipe_rt"
	@$(MAKE) -s sta TOP=pipe_latch PERIOD=10 | grep -q "借了下一段的时间" && echo "PASS  sta pipe_latch（借时间）"
	@$(MAKE) -s equiv-ks TOP=alu | grep -q "successfully proven" && echo "PASS  equiv-ks alu"
	@if $(MAKE) -s equiv-ks TOP=alu KSMAP=ks_wrong.v > /dev/null 2>&1; then echo "FAIL  equiv-ks 没发现写错的进位链"; false; \
	 else echo "PASS  equiv-ks 能发现写错的进位链"; fi
	@echo "CHECK PASS：asic sta"

check-ics55:
	@$(MAKE) -s PDK=ics55 census | grep -q "单元总数  719" && echo "PASS  ics55 census"
	@$(MAKE) -s PDK=ics55 corners C=DFFQX1 > /dev/null && echo "PASS  ics55 corners"
	@$(MAKE) -s PDK=ics55 lef C=NAND2X1 > /dev/null && $(MAKE) -s PDK=ics55 spice C=DFFQX1 | grep -q "晶体管 24 个" && echo "PASS  ics55 lef / spice"
	@$(MAKE) -s PDK=ics55 synth TOP=alu | grep -q "最长的组合路径" && echo "PASS  ics55 synth alu"
	@$(MAKE) -s PDK=ics55 synth TOP=regfile_latch | grep -q "LATQ" && echo "PASS  ics55 synth regfile_latch"
	@echo "CHECK PASS：asic ics55"

clean:
	rm -rf $(B)

FORCE:
