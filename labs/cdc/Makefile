# 跨时钟域与复位。sim-、wave-、lint-、ex- 等目标的含义见 ../common.mk 开头，这一章另外有：
#   make sim-NAME META=1              打开亚稳态模型：输入离时钟沿太近时，每只触发器自己抛硬币
#   make width [META=1]               脉冲多宽，对面才一定看得见
#   make mtbf [M="--fc 400 --fd 10"]  同步器平均多久出一次错；make tau 重新量触发器的 τ（要有 ngspice，约 5 分钟）
#   make cdc-NAME                     结构检查：每一处跨时钟域的地方，有没有按规矩过同步器
#   make formal-gray | formal-afifo   证明，并确认同一组断言抓得住写错的版本；只跑一个任务写 TASK=good
#   make sta-afifo [MODE=plain|groups|bound] [FAR=12]    时序分析怎么看两个时钟之间的路径；FAR 是第 0 位的线多绕多少 ns
#   make sta-ring | sta-ring_raw      复位松开的时刻有没有人查
#   make matrix                       每个写错的版本，各种工具谁看得见
DESIGNS = sync2 onehot both_cross sel_cross cnt_cross pulse_sync cdc_hs afifo clkmux ring_top rdc_top
EX      = syncn pick cdcbad stages space clkmux3
OWN_CHECK = 1
include ../common.mk

IVFLAGS += $(if $(META),-DCDC_SIM) $(if $(DEPTH),-Ptb_$*.DEPTH=$(DEPTH))

# 只有仿真才要的文件：硬币和随机数的包，以及 FIFO、握手共用的测试台主体
sim-% vsim-% ex-% width: PKG   = cdc_sim.sv
sim-% vsim-%:            BENCH = cross_bench.sv

DEPS_sync2      = $(PKG)
DEPS_onehot     = $(PKG) sync2.sv cells.sv
DEPS_both_cross = $(PKG) sync2.sv and2w.sv
DEPS_sel_cross  = $(PKG) sync2.sv
DEPS_gray_cnt   = $(PKG)
DEPS_cnt_cross  = $(PKG) sync2.sv gray_cnt.sv wires.sv
DEPS_pulse_sync = $(PKG) sync2.sv
DEPS_cdc_hs     = $(PKG) sync2.sv $(BENCH)
DEPS_afifo      = $(PKG) sync2.sv gray_cnt.sv $(BENCH)
DEPS_clkmux     = $(PKG) cells.sv
DEPS_ring_top   = $(PKG) cells.sv rst_sync.sv ring.sv
DEPS_rdc_top    = $(PKG) cells.sv sync2.sv
DEPS_syncn      = $(PKG)
DEPS_cdcbad     = $(PKG) sync2.sv and2w.sv cdc_hs.sv
DEPS_space      = $(PKG) sync2.sv gray_cnt.sv
DEPS_clkmux3    = $(PKG) cells.sv

width: %: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/tb_$*.vvp $(PKG) sync2.sv tb_$*.sv)
	$(call vv,$(B)/tb_$*.vvp $(PLUS))

.PHONY: mtbf tau matrix
mtbf:   ; @$(PY) mtbf.py $(M)
tau:    ; @$(PY) tau.py
matrix: ; @$(PY) matrix.py $(M)

# ── 结构检查 ── 和时钟无关的引脚要由人告诉它；已经想清楚的地方，把理由写在 waive/NAME.txt 里
ASYNC_sync2   = d
ASYNC_onehot  = go
ASYNC_clkmux  = sel
ASYNC_rdc_top = wdog
ASYNC_syncn   = d
ASYNC_clkmux3 = want
CDCJSON       = $(B)/$*_cdc.json
WAIVE         = waive/$(basename $(notdir $(src))).txt
cdc-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); hierarchy -top $*; proc; flatten; setattr -set keep 1 t:\$$dff t:\$$adff t:\$$dffsr; synth -top $*; write_json $(CDCJSON)"
	@$(PY) $(ROOT)/tools/cdccheck.py $(CDCJSON) --top $* $(if $(ASYNC_$*),--async $(ASYNC_$*)) --waive $(WAIVE) --strict
print-deps:  ; @echo $(DEPS_$(TOP))
print-async: ; @echo $(ASYNC_$(TOP))

