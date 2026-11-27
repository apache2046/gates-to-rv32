# cpu/ —— 第 10 章到第 14 章共用的处理器工程
#   make run-sum              汇编 prog/sum.s → 在处理器上仿真 → 与模拟器 rvsim 核对停机时的寄存器
#   make cosim-sum            同上，但逐条指令对照（第 11 章）
#   make wave-sum             仿真并写出波形 build/sum.vcd
#   make decode-kinds         只看译码器：每条指令对应的控制信号
#   make riscv-tests          运行 40 个官方指令测试（第 11 章）
#   make check                上面这些全部跑一遍
#   make fv                   形式验证：每条指令的效果都符合规范（第 11 章）
#   make lint | synth         静态检查 / 综合并统计门数
# CORE=rv32_single（默认）或 rv32_pipe 选择被测的处理器；BUG=名字 换上 bugs/ 里故意写错的版本。
ROOT := $(abspath ..)

# 工具装在课程目录的 .tools/ 里时，把它们放到 PATH 最前面
empty :=
space := $(empty) $(empty)
LOCALBIN := $(wildcard $(ROOT)/.tools/oss-cad-suite/bin) $(wildcard $(ROOT)/.tools/node/node_modules/.bin)
ifneq ($(strip $(LOCALBIN)),)
export PATH := $(subst $(space),:,$(strip $(LOCALBIN))):$(PATH)
endif

IVERILOG  ?= iverilog
VVP       ?= vvp
VERILATOR ?= verilator
YOSYS     ?= yosys
IVFLAGS   ?= -g2012 -Wall -Wno-timescale
VLFLAGS   ?= --lint-only -Wall -Wno-DECLFILENAME --quiet
B         := build

PY     ?= python3 -B
RVASM  := $(PY) $(ROOT)/tools/rvasm.py
RVSIM  := $(PY) $(ROOT)/tools/rvsim.py
RVCHK   = $(PY) $(ROOT)/tools/rvcheck.py $(if $(TRAPS),--traps,)

CORE   ?= rv32_single
# 带陷入的核（第 14 章）多一个 csr.sv；对拍时模拟器也要打开陷入
TRAPS  := $(if $(filter rv32_core,$(CORE)),1,)
RTL    := rtl/alu_pkg.sv rtl/rv_pkg.sv rtl/alu.sv rtl/regfile.sv rtl/decoder.sv rtl/lsu.sv $(if $(TRAPS),rtl/csr.sv,) rtl/$(CORE).sv
# make … BUG=lsu__lh：用 bugs/lsu__lh.sv 顶替 rtl/lsu.sv（文件名里 __ 前面是被顶替的文件）
ifdef BUG
RTL    := $(subst rtl/$(firstword $(subst __, ,$(BUG))).sv,bugs/$(BUG).sv,$(RTL))
endif
# 流水线的三个开关（只对 rv32_pipe 有意义）：FORWARD=0 STALL=0 FLUSH=0 可以逐个关掉
# rv32_core 的 EARLY=1：转发的选择信号提前一拍在 ID 段算好（第 19 章，关键路径）
PIPE   := $(if $(FORWARD),_f$(FORWARD),)$(if $(STALL),_s$(STALL),)$(if $(FLUSH),_k$(FLUSH),)$(if $(EARLY),_e,)
DEFS   := -DCORE=$(CORE) $(if $(TRAPS),-DPIPE_TRAPS,) $(if $(FORWARD),-DPIPE_FORWARD=$(FORWARD),) $(if $(STALL),-DPIPE_STALL=$(STALL),) $(if $(FLUSH),-DPIPE_FLUSH=$(FLUSH),) $(if $(EARLY),-DCORE_EARLY_FWD,)
VVP_TB := $(B)/tb_$(CORE)$(if $(BUG),_$(BUG),)$(PIPE).vvp
PROGS  := sum fib li bytes call hello arith mem branch jump
# 第 12、13 章为流水线写的几个小程序：只在测流水线核的时候加进来
PIPE_PROGS := indep hz_data hz_load hz_branch sum_nop
# 第 14 章的陷入演示：只有带陷入的核能跑
TRAP_PROGS := csr ecall illegal misalign timer
ALL    := $(PROGS) $(if $(filter rv32_single,$(CORE)),,$(PIPE_PROGS)) $(if $(TRAPS),$(TRAP_PROGS),)

.SECONDARY:
.PHONY: FORCE riscv-tests check lint synth clean fv random random-irq run-all cosim-all depth cpi

