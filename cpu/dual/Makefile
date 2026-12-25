# cpu/dual —— 双发射处理器 core_dual。通用的目标见 ../cpu.mk 开头，这里多出来的有：
#   make pipe-sum            时空图：每条指令在哪个周期走到哪一段，哪两条是一对。VIEW="--from 5 --to 20" 选一段
#   make slots-sum           发射表：每个周期两个槽里装了什么，空着的是为什么
#   make why-sum             账本：每个空着的槽是因为什么，合计
#   make ideal-sum           只受数据相关约束时，这个程序最少要几个周期（周期模型）
#   make model               RTL 和周期模型 model.py 对账：每个程序的周期数要一个不差
#   make platform            大地图上的官方测试：异常、中断、CSR、乘除
#   make dense | irq         随机程序：相关性排得很密 | 随时插进中断，存储器随机地慢
#   make ipc | why | limit | shift | tune | memwall | asm     书里几张表的数据（measure.py，用 cpu/bench 的 C 程序）
#   make cost | growth       面积和频率（cost.py）
#   make matrix              “错误 × 防线”的对照表（matrix.py）
# 参数：DUAL=0 关掉 1 号槽；IQ_DEPTH=2 取一对走一对；BTB_ENTRIES=0 总猜分支不跳
CORE   = core_dual
RTL    = $(COMMON)/alu_pkg.sv $(COMMON)/rv_pkg.sv dual_types.sv $(COMMON)/alu.sv $(COMMON)/decoder.sv $(COMMON)/lsu.sv \
         pma.sv regfile2.sv iqueue.sv btb.sv id_slot.sv pair_rule.sv fwdnet.sv ex_slot.sv muldiv.sv csr.sv mem_slot.sv core_dual.sv
PROGS  = sum fib li bytes call hello arith mem branch jump indep hz_data hz_load hz_branch
ISA    = rv32im_zicsr_zicntr
TRAPS  = 1
TB     = tb
PARAMS = DUAL IQ_DEPTH BTB_ENTRIES
FVDEPTH = 8
# 练习：检查的办法在 judge.py 里；make ex-名字，加 SOL=1 检查参考答案
EX     = pairs loop rule storedata hunt sched
CHECKS = lint cosim-all rvtests vsim-rvtests platform vsim-random dense irq model fv solutions
EXTRA_TB   = tb/pipelog.sv
EXTRA_DEFS = -DMONITOR=pipelog
include ../cpu.mk

# 脚本要用编译好的仿真程序：make -s sim-path MAP=platform DUT=… 先编译，再打印它在哪里。名字只在 cpu.mk 里拼一次，别处不要自己拼
.PHONY: sim-path tb-path
sim-path: $(VSIM) ; @echo $(VSIM)
tb-path: $(VVP_TB) ; @echo $(VVP_TB)

ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

# ── 时空图与账本 ──
pipe-%: $(B)/%.hex $(VVP_TB)
	@$(VVP) -n $(VVP_TB) +hex=$(B)/$*.hex +pipe=$(B)/$*.pipe $(PLUS) > $(B)/$*.pipe.log || true
	@$(PY) pipeview.py $(B)/$*.pipe $(VIEW)
slots-%: $(B)/%.hex $(VVP_TB)
	@$(VVP) -n $(VVP_TB) +hex=$(B)/$*.hex +pipe=$(B)/$*.pipe $(PLUS) > $(B)/$*.pipe.log || true
	@$(PY) pipeview.py $(B)/$*.pipe --slots $(VIEW)
why-%: $(B)/%.hex $(VSIM)
	@$(VSIM) --isa $(ISA) --why $(PLUS) $(B)/$*.hex

ideal-%: $(B)/%.hex
	@$(PY) model.py --limit $(B)/$*.hex

# ── 更多的检查 ──
.PHONY: platform platform-run dense irq model ipc why limit shift tune memwall asm cost growth matrix
# 这几个官方测试用不上：没有 Zifencei 和 A 扩展，测试台里没有 PLIC，不支持不对齐的访存
NOTHERE = fence_i atomics irq_plic ma_data
PLATHEX = $(filter-out $(NOTHERE:%=\%/%.hex),$(wildcard $(foreach s,rv32ui rv32um rv32mi course,$(ROOT)/cpu/tests/hex/platform/$(s)/*.hex)))
platform:
	@$(MAKE) -s platform-run MAP=platform
platform-run: $(VSIM)
	@$(VSIM) --isa $(ISA) --tests --quiet $(PLATHEX)
dense:
	@$(MAKE) -s vsim-random GENFLAGS="--near 0.9 --dist 2 --mix muldiv=8"
irq:
	@$(MAKE) -s vsim-random MAP=platform GENFLAGS="--near 0.8 --inject 61 --mix load=30,store=20,muldiv=10" PLUS="+irq=61 +jitter=3"

SMALLHEX   = $(filter-out %/ma_data.hex,$(wildcard $(ROOT)/cpu/tests/hex/small/rv32ui/*.hex)) $(PROGS:%=$(B)/%.hex)
MODELFLAGS = $(if $(filter 0,$(DUAL)),--issue 1) $(if $(IQ_DEPTH),--queue $(IQ_DEPTH)) $(if $(BTB_ENTRIES),--btb $(BTB_ENTRIES))
model: $(VSIM) $(PROGS:%=$(B)/%.hex)
	@$(PY) model.py --rtl $(VSIM) $(MODELFLAGS) $(SMALLHEX)

# ── 书里的表 ──  都有自己的缓存，源文件不变就不重跑
ipc why limit shift tune memwall asm: ; @$(PY) measure.py $@ $(MEASUREFLAGS)
cost growth: ; @$(PY) cost.py $@ $(COSTFLAGS)
matrix: ; @$(PY) matrix.py $(MATRIXFLAGS)
