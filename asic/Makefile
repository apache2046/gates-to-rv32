# asic/：工艺库、标准单元和综合。“芯片的一生与工艺库”“综合到标准单元”两章用这里；gds/、spice/、power/、dft/、sta/ 各有自己的 Makefile。
#
# 看工艺库（C= 单元名，写短名就行）
#   make census               库里有多少单元，各是哪一类        make flops          触发器、锁存器、时钟门控单元一览
#   make cell C=nand2_1       面积、引脚、延迟表                make text C=nand2_1  它在 .lib 里的原文
#   make delay C=nand2_1 SLEW=0.1 LOAD=0.01   查延迟表并插值，一步步写出来（ns、pF；ARC=A:Y EDGE=rise 可选）
#   make lef C=nand2_1        外形和引脚位置                    make spice C=nand2_1 里面的晶体管
#   make corners C=dfxtp_1    三个工艺角下的数字                make tech           每层金属的线宽和间距（ics55、ihp）
# 综合（TOP= 设计名，登记在 designs.txt；make list 列出全部）
#   make synth TOP=alu        综合成标准单元：面积、用了哪些单元、最长的路径
#   make script TOP=alu       看它运行的 Yosys 脚本             make net TOP=alu      看门级网表里的头几个单元；FIND="regs[0][5]" 只看接着这根线的
#   make steps TOP=alu        综合的每一步之后，面积和延迟各是多少
#   make menu TOP=alu         允许用的单元从一种加到全部，面积和延迟怎样变
#   make allcorners TOP=core_trap   同一份网表在三个工艺角下各算一遍时序；加 MIN_MHZ=50 和下限比
#   make tree TOP=core_single 每个模块占多少面积
#   make table DESIGNS="alu regfile"    几个设计排成一张表（不写 DESIGNS 就是全部处理器）
#   make equiv TOP=alu        证明网表和 RTL 是同一个电路；加 BREAK=1 先故意改坏一个单元
#   make sram                 开源的 SRAM 硬宏有多大；make sramfit KIB=64 MAX_MM2=2   拼出 64 KiB 要多少面积，够不够
#   make memcost              16 – 256 个字的存储器，用触发器、时钟门控、锁存器各要多大（15 次综合，要等一阵）
#   make ports                32 × 32 位的寄存器堆，端口从 1 读 1 写加到 8 读 4 写
#   make limit TOP=core_trap CORNER=ss RECIPE=speed MIN_MHZ=50 MAX_AREA=120000   综合完和指标比
# 综合的开关：RECIPE=speed 图快  TARGET=2000 目标延迟（ps）  ADDER=ks|sklansky|han-carlson  ICG=1 时钟门控  ENFLOP=1 用自带使能的触发器
#             ONLY="nand2 nor2" 组合逻辑只许用这些
#             SET="WORDS=64" 改参数  CELLS=1 列出全部单元  DETAIL=1 列出最长路径  FRESH=1 不用上次的结果
# 以上都可以加 PDK=ics55 或 PDK=ihp 换工艺库（单元名也要换成它的：C=NAND2X1），加 CORNER=ss|ff 换工艺角
# 其他
#   make sim-regfile_latch | sim-ram_ff | sim-ram_latch | sim-rf_ports    这几个小设计的仿真；ICGCELL=bugs/icg_and.sv 换一个写错的时钟门控
#   make trace                需求追踪：spec/ 里每一条需求有没有对应的检查
#   make ex-名字              检查练习；加 SOL=1 检查参考答案       make check    全部检查一遍
# 第一次用先下载工艺库，在课程根目录运行：python3 tools/setup.py --pdk（sky130）、--ics55（55 nm）、--ihp（IHP）
OWN_CHECK = 1
EX        = nor2 prd nldm dpw leanpipe absdiff slimalu
include ../labs/common.mk

# PDK 这个名字别的芯片工具也用；从环境变量里来的不算数，只认命令行上写的
ifeq ($(origin PDK),environment)
PDK := sky130
endif
PDK    ?= sky130
CORNER ?= tt
TOP    ?= alu
C      ?= $(if $(filter ics55,$(PDK)),NAND2X1,nand2_1)

LV    = @$(PY) $(ROOT)/tools/libview.py
LF    = @$(PY) $(ROOT)/tools/lefview.py
AS    = @$(PY) $(ROOT)/tools/asic.py
KNOBS = --pdk $(PDK) --corner $(CORNER) $(if $(RECIPE),--recipe $(RECIPE)) $(if $(TARGET),--target $(TARGET)) $(if $(ADDER),--adder $(ADDER)) $(if $(ICG),--icg) $(if $(ENFLOP),--enflop) \
        $(if $(ONLY),--only "$(ONLY)") $(foreach s,$(SET),--set $(s)) $(if $(CELLS),--cells) $(if $(DETAIL),--path) $(if $(FRESH),--fresh)