# ── 证明 ── 工作目录放进 build/，不留在源文件旁边；最多同时跑两个求解器
formal-gray formal-afifo: formal-%: | $(B)
	$(SBY) -j 2 -f --prefix $(B)/fv_$* $*.sby $(TASK)

# ── 静态时序分析 ── 先综合成 sky130 的门级网表（登记在本目录的 designs.txt 里），再交给 OpenSTA
STALIB  := $(ROOT)/.tools/pdk/sky130_fd_sc_hd/timing/sky130_fd_sc_hd__tt_025C_1v80.lib
STA     := $(ROOT)/.tools/opensta/bin/sta
NETLIST  = $(shell $(PY) netlist.py $(1))
$(STALIB) $(STA):
	@echo "没有找到 $@"; echo "先在课程根目录运行：python3 tools/setup.py --pdk --sta"; false
sta-afifo: $(STALIB) $(STA)
	@LIB=$(STALIB) NET=$(call NETLIST,cdc_afifo) MODE=$(or $(MODE),plain) FAR=$(FAR) $(STA) -no_splash -no_init -exit sta_cross.tcl
sta-ring sta-ring_raw: sta-%: $(STALIB) $(STA)
	@LIB=$(STALIB) NET=$(call NETLIST,cdc_$*) $(STA) -no_splash -no_init -exit sta_reset.tcl

# ── 练习 ── 仿真时亚稳态模型总是开着；syncn、cdcbad、space、clkmux3 仿真通过之后还要过结构检查
ex-%: IVFLAGS += -DCDC_SIM
ex-syncn ex-cdcbad ex-space ex-clkmux3: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/ex_$*.vvp $(DEPS_$*) $(EXDIR)/$*.sv ex/tb_$*.sv)
	$(call vv,$(B)/ex_$*.vvp $(PLUS))
	@$(MAKE) -s cdc-$* DUT=$(EXDIR)/$*.sv > $(B)/ex_$*.cdc 2>&1 || { grep "✗\|ERROR" $(B)/ex_$*.cdc; echo "FAIL  $*：仿真过了，结构检查还有要处理的地方"; exit 1; }
	@echo "PASS  $*：结构检查也过了"
ex-pick:   ; @$(PY) ex/tb_pick.py $(EXDIR)/pick.txt
ex-stages: ; @$(PY) ex/tb_stages.py $(EXDIR)/stages.py

# ── 检查全部 ──
# 错误版本，写成“设计:文件名”；有三个要换一种用法才露馅，写在 HOW_文件名 里
BUGS = onehot:onehot_raw both_cross:both_comb sel_cross:sel_each cnt_cross:cnt_bin pulse_sync:pulse_naive cdc_hs:hs_timer cdc_hs:hs_late afifo:afifo_bin \
       afifo:afifo_early clkmux:clkmux_naive ring_top:ring_raw rdc_top:rdc_raw
HOW_hs_timer    = +tr=33 +pop=100
HOW_hs_late     = +stop=13 +n=40
HOW_afifo_early = +tw=10 +tr=3
.PHONY: catch
catch: | $(B)
	@$(foreach p,$(BUGS),if $(MAKE) -s sim-$(word 1,$(subst :, ,$(p))) DUT=bugs/$(word 2,$(subst :, ,$(p))).sv META=1 PLUS="$(HOW_$(word 2,$(subst :, ,$(p))))" > $(B)/bug_$(word 2,$(subst :, ,$(p))).log 2>&1 \
	  || ! grep -q "^FAIL" $(B)/bug_$(word 2,$(subst :, ,$(p))).log; then cat $(B)/bug_$(word 2,$(subst :, ,$(p))).log; echo "FAIL  没有抓住 bugs/$(word 2,$(subst :, ,$(p))).sv"; exit 1; \
	  else echo "PASS  抓住了 bugs/$(word 2,$(subst :, ,$(p))).sv"; fi;)

check: $(B) $(addprefix sim-,$(DESIGNS)) $(addprefix lint-,$(DESIGNS)) $(addprefix cdc-,$(DESIGNS)) catch solutions formal-gray formal-afifo
	@for t in $(DESIGNS); do $(MAKE) -s sim-$$t META=1 > $(B)/meta_$$t.log 2>&1 && echo "PASS  $${t}，亚稳态模型打开" || { cat $(B)/meta_$$t.log; exit 1; }; done
	@$(PY) mtbf.py --papers
	@echo "CHECK PASS：cdc"
