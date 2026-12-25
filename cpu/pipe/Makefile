# cpu/pipe —— 五级流水的处理器 core_pipe。通用的目标见 ../cpu.mk 开头，常用的有：
#   make cosim-hz_data                               逐条指令和模拟器核对
#   make cosim-hz_data NAIVE=1                       三个开关全关：朴素的流水线。也可以单独关：FORWARD=0 STALL=0 FLUSH=0
#   make check                                       全部检查
# 只有流水线才有的：
#   make pipe-hz_data        时空图：每条指令每个周期在哪一段。VIEW="--from 5 --to 20 --ops" 选一段、列出操作数
#   make pipewave-hz_data    波形，带着“每一段里是第几条指令”
#   make cpi                 账本：每个程序的指令数、周期数，多出来的周期各花在哪里。CPIPROGS="sum call" 只看几个
#   make perf                和 cpi_base.json 里存着的那次账本比，周期变多就是 FAIL；make perf-save 更新它
#   make inv                 用归纳法证明 pipe_inv.svh 里的不变量
#   make stages              每一段有多深（门的级数）；make speed、make sweep 量几颗核在 FPGA 和 sky130 上有多快
#   make matrix              bugs/ 里的每一份错误 × 每一道防线；make cover 数各种情形出现了几次
CORE    = core_pipe
RTL     = $(COMMON)/alu_pkg.sv $(COMMON)/rv_pkg.sv $(COMMON)/alu.sv $(COMMON)/regfile.sv \
          $(COMMON)/decoder.sv $(COMMON)/lsu.sv core_pipe.sv
PROGS   = sum fib li bytes call hello arith mem branch jump indep hz_data hz_load hz_branch sum_nop sort crc sieve copy
PARAMS  = FORWARD STALL FLUSH BYPASS
# NAIVE=1 是 FORWARD=0 STALL=0 FLUSH=0 的简写：三个开关全关，朴素的流水线
ifdef NAIVE
FORWARD = 0
STALL   = 0
FLUSH   = 0
endif
FVDEPTH = 12
# 只查有限几个周期的时候，abc bmc3 比默认的 smtbmc yices 快得多：同样 12 个周期，几秒钟对几分钟。cover 和归纳它不会做，仍用默认的
FVFLAGS = $(if $(filter bmc,$(MODE)),--engine "abc bmc3")
CHECKS  = lint cosim-all rvtests random vsim-rvtests vsim-random perf inv fv fv-alive solutions
EXPECT_sort  = a0=0x772fa8a9
EXPECT_crc   = a0=0xcbf43926
EXPECT_sieve = a0=46
EXPECT_copy  = a0=528
# 练习：上篇四道，下篇五道。检查的办法都在 judge.py 里；make ex-名字，加 SOL=1 检查参考答案
EX      = nops chart carry nopper ledger slow sched knobs memfwd
include ../cpu.mk

ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

# ── 时空图与账本 ──  同一个测试台，多编译一个只看不动的观察口 pipeview.sv
PIPE_TB = $(B)/pv_$(TAG).vvp
$(PIPE_TB): FORCE | $(B)
	$(call iv,$(IVFLAGS) $(DEFS) -DMONITOR=pipeview -s tb_cpu -o $@ $(SOURCES) $(TB)/machine.sv $(TB)/tb_cpu.sv pipeview.sv)

pipe-%: $(B)/%.hex $(PIPE_TB)
	@$(VVP) -n $(PIPE_TB) +hex=$(B)/$*.hex +pipe=$(B)/$*.pipe $(PLUS) > $(B)/$*.pipe.log 2>&1 || true
	@$(PY) $(T)/pipeview.py $(B)/$*.pipe $(B)/$*.hex $(VIEW)

# 波形，多带五根线：mon.if_no、id_no、ex_no、mem_no、wb_no 是每一段里的指令在程序里排第几（0 是 bubble）
pipewave-%: $(B)/%.hex $(PIPE_TB)
	@$(VVP) -n $(PIPE_TB) +hex=$(B)/$*.hex +vcd=$(B)/$*_pipe.vcd $(PLUS)