.PHONY: census flops cell text delay corners lef spice tech list synth script net steps menu allcorners tree table equiv limit sram sramfit memcost ports trace

# ── 看工艺库 ──
census:  ; $(LV) census $(CORNER) --pdk $(PDK)
flops:   ; $(LV) seq $(CORNER) --pdk $(PDK)
cell:    ; $(LV) cell $(C) $(CORNER) --pdk $(PDK)
text:    ; $(LV) text $(C) $(CORNER) --pdk $(PDK)
delay:   ; $(LV) delay $(C) $(CORNER) --pdk $(PDK) $(if $(SLEW),--slew $(SLEW)) $(if $(LOAD),--load $(LOAD)) $(if $(ARC),--arc $(ARC)) $(if $(EDGE),--edge $(EDGE))
corners: ; $(LV) corners $(C) --pdk $(PDK) $(if $(SLEW),--slew $(SLEW)) $(if $(LOAD),--load $(LOAD))
lef:     ; $(LF) lef $(C) --pdk $(PDK)
spice:   ; $(LF) spice $(C) --pdk $(PDK)
tech:    ; $(LF) tech --pdk $(PDK)

# ── 综合 ──
CORES   := core_single core_multi core_pipe core_trap core_sys core_dual core_ooo
DESIGNS ?= $(CORES)
list:    ; $(AS) list
synth:   ; $(AS) synth $(TOP) $(KNOBS)
script:  ; $(AS) script $(TOP) $(KNOBS)
net:     ; $(AS) net $(TOP) $(KNOBS) --count $(or $(N),4) $(if $(FIND),--find "$(FIND)")
steps:   ; $(AS) steps $(TOP) $(KNOBS)
menu:    ; $(AS) menu $(TOP) $(KNOBS)
allcorners: ; $(AS) corners $(TOP) $(KNOBS) $(if $(MIN_MHZ),--min-mhz $(MIN_MHZ))
tree:    ; $(AS) tree $(TOP) $(KNOBS)
table:   ; $(AS) compare $(DESIGNS) $(KNOBS)
equiv:   ; $(AS) equiv $(TOP) $(KNOBS) $(if $(BREAK),--break)
limit:   ; $(AS) synth $(TOP) $(KNOBS) $(if $(MIN_MHZ),--min-mhz $(MIN_MHZ)) $(if $(MAX_AREA),--max-area $(MAX_AREA))
sram:    ; $(AS) sram --pdk $(PDK)
memcost: ; $(AS) memcost $(KNOBS)
ports:   ; $(AS) ports $(KNOBS)
sramfit: ; $(AS) sram --pdk $(PDK) --kib $(or $(KIB),64) $(if $(MAX_MM2),--max-mm2 $(MAX_MM2))

# ── 需求追踪 ──  VPLAN= 换一份验证计划；RUN=1 把计划里的命令真的跑一遍
trace:   ; @$(PY) spec/trace.py $(if $(VPLAN),--vplan $(VPLAN)) $(if $(RUN),--run)

# ── 仿真 ──
ICGCELL ?= rtl/icg.sv
sim-regfile_latch: | $(B)
	$(call iv,$(IVFLAGS) -s tb_regfile_latch -o $(B)/tb_regfile_latch.vvp $(ROOT)/cpu/common/regfile.sv $(ICGCELL) rtl/regfile_latch.sv tb/tb_regfile_latch.sv)
	@$(VVP) -n $(B)/tb_regfile_latch.vvp $(PLUS)
sim-ram_ff sim-ram_latch: sim-ram_%: | $(B)
	$(call iv,$(IVFLAGS) -DRAM=ram_$* -s tb_ram -o $(B)/tb_ram_$*.vvp $(ICGCELL) rtl/ram_$*.sv tb/tb_ram.sv)
	@$(VVP) -n $(B)/tb_ram_$*.vvp
sim-rf_ports: | $(B)
	$(call iv,$(IVFLAGS) -s tb_rf_ports -o $(B)/tb_rf_ports.vvp rtl/rf_ports.sv tb/tb_rf_ports.sv)
	@$(VVP) -n $(B)/tb_rf_ports.vvp

# ── 练习 ──
ex-nor2: | $(B)
	@$(PY) ex/tb_nor2.py $(EXDIR)/nor2.spice
ex-nldm: | $(B)
	@$(PY) ex/tb_nldm.py $(EXDIR)/nldm.py
