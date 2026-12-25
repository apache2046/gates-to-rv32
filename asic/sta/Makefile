# asic/sta：静态时序分析。约束在几个 .sdc / .tcl 文件里，要综合的设计登记在 designs.txt 里
#
#   make hand                 three.v 最慢的那条路，照延迟表一级一级手算；make hand H=hold 算保持时间的那条
#   make hand H=--check       和 OpenSTA 逐级对答案；make hand H=every 把输入的每一种变化都走一遍
#   make sta TOP=core_trap    综合，再做静态时序分析：最差的 slack、最慢的路径、最差的几个终点
#       PERIOD=3 周期 ns       CORNER=tt|ss|ff 工艺角      IN_DELAY= OUT_DELAY= 端口上的延迟      UNC= 不确定度
#       RECIPE=speed|area      ADDER=ks|sklansky|han-carlson      TARGET=ps      综合的开关，见 asic/Makefile
#       DETAIL=1 逐级列出      HOLD=1 再查保持时间      PATHS=4 列几个终点      COUNT=1 数一数有多少条路      RAW=1 附上 OpenSTA 的原文
#       WALL=minstret 有多少个终点挤在最差的那个附近，再看这个寄存器排在哪里
#   make tcl-mcp ON=mul2 V="MODE=both T=5"    用 OpenSTA 跑一个短脚本 mcp.tcl。还有 three four ports div2 false latch ocv gate slew，
#                             ON= 是给它看的网表（一个 .v 文件）或者 designs.txt 里的设计，V= 是脚本要用的变量
#   make variants             重新生成 rtl/ 里 core_trap 的几个改法；make diff-early 看改了哪几行
#   make formal-early         证明提前算好的 forwarding 选择每个周期都和现算的一样；TASK=early_stall 只跑一个
#   make cpu-early            改过的处理器跑官方测试；RUN=cosim-all 换一种
#   make equiv-ks             换一种进位树，证明 ALU 还是那个 ALU；KSMAP=bugs/ks_wrong.v 换成写错的
#   make borrow T="2.6 2.2"   触发器、挪过的触发器、锁存器，三种摆法比一比
#   make fpga TOP=core_trap   同一份 RTL 放进一块 FPGA，最慢的路是哪条
#   make sim-mul2 | sim-borrow    仿真；DUT=bugs/… 换成写错的
#   make ex-名字              检查练习（slack constrain holdfix max8 cnt64）；加 SOL=1 检查参考答案      make check    全部检查一遍
OWN_CHECK = 1
EX        = slack constrain holdfix max8 cnt64
include ../../labs/common.mk

TOP    ?= core_trap
PERIOD ?= 3
RECIPE ?= speed
KNOBS   = --period $(PERIOD) --recipe $(RECIPE) $(if $(CORNER),--corner $(CORNER)) $(if $(ADDER),--adder $(ADDER)) $(if $(TARGET),--target $(TARGET)) \
          $(if $(IN_DELAY),--in-delay $(IN_DELAY)) $(if $(OUT_DELAY),--out-delay $(OUT_DELAY)) $(if $(UNC),--uncertainty $(UNC)) $(if $(SDC),--sdc $(SDC)) $(if $(EXTRA),--extra $(EXTRA)) \
          $(if $(PATHS),--paths $(PATHS)) $(if $(DETAIL),--detail) $(if $(HOLD),--hold) $(if $(COUNT),--count) $(if $(WALL),--wall $(WALL)) $(if $(RAW),--raw) $(FLAGS)

.PHONY: hand sta variants borrow fpga equiv-ks
hand:     ; @$(PY) hand.py $(H)
sta:      ; @$(PY) sta.py $(TOP) $(KNOBS)
borrow:   ; @$(PY) borrow.py $(T)
fpga:     ; @$(PY) ecp5.py $(TOP) $(FLAGS)
variants: ; @$(PY) variants.py
diff-%:   ; @$(PY) variants.py --diff $* $(FROM)

ON    ?= three.v
tcl-%:    ; @$(PY) tcl.py $*.tcl $(ON) $(V) --recipe $(RECIPE) $(if $(CORNER),--corner $(CORNER))

KSMAP ?= +/choices/kogge-stone.v
equiv-ks: | $(B)
	@sed 's|KSMAP|$(KSMAP)|' equiv_ks.ys > $(B)/equiv_ks.ys
	@$(YOSYS) -q -l $(B)/equiv_ks.log -s $(B)/equiv_ks.ys > /dev/null 2>&1; rc=$$?; grep -E "are proven and|successfully proven|ERROR" $(B)/equiv_ks.log; exit $$rc

# 最多同时跑两个求解器
formal-early: | $(B)
	$(SBY) -j 2 -f --prefix $(B)/fv_early early.sby $(TASK)

# 整套测试都在 cpu/trap 里，只把 core_trap.sv 换掉
cpu-%:
	@$(MAKE) -s -C $(ROOT)/cpu/trap $(or $(RUN),rvtests) DUT=../../asic/sta/rtl/$*/core_trap.sv B=build/sta

# ── 练习 ──
ex-slack:     | $(B) ; @$(PY) ex/tb_slack.py $(EXDIR)/slack.py
ex-constrain: | $(B) ; @$(PY) ex/tb_constrain.py $(EXDIR)/constrain.sdc
ex-holdfix:   | $(B) ; @$(PY) ex/tb_holdfix.py $(EXDIR)/holdfix.v
ex-max8:      | $(B) ; @$(PY) ex/tb_fast.py max8 $(EXDIR)/max8.sv 2.50 --sim ex/tb_max8.sv
ex-cnt64:     | $(B) ; @$(PY) ex/tb_fast.py cnt64 $(EXDIR)/cnt64.sv 1.30 --sim ex/tb_cnt64.sv

# ── 全部检查 ──  bad 的那几项，故意弄坏以后必须报错
ok   = @$(MAKE) -s $(1) > $(B)/check.log 2>&1 && grep -qE $(2) $(B)/check.log && echo "PASS  $(1)" || { cat $(B)/check.log; echo "FAIL  $(1)"; exit 1; }
bad  = @if $(MAKE) -s $(1) > $(B)/check.log 2>&1; then echo "FAIL  $(1) 应当报错，却通过了"; exit 1; else echo "PASS  $(1) 报出了错误"; fi
.PHONY: check-small check-core
check: check-small check-core solutions
	@echo "CHECK PASS：asic/sta"
check-small: | $(B)
	@$(PY) variants.py --check
	$(call ok,hand H=--check,"^PASS  最快的一条")
	$(call ok,hand H=every,"有 0 种")
	$(call ok,tcl-false,"0\.5600 ns")
	$(call ok,tcl-div2 ON=div2 V=GEN=0,"8 unclocked")
	$(call ok,tcl-gate ON=gate.v,"4\.8.. +slack .VIOLATED")
	$(call ok,sim-mul2,"^PASS")
	$(call bad,sim-mul2 DUT=bugs/mul2_early.sv)
	$(call ok,sim-borrow,"^PASS")
	$(call ok,equiv-ks,"successfully proven")
	$(call bad,equiv-ks KSMAP=bugs/ks_wrong.v)
	$(call ok,formal-early,"fv_early_flat\] DONE .PASS")
check-core: | $(B)
	$(call ok,sta TOP=core_trap,"最慢的路径：mem_wb\.rd")
	$(call ok,sta TOP=core_early,"满足")
	$(call ok,cpu-early,"41 / 41 通过")
	$(call ok,cpu-flat,"41 / 41 通过")
	$(call bad,cpu-early_shift)