# ── 用归纳法证明流水线内部的不变量 ──  make inv SKIP=i_pc 先拿掉一条看看；开关和 BUG= 照样能用
.PHONY: inv
inv: | $(B)
	@$(PY) inv.py --files "$(SOURCES)" "--defs=$(DEFS)" --skip "$(SKIP)" $(INVFLAGS)

# ── 每一段有多深 ──  make stages 看流水线（开关照样能关），make stages-single 看单周期的那条长路
SINGLE = $(filter-out core_pipe.sv,$(RTL)) ../single/core_single.sv
.PHONY: stages stages-single speed sweep matrix
stages: | $(B)
	@$(PY) stages.py --files "$(SOURCES)" "--defs=$(DEFS)" --core $(CORE) --name $(TAG) $(STAGEFLAGS)
stages-single: | $(B)
	@$(PY) stages.py --files "$(SINGLE)" --defs=-DCORE=core_single --core core_single $(STAGEFLAGS)

# ── 几颗核比快慢、错误和防线的对照表 ──  都有自己的缓存，源文件不变就不重跑
speed: ; @$(PY) speed.py $(SPEEDFLAGS)
sweep: ; @$(PY) speed.py sweep $(SPEEDFLAGS)
matrix: ; @$(PY) matrix.py $(MATRIXFLAGS)

# 流水线关心的情形，在官方测试、示例程序、两组随机程序里各出现了几次
.PHONY: cover labdata
cover: $(addprefix $(B)/,$(addsuffix .hex,$(PROGS)))
	@$(PY) cover.py $^ $(COVERFLAGS)
# 作废的指令写坏的寄存器，后来怎么样了：make ghosts BUG=core_pipe__ghost；GHOST=fib 只看一个程序，逐次列出
.PHONY: ghosts
ghosts: $(PIPE_TB) $(addprefix $(B)/,$(addsuffix .hex,$(GHOST)))
	@$(PY) ghosts.py $(PIPE_TB) $(if $(GHOST),--list $(B)/$(GHOST).hex,$(wildcard $(TB)/../tests/hex/small/rv32ui/*.hex))
# 网页部件 pipelab 的数据：短程序 × 三个开关的八种组合，全部真的仿真一遍
labdata: ; @$(PY) labdata.py $(LABFLAGS)

# 账本：示例程序一个一行，官方测试合成一行，随机程序合成一行
CPIPROGS ?= $(filter-out sum_nop,$(PROGS)) official random
CPIHEX    = $(addprefix $(B)/,$(addsuffix .hex,$(filter-out official random,$(CPIPROGS))))
STAT      = $(PY) $(T)/pipestat.py --vvp $(PIPE_TB) --out $(B)/cpi_$(TAG) $(CPIFLAGS) $(CPIHEX) \
            $(if $(filter official,$(CPIPROGS)),--group 官方测试 $(wildcard $(TB)/../tests/hex/small/rv32ui/*.hex)) \
            $(if $(filter random,$(CPIPROGS)),--group 随机程序 $(foreach i,$(shell seq $(SEED) $(shell expr $(SEED) + $(N) - 1)),$(B)/cpi_random/r$(i).hex))
.PHONY: cpi perf perf-save cpi-random
cpi-random: | $(B)
	@$(if $(filter random,$(CPIPROGS)),$(PY) $(T)/rvgen.py --emit $(B)/cpi_random $(GEN))
cpi: $(PIPE_TB) $(CPIHEX) cpi-random
	@$(STAT)
perf: $(PIPE_TB) $(CPIHEX) cpi-random
	@$(STAT) --max 20000 --base cpi_base.json
perf-save: $(PIPE_TB) $(CPIHEX) cpi-random
	@$(STAT) --save cpi_base.json