ex-dpw: | $(B)
	@$(PY) ex/tb_dpw.py $(EXDIR)/dpw.py
ex-prd: | $(B)
	@$(PY) spec/trace.py --lint $(EXDIR)/prd.txt
# 面积题：先证明功能没有变，再比面积（µm²，sky130）。SOL=1 V=2 检查第二种解法 sol/absdiff2.sv
ex-leanpipe: | $(B)
	@$(PY) ex/tb_area.py leanpipe --file $(EXDIR)/leanpipe.sv --sim ex/tb_leanpipe.sv --icg --top leanpipe --limit 2150
ex-absdiff: | $(B)
	@$(PY) ex/tb_area.py absdiff --file $(EXDIR)/absdiff$(V).sv --ref ex/absdiff_ref.sv --top absdiff --limit 1920
ex-slimalu: | $(B)
	@$(PY) ex/tb_area.py slimalu --file $(EXDIR)/slimalu.sv --ref $(ROOT)/cpu/common/alu.sv --top alu --limit 4750 --extra $(ROOT)/cpu/common/alu_pkg.sv

# ── 全部检查 ──  ok：输出里要有这句话；bad：故意弄坏或者定一个够不着的指标，必须报错。check-more 要三个工艺库都装好
ok   = @$(MAKE) -s $(1) > $(B)/check.log 2>&1 && grep -qE $(2) $(B)/check.log && echo "PASS  $(1)" || { cat $(B)/check.log; echo "FAIL  $(1)"; exit 1; }
bad  = @if $(MAKE) -s $(1) > $(B)/check.log 2>&1; then echo "FAIL  $(1) 应当报错，却通过了"; exit 1; else echo "PASS  $(1) 报出了错误"; fi
.PHONY: check-libs check-synth check-sims check-more
check: check-libs check-synth check-sims solutions
	@echo "CHECK PASS：asic"
check-libs: | $(B)
	$(call ok,census,"单元总数  428")
	$(call ok,flops,"触发器 22 种")
	$(call ok,cell C=nand2_1,"3\.7536")
	$(call ok,delay C=nand2_1 SLEW=0.1 LOAD=0.01,"延迟 123\.4 ps")
	$(call ok,corners C=dfxtp_1,"慢 ss")
	$(call ok,lef C=nand2_1,"1\.38")
	$(call ok,spice C=dfxtp_1,"晶体管 24 个")
	$(call ok,sram,"32x512")
	$(call ok,trace,"^PASS")
	$(call bad,trace VPLAN=bugs/vplan_v02.txt)
check-synth: | $(B)
	$(call ok,synth TOP=alu,"最慢的路径")
	$(call ok,steps TOP=alu,"换回小号")
	$(call ok,script TOP=alu,"^abc -liberty")
	$(call ok,net TOP=alu N=2,"一共 949 个")
	$(call ok,net TOP=regfile FIND='regs[0][5]',"一共 4 个单元")
	$(call ok,menu TOP=cover,"^全部 .* 8\.76")
	$(call ok,equiv TOP=alu,"^PASS")
	$(call bad,equiv TOP=alu BREAK=1)
	$(call ok,allcorners TOP=core_trap MIN_MHZ=50,"^PASS")
	$(call bad,allcorners TOP=core_trap MIN_MHZ=500)
	$(call ok,synth TOP=regfile_latch,"dlxtp × 992")
	$(call ok,equiv TOP=regfile_latch,"^PASS")
	$(call bad,limit TOP=alu MAX_AREA=1000)
check-sims: | $(B)
	$(call ok,sim-regfile_latch,"^PASS")
	$(call bad,sim-regfile_latch ICGCELL=bugs/icg_and.sv)
	$(call ok,sim-ram_ff,"^PASS")
	$(call ok,sim-ram_latch,"^PASS")
	$(call bad,sim-ram_latch ICGCELL=bugs/icg_and.sv)
	$(call ok,sim-rf_ports,"^PASS")
# 另外两个工艺库也装了的话：
check-more: | $(B)
	$(call ok,census PDK=ics55,"单元总数  719")
	$(call ok,synth TOP=alu PDK=ics55,"最慢的路径")
	$(call ok,equiv TOP=alu PDK=ics55,"^PASS")
	$(call ok,census PDK=ihp,"单元总数  84")
	$(call ok,equiv TOP=alu PDK=ihp,"^PASS")
	$(call ok,sram PDK=ihp,"8192x32")
	$(call ok,tech PDK=ics55,"合 9 条 MET1 走线")
	$(call ok,menu TOP=cover PDK=ics55,"^全部 .* 3\.60")
	$(call ok,table,"^core_single")
	@echo "CHECK PASS：asic，另外两个工艺库"
