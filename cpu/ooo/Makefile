# cpu/ooo —— 乱序执行的处理器 core_ooo。通用的目标见 ../cpu.mk 开头，这里多出来的有：
#   make platform            大地图上的官方测试：异常、中断、CSR、乘除
#   make dense | irq | slow  随机程序：相关性排得很密 | 随时插进中断，存储器随机地慢 | 大量访存，存储器随机地慢
#   make pipe-sum            时空图：每条指令什么时候派遣、什么时候算、什么时候提交。VIEW="--from 5 --to 40"
#   make state-tomasulo      每个周期重命名表、reservation station、访存队列、ROB 里各有什么
#   make dual-sum            双发射的核跑同一个程序；make dualpipe-sum 是它的时空图
#   make why-sum             账本：每次没有用上的派遣机会是因为什么
#   make race | latency | window | why | recover | misses     书里几张表的数据（measure.py）
#   make cost                面积：和双发射比，ROB 大小不同时各要多少（cost.py）
#   make matrix              “错误 × 防线”的对照表（matrix.py）
#   make fv-small            形式验证，用最小的尺寸
#   make perf                一批程序的周期数不许比 perf.json 里记的多（只查快慢，对错由别的检查管）
# 参数：WIDTH=1 每个周期一条；ROB= RS= LSQ= 各有几格；MDRS= 乘除的 station 有几格；BTB_ENTRIES=0 总猜分支不跳
CORE   = core_ooo
DUAL_D = ../dual
RTL    = $(COMMON)/alu_pkg.sv $(COMMON)/rv_pkg.sv $(DUAL_D)/dual_types.sv $(COMMON)/alu.sv $(COMMON)/decoder.sv $(COMMON)/lsu.sv \
         $(DUAL_D)/pma.sv $(DUAL_D)/regfile2.sv $(DUAL_D)/iqueue.sv $(DUAL_D)/btb.sv $(DUAL_D)/id_slot.sv $(DUAL_D)/ex_slot.sv \
         $(DUAL_D)/muldiv.sv $(DUAL_D)/csr.sv rat.sv rs.sv lsq_record.sv lsq.sv core_ooo.sv
PROGS  = sum fib li bytes call hello arith mem branch jump indep hz_data hz_load hz_branch
ISA    = rv32im_zicsr_zicntr
TRAPS  = 1
TB     = tb
FVDEPTH = 7
PARAMS = WIDTH ROB RS LSQ IQ_DEPTH BTB_ENTRIES MDRS
# 练习：检查的办法在 judge.py 里；make ex-名字，加 SOL=1 检查参考答案
EX     = hand window lose listen hunt early
CHECKS = lint cosim-all rvtests vsim-rvtests platform vsim-random dense irq slow perf fv-small solutions
EXTRA_TB   = tb/ooolog.sv
EXTRA_DEFS = -DMONITOR=ooolog
include ../cpu.mk
$(VSIM): $(DUAL_D)/tb/sim_main.cpp                     # tb/sim_main.cpp 里只有一行 include，真正的主程序在那边

# 脚本要用编译好的仿真程序：make -s sim-path MAP=platform DUT=… 先编译，再打印它在哪里。名字只在 cpu.mk 里拼一次，别处不要自己拼
.PHONY: sim-path tb-path
sim-path: $(VSIM) ; @echo $(VSIM)
tb-path: $(VVP_TB) ; @echo $(VVP_TB)

ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

# ── 时空图，和每个周期的几张表 ──
pipe-%: $(B)/%.hex $(VVP_TB)
	@$(VVP) -n $(VVP_TB) +hex=$(B)/$*.hex +pipe=$(B)/$*.pipe $(PLUS) > $(B)/$*.pipe.log || true
	@$(PY) view.py $(B)/$*.pipe $(VIEW)
state-%: $(B)/%.hex $(VVP_TB)
	@$(VVP) -n $(VVP_TB) +hex=$(B)/$*.hex +state=$(B)/$*.state +pipe=$(B)/$*.pipe $(PLUS) > $(B)/$*.state.log || true
	@$(PY) view.py --state $(B)/$*.state $(VIEW)

cost: ; @$(PY) cost.py $(COSTFLAGS)
matrix: ; @$(PY) matrix.py $(MATRIXFLAGS)
.PHONY: cost matrix

# ── 拿双发射的核跑同一个程序，好作比较 ──  编译出来的东西放在自己的 build 里
DUALRUN = $(MAKE) -s -C $(DUAL_D) SRC=$(or $(SRC),$(CURDIR)/prog/$*.s) B=$(CURDIR)/$(B)/dual
dual-%: | $(B)
	@$(DUALRUN) cosim-$*
dualpipe-%: | $(B)
	@$(DUALRUN) pipe-$*

why-%: $(B)/%.hex $(VSIM)
	@$(VSIM) --isa $(ISA) --why $(PLUS) $(B)/$*.hex

# ── 更多的检查 ──
.PHONY: platform platform-run dense irq slow
NOTHERE = fence_i atomics irq_plic ma_data
PLATHEX = $(filter-out $(NOTHERE:%=\%/%.hex),$(wildcard $(foreach s,rv32ui rv32um rv32mi course,$(ROOT)/cpu/tests/hex/platform/$(s)/*.hex)))
platform:
	@$(MAKE) -s platform-run MAP=platform
platform-run: $(VSIM)
	@$(VSIM) --isa $(ISA) --tests --quiet $(VSFLAGS) $(PLUS) $(PLATHEX)
dense:
	@$(MAKE) -s vsim-random GENFLAGS="--near 0.9 --dist 2 --mix muldiv=8"
irq:
	@$(MAKE) -s vsim-random MAP=platform GENFLAGS="--near 0.8 --inject 61 --mix load=30,store=20,muldiv=10" PLUS="+irq=61 +jitter=3"
slow:
	@$(MAKE) -s vsim-random GENFLAGS="--near 0.7 --mix load=40,store=30" PLUS="+jitter=5"
perf: $(VSIM)
	@$(PY) measure.py perf exe=$(VSIM) $(MEASUREFLAGS)

# ── 书里的表 ──  都有自己的缓存，源文件不变就不重跑
.PHONY: race latency window why recover misses perf
race latency window why recover misses: ; @$(PY) measure.py $@ $(MEASUREFLAGS)

# 形式验证用最小的尺寸：ROB 4 项，别的各 2 格。make fv-small DEPTH=… BUG=…
.PHONY: fv-small
fv-small:
	@$(MAKE) -s fv ROB=4 RS=2 LSQ=2 DEPTH=$(or $(DEPTH),7)
