# cpu/trap —— core_trap：五级流水加上 CSR、异常和中断。通用的目标见 ../cpu.mk 开头，常用的有：
#   make iss-ecall                 只在模拟器上跑，看 trap 怎样进去、怎样回来
#   make cosim-ecall               在处理器上跑，逐条指令核对
#   make vsim-rvtests MAP=platform SUITES=rv32mi         官方的机器模式测试（大地图）
# 带中断的随机程序（测试台每 37 个周期请求一次）：
#   make random GENFLAGS="--inject 37"                   Icarus
#   make vsim-random GENFLAGS="--inject 37" PLUS="+irq=37"      Verilator，快得多
# 这一章才有的：
#   make pipe-ecall                时空图：每条指令每个周期在哪一段。VIEW="--from 5 --to 20" 选一段
#   make fv-irq                    第二份形式验证：SYSTEM 指令随便取，中断线随时变（fv_trap.sv）
CORE    = core_trap
RTL     = $(COMMON)/alu_pkg.sv $(COMMON)/rv_pkg.sv $(COMMON)/alu.sv $(COMMON)/regfile.sv \
          $(COMMON)/decoder.sv $(COMMON)/lsu.sv csr.sv core_trap.sv
PROGS   = sum fib li bytes call hello arith mem branch jump indep hz_data hz_load hz_branch sum_nop \
          csr ecall illegal misalign wrongpath twice order timer tick tickv vector nest
# 和时间无关的程序，停机时的寄存器可以直接核对；RESULTS 里的几个有中断，只看 a0
STEADY  = csr ecall illegal misalign wrongpath twice order
RESULTS = tick=5050 tickv=5050 vector=951
EXPECT_csr       = a0=0,a1=0x12345678,a4=0x12345605,a6=31,a7=0x40000100
EXPECT_ecall     = a0=1121
EXPECT_illegal   = a0=3
EXPECT_misalign  = a0=0x46,a2=0x11223344,a4=0xffff3344
EXPECT_wrongpath = a0=8
EXPECT_twice     = a0=0x1880,a1=4
EXPECT_order     = a0=0x42b
ISA     = rv32i_zicsr_zicntr
TRAPS   = 1
FVDEPTH = 10
# 大地图上 ebreak 是断点异常，小地图上用它停机
PARAMS  = EBREAK_HALTS
ifeq ($(MAP),platform)
EBREAK_HALTS = 0
endif
# abc bmc3 只给第一份环境用；fv-irq 的状态多，还是 bitwuzla 快
fv: FVFLAGS = $(if $(filter bmc,$(MODE)),--engine "abc bmc3")
CHECKS  = lint cosim-all results umode rvtests mi random random-irq vsim-rvtests vsim-irq fv fv-alive fv-irq caught solutions
EX      = syscall storm clobber wake fencei mulemu
# 不改文件就换掉程序里 .equ 定下的数：make cosim-nest EQU="NEST=0"
ifneq ($(EQU),)
EQUPROG := $(lastword $(subst -, ,$(firstword $(MAKECMDGOALS))))
SRC := $(shell mkdir -p build && sed -E 's/^( *\.equ +$(word 1,$(subst =, ,$(EQU))), *)[^ \#]+/\1$(word 2,$(subst =, ,$(EQU)))/' prog/$(EQUPROG).s > build/$(EQUPROG)_equ.s && echo build/$(EQUPROG)_equ.s)
endif
include ../cpu.mk

# ── 时空图 ──  同一个测试台，多编译一个只看不动的观察口 trapview.sv
PIPE_TB = $(B)/pv_$(TAG).vvp
$(PIPE_TB): FORCE | $(B)
	$(call iv,$(IVFLAGS) $(DEFS) -DMONITOR=trapview -s tb_cpu -o $@ $(SOURCES) $(TB)/machine.sv $(TB)/tb_cpu.sv trapview.sv)

pipe-%: $(B)/%.hex $(PIPE_TB)
	@$(VVP) -n $(PIPE_TB) +hex=$(B)/$*.hex +pipe=$(B)/$*.pipe $(PLUS) > $(B)/$*.pipe.log 2>&1 || true
	@$(PY) $(T)/pipeview.py $(B)/$*.pipe $(B)/$*.hex $(VIEW)

# make result-tick       在处理器上跑完，逐条核对，再打印停机时的 a0。和时间有关的程序不能用 make run-…：
#                        那个目标让模拟器自己从头跑，可是它没有周期，中断落在别处，寄存器自然不同
result-%: cosim-%
	@printf '$* 停机时 a0 = %d（0x%x）\n' 0x$$(sed -n 11p $(B)/$*.regs) 0x$$(sed -n 11p $(B)/$*.regs)

