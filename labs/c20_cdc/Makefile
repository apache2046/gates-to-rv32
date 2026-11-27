# 第 20 章 · 多个时钟：跨时钟域
#   make sim-NAME [META=1]       META=1 打开同步器的亚稳态模型（-DCDC_SIM）；PLUS="+seed=3 …" 改旋钮
#   make fv-prove | fv-wrong     证明 Gray 码计数器相邻两拍最多差一位；对送二进制的错误版本找反例
#   make cdc-NAME [SYNC=1]       结构检查：列出设计里每一处跨时钟域的地方（tools/cdccheck.py）；STRICT=1 时有问题就返回失败
#   make sta-cross [ASYNC=1]     两个无关的时钟，静态时序分析会说什么（要先装好 sky130 和 OpenSTA，见第 17、19 章）
#   make sta-reset [SYNC=1]      复位撤销的时序检查
# 任何一个 sim- / cdc- 目标都可以加 DUT=bugs/xxx.sv 换被测电路。
DESIGNS   = sync2 gray_cnt bus_cross pulse_sync cdc_hs afifo rst_sync ring
OWN_CHECK = 1
include ../common.mk

PY ?= python3 -B
# cdc_sim.sv 是一个只在仿真里用的包（亚稳态模型的硬币）；META=1 打开用到它的那段模型
IVFLAGS += $(if $(META),-DCDC_SIM,)

DEPS_bus_cross  = cdc_sim.sv sync2.sv gray_cnt.sv
DEPS_pulse_sync = cdc_sim.sv sync2.sv
DEPS_cdc_hs     = cdc_sim.sv sync2.sv
DEPS_afifo      = cdc_sim.sv sync2.sv gray_cnt.sv
DEPS_cdc_bad    = cdc_sim.sv sync2.sv
DEPS_ring       = cdc_sim.sv rst_sync.sv
SYNDEPS         = $(filter-out cdc_sim.sv,$(DEPS_$*))

# 握手过桥和异步 FIFO 共用一个测试台（tb_afifo.sv，-DTB_HS 时被测电路换成 cdc_hs）
sim-cdc_hs: | $(B)
	$(IVERILOG) $(IVFLAGS) -DTB_HS -s tb_afifo -o $(B)/tb_cdc_hs.vvp $(DEPS_cdc_hs) $(if $(DUT),$(DUT),cdc_hs.sv) tb_afifo.sv
	$(VVP) -n $(B)/tb_cdc_hs.vvp $(PLUS)

# 形式验证
fv-%:
	$(SBY) -f -d $(B)/fv_$* gray.sby $*

# 结构检查：综合成门和触发器，写成 JSON，交给 cdccheck.py。ring 可以加 SYNC=1 选带复位同步器的版本
CHPARAM_ring = $(if $(SYNC),chparam -set SYNC 1 ring;,)
cdc-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(SYNDEPS) $(src); $(CHPARAM_$*) hierarchy -top $*; proc; flatten; setattr -set keep 1 t:\$$dff t:\$$adff t:\$$dffsr; synth -top $*; write_json $(B)/$*_cdc.json"
	@$(PY) $(ROOT)/tools/cdccheck.py $(B)/$*_cdc.json --top $* $(if $(STRICT),--strict,)

# ── 静态时序分析（OpenSTA + sky130）──
PDKLIB := $(ROOT)/.tools/pdk/sky130_fd_sc_hd/timing/sky130_fd_sc_hd__tt_025C_1v80.lib
STA    := $(ROOT)/.tools/opensta/bin/sta
MAPLIB  = dfflibmap -liberty $(PDKLIB); abc -liberty $(PDKLIB); opt_clean; hilomap -hicell sky130_fd_sc_hd__conb_1 HI -locell sky130_fd_sc_hd__conb_1 LO
$(PDKLIB) $(STA):
	@echo "没有找到 $@"; echo "先在课程根目录运行：python3 tools/setup.py --pdk 和 python3 tools/build_sta.py"; false

# 两个时钟 clk_a（10 ns）、clk_b（7 ns）。ASYNC=1 时告诉工具这两个时钟互不相干
sta-cross: $(PDKLIB) $(STA) | $(B)
	@$(YOSYS) -q -p "read_verilog -sv sync2.sv pulse_sync.sv; synth -top pulse_sync -flatten; $(MAPLIB); rename -wire -suffix _reg; write_verilog -noattr $(B)/pulse_sync_net.v"
	@LIB=$(PDKLIB) NET=$(B)/pulse_sync_net.v CDC_ASYNC=$(if $(ASYNC),1,0) $(STA) -no_splash -no_init -exit cross.tcl

# 环形计数器的复位：SYNC=1 时先过复位同步器
sta-reset: $(PDKLIB) $(STA) | $(B)
	@$(YOSYS) -q -p "read_verilog -sv rst_sync.sv ring.sv; $(CHPARAM_ring) synth -top ring -flatten; $(MAPLIB); rename -wire -suffix _reg; write_verilog -noattr $(B)/ring_net.v"
	@LIB=$(PDKLIB) NET=$(B)/ring_net.v $(STA) -no_splash -no_init -exit reset.tcl

check: $(addprefix lint-,$(DESIGNS))
	@$(MAKE) -s sim-bus_cross META=1 | grep -q "Gray 码 0 次" && echo "PASS  sim-bus_cross"
	@$(MAKE) -s sim-pulse_sync META=1 | grep -q "PASS" && echo "PASS  sim-pulse_sync"
	@$(MAKE) -s sim-cdc_hs META=1 | grep -q "PASS" && echo "PASS  sim-cdc_hs"
	@$(MAKE) -s sim-afifo META=1 | grep -q "PASS" && echo "PASS  sim-afifo"
	@$(MAKE) -s sim-afifo META=1 PLUS="+tw=7.3 +tr=31 +seed=2" | grep -q "PASS" && echo "PASS  sim-afifo（写快读慢）"
	@$(MAKE) -s sim-afifo META=1 PLUS="+tw=31 +tr=7.3 +seed=3" | grep -q "PASS" && echo "PASS  sim-afifo（写慢读快）"
	@if $(MAKE) -s sim-afifo META=1 DUT=bugs/afifo_bin.sv > /dev/null 2>&1; then echo "FAIL  二进制指针的 FIFO 没被发现"; false; \
	 else echo "PASS  二进制指针的 FIFO 能被发现"; fi
	@$(MAKE) -s sim-ring META=1 | grep -q "过复位同步器 0 次" && echo "PASS  sim-ring"
	@$(MAKE) -s fv-prove > /dev/null && echo "PASS  fv-prove"
	@$(MAKE) -s cdc-afifo | grep -q "已同步" && echo "PASS  cdc-afifo"
	@echo "CHECK PASS：cdc"
