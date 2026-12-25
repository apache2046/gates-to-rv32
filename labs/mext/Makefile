# M 扩展：会等的流水线。通用的目标（sim- lint- wave- synth- …）见 ../common.mk 开头
#   make soft                          没有乘除指令时，真实的程序为乘除花了多少条指令
#   make sim-mul2                      一个周期做完的乘法器和切成两步的乘法器
#   make sim-muldiv                    单独测乘除单元 cpu/sys/rtl/muldiv.sv；DUT=../../cpu/sys/bugs/muldiv__… 换一份写错的
#   make sim-elastic                   三种等法，同一串东西各要多少周期；DUT=bugs/stage_… 换一份写错的
#   make view-wait                     prog/wait.s 在 core_sys 上的时空图。C=配置 AT=标号:第几次 T=看几个周期 LAT=存储器的 latency BUG=…
#   make fpga | fpga-core              放进 ECP5：两种乘法器（一分钟）；三种配置的 core_sys（十来分钟）
#   make area                          三种配置的 core_sys，用 sky130 的标准单元综合（三分钟）
#   make times200                      dhrystone 里唯一的乘法是乘以 200：没有 mul 的时候编译器怎样做
#   make matrix                        十一个植入的错误，三道防线
#   make fv                            除法器的形式验证，两种证法；DUT=… 换一份除法器
DESIGNS = mul1 mul2
EX      = edges ledger stage skip hunt fuse
OWN_CHECK = 1
include ../common.mk

.PHONY: soft fpga fpga-core area matrix fv times200 check
sim-mul2: sim-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_mul2 -o $(B)/tb_mul2.vvp mul1.sv $(or $(DUT),mul2.sv) tb_mul2.sv)
	$(call vv,$(B)/tb_mul2.vvp)

soft:
	@$(PY) soft.py $(P)

ELASTIC = $(or $(DUT),stage.sv) pipe_go.sv pipe_stall.sv pipe_queue.sv ../stream/fifo.sv
sim-elastic: sim-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_elastic -o $(B)/tb_elastic.vvp $(ELASTIC) tb_elastic.sv)
	$(call vv,$(B)/tb_elastic.vvp $(PLUS))

RTL = ../../cpu/sys/rtl
sim-muldiv: sim-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_muldiv -o $(B)/tb_muldiv.vvp $(or $(DUT),$(RTL)/muldiv.sv) tb_muldiv.sv)
	$(call vv,$(B)/tb_muldiv.vvp $(PLUS))

C   ?= ideal
T   ?= 24
view-%: | $(B)
	@$(PY) sysview.py prog/$*.s --config $(C) $(if $(AT),--at $(AT)) --n $(T) $(if $(BUG),--bug $(BUG)) $(if $(LAT),-- --lat $(LAT))

fpga: | $(B)
	@$(PY) fpga.py mul1 mul2
fpga-core: | $(B)
	@$(PY) fpga.py --core off off_m off_fastmul --seeds 3
area:
	@cd ../.. && $(PY) tools/asic.py compare mext_none mext_slow mext_fast --table labs/mext/designs.txt
times200: | $(B)
	@$(PY) times200.py
matrix: | $(B)
	@$(PY) matrix.py
fv: | $(B)
ifeq ($(DUT),)
	@$(PY) fv.py direct 4 6 8
endif
	@$(PY) fv.py step 32 $(if $(DUT),--dut $(DUT))

# ── 练习 ──
JUDGED = edges ledger skip hunt fuse
$(addprefix ex-,$(JUDGED)): ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)
ex-stage: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_elastic -o $(B)/ex_stage.vvp $(EXDIR)/stage.sv pipe_go.sv pipe_stall.sv pipe_queue.sv ../stream/fifo.sv tb_elastic.sv)
	$(call vv,$(B)/ex_stage.vvp)

check: | $(B)
	@$(MAKE) -s sim-mul2 sim-muldiv sim-elastic lint-mul1 lint-mul2 lint-stage
	@$(MAKE) -s solutions
	@echo "CHECK PASS：mext"