$(B):
	@mkdir -p $(B)

# 程序：默认是 prog/名字.s，SRC=路径 换成另一份（比如 prog/solutions/gcd.s）
$(B)/%.hex: FORCE | $(B)
	@$(RVASM) $(if $(SRC),$(SRC),prog/$*.s) -o $@

# 有些程序有“标准答案”：停机时某个寄存器应当是多少
EXPECT_gcd = a0=21
EXPECT_ex_nop = a0=30
EXPECT_ex_syscall = a0=42

# Icarus 对 always_comb 里的结构体成员、位选择会各打印一行 "sorry: constant selects ..."：
# 它只是说这个过程块会对整个信号敏感（多算几次，结果不变）。这里把这种行滤掉，别的警告照常显示。
$(VVP_TB): FORCE | $(B)
	@$(IVERILOG) $(IVFLAGS) $(DEFS) -s tb_cpu -o $@ $(RTL) tb/tb_cpu.sv > $(B)/iverilog.log 2>&1 || (cat $(B)/iverilog.log; false)
	@grep -v "sorry: constant selects" $(B)/iverilog.log || true

run-%: $(B)/%.hex $(VVP_TB)
	@$(VVP) -n $(VVP_TB) +hex=$(B)/$*.hex +regs=$(B)/$*.regs $(PLUS)
	@$(RVCHK) $(B)/$*.hex --regs $(B)/$*.regs
	@$(if $(EXPECT_$*),$(RVSIM) $(B)/$*.hex --quiet $(if $(TRAPS),--traps,) --expect $(EXPECT_$*),true)

cosim-%: $(B)/%.hex $(VVP_TB)
	@$(VVP) -n $(VVP_TB) +hex=$(B)/$*.hex +regs=$(B)/$*.regs +trace=$(B)/$*.trace $(PLUS)
	@$(RVCHK) $(B)/$*.hex --regs $(B)/$*.regs --trace $(B)/$*.trace

wave-%: $(B)/%.hex $(VVP_TB)
	@$(VVP) -n $(VVP_TB) +hex=$(B)/$*.hex +vcd=$(B)/$*.vcd $(PLUS)

# 流水线时空图：每一拍五级里各是哪条指令（只对 CORE=rv32_pipe；VIEW="--from 5 --to 20" 选一段来看）
pipe-%: $(B)/%.hex FORCE | $(B)
	@$(IVERILOG) $(IVFLAGS) $(DEFS) -DPIPEVIEW -s tb_cpu -o $(B)/tb_pipeview$(PIPE).vvp $(RTL) tb/tb_cpu.sv > $(B)/iverilog.log 2>&1 || (cat $(B)/iverilog.log; false)
	@$(VVP) -n $(B)/tb_pipeview$(PIPE).vvp +hex=$(B)/$*.hex +pipe=$(B)/$*.pipe $(PLUS) > $(B)/$*.pipe.log 2>&1 || true
	@$(PY) $(ROOT)/tools/pipeview.py $(B)/$*.pipe $(B)/$*.hex $(VIEW)