# ── 中断的时间账 ──
# make irq-tick          程序里第 NTH 次中断（默认第一次），每个周期花在哪里
irq-%: $(B)/%.hex $(PIPE_TB)
	@$(PY) $(T)/rvasm.py $(or $(SRC),$(wildcard prog/$*.s),$(PROGDIR)/$*.s) -o $(B)/$*.hex --symbols $(B)/$*.sym
	@$(VVP) -n $(PIPE_TB) +hex=$(B)/$*.hex +pipe=$(B)/$*.pipe $(PLUS) > $(B)/$*.pipe.log 2>&1 || true
	@$(PY) irqtime.py one $(B)/$*.pipe $(B)/$*.sym --nth $(or $(NTH),1) $(IRQFLAGS)

# make who-nest          谁在什么时候占着处理器：主程序，handler，handler 里的 handler
who-%: $(B)/%.hex $(PIPE_TB)
	@$(VVP) -n $(PIPE_TB) +hex=$(B)/$*.hex +pipe=$(B)/$*.pipe +trace=$(B)/$*.trace $(PLUS) > $(B)/$*.pipe.log
	@$(PY) irqtime.py levels $(B)/$*.pipe $(B)/$*.trace $(IRQFLAGS)

# make steps             页面上“一步一步走”的数据：四个程序在处理器上各跑一遍，再逐步拆开（STEPFLAGS=--json）
SCENES = ecall illegal misalign timer
steps: $(addprefix $(B)/,$(addsuffix .trace,$(SCENES)))
	@$(PY) steps.py $(SCENES) $(STEPFLAGS)
$(B)/%.trace: $(B)/%.hex $(VVP_TB)
	@$(VVP) -n $(VVP_TB) +hex=$(B)/$*.hex +trace=$@ > $(B)/$*.steps.log

# make irqwait           N 个随机程序，每 EVERY 个周期请求一次：从请求到响应等了多久
EVERY ?= 61
irqwait: $(PIPE_TB)
	@rm -rf $(B)/irqwait
	@$(PY) $(T)/rvgen.py --emit $(B)/irqwait $(GEN) --inject $(EVERY)
	@for h in $(B)/irqwait/*.hex; do $(VVP) -n $(PIPE_TB) +hex=$$h +pipe=$${h%.hex}.pipe +irq=$(EVERY) > /dev/null || exit 1; done
	@$(PY) irqtime.py wait $(B)/irqwait/*.pipe $(IRQFLAGS)

# ── 练习 ──  五道汇编的由 judge.py 检查，TRY=文件 换一份来查；fencei 改的是处理器本身
$(addprefix ex-,$(filter-out fencei,$(EX))): ex-%: $(VVP_TB)
	@$(PY) judge.py $* $(or $(TRY),$(wildcard $(EXDIR)/$*.s $(EXDIR)/$*.txt)) --vvp $(VVP_TB)

FENCEI = DUT=$(EXDIR)/fencei/core_trap.sv
ex-fencei:
	@$(MAKE) -s rvtests MAP=platform TESTS=fence_i ISA=rv32i_zicsr_zifencei_zicntr $(FENCEI)
	@$(MAKE) -s random N=10 ISA=rv32i_zicsr_zifencei_zicntr GENFLAGS="--mix patch=15 --inject 61" $(FENCEI)
	@$(MAKE) -s rvtests $(FENCEI)
	@echo "PASS  fencei：官方测试 fence_i、边跑边改指令的随机程序都通过，原来的 41 个测试也还是对的"

# ── 第二份形式验证 ──  14 个周期正好够走完一次中断的进和出。这里用 bitwuzla，比默认的 yices 快得多
IRQDEPTH ?= 14
fv-irq: | $(B)
	@$(PY) $(TB)/fv.py --env fv_trap.sv --files "$(SOURCES)" --defs "$(DEFS)" --mode $(MODE) --depth $(IRQDEPTH) \
	    --engine "smtbmc bitwuzla" --name fvirq_$(TAG)_$(MODE) $(FVFLAGS)

# ── 错误和防线的对照表 ──  有自己的缓存，源文件不变就不重跑。全部重跑要几十分钟
.PHONY: matrix caught results irqwait steps fv-irq mi random-irq vsim-irq umode
matrix: ; @$(PY) matrix.py $(MATRIXFLAGS)

# ── make check 里这一章才有的几项 ──
results: $(addprefix run-,$(STEADY))
	@for r in $(RESULTS); do $(MAKE) -s result-$${r%=*} | grep "停机时 a0 = $${r#*=}（" || { echo "FAIL  $${r%=*}：停机时 a0 应当是 $${r#*=}"; exit 1; }; done
caught:     ; @$(PY) matrix.py --quick
mi:         ; @$(MAKE) -s rvtests MAP=platform TESTS="--suite rv32mi,course --skip irq_plic"
random-irq: ; @$(MAKE) -s random GENFLAGS="--inject 37"
vsim-irq:   ; @$(MAKE) -s vsim-random N=100 GENFLAGS="--inject 37" PLUS="+irq=37" VSFLAGS="--max 100000"
umode: | $(B)
	@$(MAKE) -s iss-umode MAP=platform ISA=rv32iu_zicsr > $(B)/umode.log
	@grep -q "串口输出：A!" $(B)/umode.log && echo "PASS  umode：在模拟器上输出 A!" || { echo "FAIL  umode：输出不对"; exit 1; }