# 流水线的账本：每个程序的指令数、周期数、停顿和改向的次数、CPI（只对 CORE=rv32_pipe）
cpi: $(addprefix $(B)/,$(addsuffix .hex,$(ALL))) FORCE | $(B)
	@$(IVERILOG) $(IVFLAGS) $(DEFS) -DPIPEVIEW -s tb_cpu -o $(B)/tb_pipeview$(PIPE).vvp $(RTL) tb/tb_cpu.sv > $(B)/iverilog.log 2>&1 || (cat $(B)/iverilog.log; false)
	@$(PY) $(ROOT)/tools/rvgen.py --emit $(B)/cpi_random --count $(N) --len $(LEN) --seed $(SEED)
	@$(PY) $(ROOT)/tools/pipestat.py --vvp $(B)/tb_pipeview$(PIPE).vvp --out $(B)/cpi $(CPIFLAGS) $(addprefix $(B)/,$(addsuffix .hex,$(ALL))) --group 官方测试 $(wildcard riscv-tests/hex/*.hex) --group 随机指令流 $(foreach i,$(shell seq $(SEED) $(shell expr $(SEED) + $(N) - 1)),$(B)/cpi_random/r$(i).hex)

# 只看译码器：程序里的每条指令，译码器给出什么控制信号
decode-%: $(B)/%.hex | $(B)
	@$(IVERILOG) $(IVFLAGS) -s tb_decoder -o $(B)/tb_decoder.vvp rtl/alu_pkg.sv rtl/rv_pkg.sv $(filter %decoder.sv bugs/decoder__%,$(RTL)) tb/tb_decoder.sv > $(B)/iverilog.log 2>&1 || (cat $(B)/iverilog.log; false)
	@$(VVP) -n $(B)/tb_decoder.vvp +hex=$(B)/$*.hex > $(B)/$*.dec
	@$(PY) $(ROOT)/tools/rvctrl.py $(B)/$*.dec

iss-%: $(B)/%.hex
	$(RVSIM) $(B)/$*.hex --trace $(if $(TRAPS),--traps,)

# 官方 rv32ui 测试：程序自己判对错，结果在 gp 里（1 = 通过）；此外默认还逐条与 rvsim 对照，SELFCHECK=1 关掉对照
riscv-tests: $(VVP_TB)
	@$(PY) $(ROOT)/tools/rvtests.py --vvp $(VVP_TB) --out $(B)/rvtests $(if $(SELFCHECK),--self-check,) $(TESTS)

# 随机指令流：N 个程序，每个约 LEN 条指令，种子从 SEED 起（第 11 章）
#   X0=0.1 让目的寄存器有一成的机会是 x0（第 13 章）
#   IRQ=7  每隔 7 拍请求一次中断，处理程序只有一条 mret（第 14 章，只对 CORE=rv32_core）
N    ?= 20
LEN  ?= 300
SEED ?= 1
random: $(VVP_TB)
	@$(PY) $(ROOT)/tools/rvgen.py --run --vvp $(VVP_TB) --out $(B)/random --count $(N) --len $(LEN) --seed $(SEED) $(if $(X0),--x0 $(X0),) $(if $(IRQ),--irq $(IRQ),)

# 带中断的随机指令流（第 14 章）：每隔 7 拍请求一次中断
random-irq: $(VVP_TB)
	@$(PY) $(ROOT)/tools/rvgen.py --run --vvp $(VVP_TB) --out $(B)/random_irq --count $(N) --len $(LEN) --seed $(SEED) --irq $(if $(IRQ),$(IRQ),7)

# 全部示例程序：run-all 只比停机时的寄存器，cosim-all 逐条对照
# （timer 的结果取决于中断来的时刻，模拟器自己跑一遍对不上，只能逐条对拍）
run-all: $(addprefix run-,$(filter-out timer,$(ALL)))
cosim-all: $(addprefix cosim-,$(ALL))

check: cosim-all riscv-tests random $(if $(TRAPS),random-irq,)
	@echo "CHECK PASS：$(CORE)"

# 形式验证：任意指令、任意寄存器内容下，每条指令的效果都符合 tb/rv_spec.sv（第 11 章）
#   make fv [MODE=bmc|prove|cover] [DEPTH=6] [BUG=…] [MISALIGNED=1]
MODE  ?= bmc
DEPTH ?= 6
fv:
	@$(PY) $(ROOT)/tools/rvformal.py --core $(CORE) --rtl "$(RTL)" --mode $(MODE) --depth $(DEPTH) --name fv_$(CORE)$(if $(BUG),_$(BUG),)$(PIPE)$(if $(MISALIGNED),_misaligned,)_$(MODE) --defs "$(DEFS)" $(if $(filter rv32_single,$(CORE)),--same-cycle-bus,) $(if $(MISALIGNED)$(TRAPS),--misaligned,) $(FVFLAGS)

lint:
	$(VERILATOR) $(VLFLAGS) --top-module $(CORE) $(RTL)

synth: | $(B)
	$(YOSYS) -q -p "read_verilog -sv $(DEFS) $(RTL) tb/core_top.sv; synth -top core_top -flatten; tee -o $(B)/$(CORE)$(PIPE).stat stat"
	@cat $(B)/$(CORE)$(PIPE).stat

# 逻辑级数：寄存器到寄存器之间，最长的组合路径要穿过多少级门（第 12 章；ltp = longest topological path）
# 和第 4 章量加法器时一样，不让 ABC 重新组织逻辑（-noabc）：量出来的就是代码写出来的结构
DEPTH_FLOW ?= synth -top depth_top -flatten -noabc
depth: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(DEFS) $(RTL) tb/depth_top.sv; $(DEPTH_FLOW); tee -o $(B)/depth_$(CORE)$(PIPE).txt ltp -noff"
	@$(PY) $(ROOT)/tools/ltpsum.py $(B)/depth_$(CORE)$(PIPE).txt

clean:
	rm -rf $(B)

FORCE:
