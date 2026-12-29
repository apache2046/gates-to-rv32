# cpu/cpu.mk：每一颗处理器的 Makefile 都 include 这一份。
#
# 目录里的 Makefile 写清这几样，再 include ../cpu.mk：
#   CORE     顶层模块名                            RTL     源文件，按编译的先后排好；公用的写 $(COMMON)/alu.sv
#   PROGS    示例程序的名字                        PARAMS  可以从命令行改的参数，例如 FORWARD STALL FLUSH
#   ISA      指令集，默认 rv32i                    MAP     small（默认）或 platform，存储器地图
#   ONE_PORT = 1  存储器接口是一个带握手的口       TRAPS = 1  有 CSR、异常和中断
#   FVDEPTH  形式验证默认看多少个周期
#
# 运行一个程序（先找本目录的 prog/，再找 cpu/prog/）：
#   make run-sum          汇编 → 在处理器上仿真 → 停机时的寄存器和模拟器核对
#   make cosim-sum        同上，但逐条指令核对
#   make vsim-sum         改用 Verilator 仿真，同步推进、逐条核对（lock-step）
#   make wave-sum         仿真并写出波形 build/sum.vcd
#   make iss-sum          只在模拟器上跑，打印每一条指令
#   make decode-kinds     只看译码器：每条指令对应的控制信号
# 成批的检查：
#   make run-all | cosim-all        PROGS 里的全部程序
#   make rvtests | vsim-rvtests     官方指令测试（SELFCHECK=1 只看测试自己的结论，TESTS="add lw" 只跑几个）
#   make random  | vsim-random      随机程序：N 个，每个约 LEN 条指令，种子从 SEED 开始
#   make vsim-wide                  平常的随机程序里没有的：往回跳的 jal、贴着上限的距离、绕过 2^32 的地址（WIDE 个）
#   make fv                         形式验证：MODE=bmc|prove|cover  DEPTH=周期数  MISALIGNED=1
#   make fv ALIVE=1                 再多查一件事：处理器不会停住，最多空 MAXGAP 个周期就要退休一条
#   make lint | synth | depth       静态检查 / 综合并统计 / 最长路径有几级门
#   make area                       每个模块各要多少个晶体管（估计；JSON=1 输出给画图脚本）
#   make fpga-ecp5 | fpga-ice40     连同 64 个字的存储器放进一块 FPGA：资源和最高频率（SEEDS=3）
#                                   NOMEM=1 只放处理器；BRAM=1 换成 4 KiB 的块 RAM（只对 ONE_PORT 的处理器）
#   make check                      以上最要紧的几项全部跑一遍
# 换掉一个源文件（检验测试抓不抓得住错误，或者检查练习）：
#   BUG=lsu__lh           用 bugs/lsu__lh.sv 顶替 lsu.sv（文件名里 __ 前面的部分说明顶替谁）
#   DUT=ex/decoder.sv     用任意一个文件顶替同名的源文件
# 其他：PLUS="+lat=3" 原样交给仿真程序；SRC=路径 换一个汇编程序。

ifneq ($(words $(CURDIR)),1)
$(error 课程文件夹的路径里有空格，make 会找不到工具，请挪到没有空格的地方：$(CURDIR))
endif
ROOT   := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
COMMON  ?= ../common
TB      ?= ../tb
PROGDIR ?= ../prog

# 工具装在课程目录的 .tools/ 里，把它们放到 PATH 最前面（SHELL 为什么写 env bash，见 labs/common.mk）
SHELL := /usr/bin/env bash
empty :=
space := $(empty) $(empty)
comma := ,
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
PY        ?= python3 -B
T         := $(ROOT)/tools
B         := build

ISA     ?= rv32i
MAP     ?= small
FVDEPTH ?= 6
SIMMAP   = --map $(MAP) --isa $(ISA)

# ── 顶替源文件 ──
SWAP    := $(or $(DUT),$(if $(BUG),bugs/$(BUG).sv))
SWAPPED := $(firstword $(subst __, ,$(basename $(notdir $(SWAP))))).sv
ifneq ($(SWAP),)
ifeq ($(filter $(SWAPPED),$(notdir $(RTL))),)
$(error 源文件里没有 $(SWAPPED)，$(SWAP) 顶替不了谁)
endif
endif
SOURCES  = $(foreach f,$(RTL),$(if $(filter $(SWAPPED),$(notdir $(f))),$(SWAP),$(f)))

# ── 参数与宏 ──  PARAMS = FORWARD STALL 时，make … FORWARD=0 会变成例化时的 .FORWARD(0)
GIVEN    = $(strip $(foreach p,$(PARAMS),$(if $($(p)),$(p))))
OVERRIDE = $(foreach p,$(GIVEN),$(comma).$(p)($($(p))))
DEFS     = -DCORE=$(CORE) $(if $(GIVEN),'-DCORE_PARAMS=$(subst $(space),,$(OVERRIDE))') $(if $(ONE_PORT),-DONE_PORT) \
           $(if $(TRAPS),-DTRAPS) $(if $(filter platform,$(MAP)),-DPLATFORM)
# 每一种配置编译到自己的文件名，互不覆盖。DUT= 的文件可能同名不同目录（ex/… 和 sol/…），所以带上目录
SWAPTAG  = $(basename $(notdir $(SWAP)))$(if $(DUT),_$(subst /,_,$(patsubst %/,%,$(dir $(DUT)))))
TAG      = $(CORE)$(if $(SWAP),_$(SWAPTAG))$(subst $(space),,$(foreach p,$(GIVEN),_$(p)$($(p))))$(if $(filter platform,$(MAP)),_platform)
VVP_TB   = $(B)/tb_$(TAG).vvp
VSIM     = $(B)/v_$(TAG)/sim

.SECONDARY:
.PHONY: FORCE help run-all cosim-all rvtests vsim-rvtests random vsim-random vsim-wide fv fv-alive lint synth depth area check solutions clean
help:
	@echo "$(CORE)：make run-名字 | cosim-名字 | vsim-名字 | wave-名字 | iss-名字 | decode-名字"
	@echo "         make run-all cosim-all rvtests vsim-rvtests random vsim-random fv lint synth depth check clean"
	@echo "示例程序：$(PROGS)"
	@echo "开关：BUG= DUT= N= LEN= SEED= MODE= DEPTH= PLUS= SRC= $(addsuffix =,$(PARAMS))"

$(B):
	@mkdir -p $(B)

# ── 程序 ──
$(B)/%.hex: FORCE | $(B)
	@$(PY) $(T)/rvasm.py $(or $(SRC),$(wildcard prog/$*.s),$(PROGDIR)/$*.s) $(if $(filter platform,$(MAP)),--base 0x80000000) -o $@

# ── Icarus ──  编译信息里滤掉一句无害的提示 "sorry: constant selects in always_* …"（见附录）；退出码只留 8 位，正好 256 个错误时是 0，所以另外看有没有“N error(s)”
define iv
	@$(IVERILOG) $(1) 2> $@.log; rc=$$?; grep -v "sorry: constant selects in always_" $@.log >&2; if grep -q "^[0-9]* error(s) during" $@.log; then rc=1; fi; exit $$rc
endef

$(VVP_TB): FORCE | $(B)
	$(call iv,$(IVFLAGS) $(DEFS) $(EXTRA_DEFS) -s tb_cpu -o $@ $(SOURCES) $(TB)/machine.sv $(TB)/tb_cpu.sv $(EXTRA_TB))

run-%: $(B)/%.hex $(VVP_TB)
	@$(VVP) -n $(VVP_TB) +hex=$(B)/$*.hex +regs=$(B)/$*.regs $(PLUS)
	@$(PY) $(T)/rvcheck.py $(B)/$*.hex --regs $(B)/$*.regs $(SIMMAP)
	@$(if $(EXPECT_$*),$(PY) $(T)/rvsim.py $(B)/$*.hex --quiet $(SIMMAP) --expect $(EXPECT_$*),true)

# 程序跑飞、遇到非法指令时，仿真自己会报错退出；记录还在，所以照样去比，指出从哪一条开始不对
cosim-%: $(B)/%.hex $(VVP_TB)
	@rc=0; $(VVP) -n $(VVP_TB) +hex=$(B)/$*.hex +regs=$(B)/$*.regs +trace=$(B)/$*.trace $(PLUS) || rc=1; \
	  $(PY) $(T)/rvcheck.py $(B)/$*.hex --regs $(B)/$*.regs --trace $(B)/$*.trace $(SIMMAP) || rc=1; exit $$rc

wave-%: $(B)/%.hex $(VVP_TB)
	@$(VVP) -n $(VVP_TB) +hex=$(B)/$*.hex +vcd=$(B)/$*.vcd $(PLUS)

iss-%: $(B)/%.hex
	@$(PY) $(T)/rvsim.py $(B)/$*.hex --trace $(SIMMAP)

# 译码器单独拿出来：只编译两个包、译码器和它的小测试台
$(B)/tb_decoder.vvp: FORCE | $(B)
	$(call iv,$(IVFLAGS) -s tb_decoder -o $@ $(foreach f,$(SOURCES),$(if $(filter alu_pkg rv_pkg decoder,$(firstword $(subst __, ,$(basename $(notdir $(f)))))),$(f))) $(TB)/tb_decoder.sv)
decode-%: $(B)/%.hex $(B)/tb_decoder.vvp
	@$(VVP) -n $(B)/tb_decoder.vvp +hex=$(B)/$*.hex > $(B)/$*.dec
	@$(PY) $(TB)/ctrltab.py $(B)/$*.dec

run-all: $(addprefix run-,$(PROGS))
cosim-all: $(addprefix cosim-,$(PROGS))

# 官方指令测试：程序自己判对错（停机时 gp = 1 是通过）；默认还逐条和模拟器对照
rvtests: $(VVP_TB)
	@$(PY) $(T)/rvtests.py --vvp $(VVP_TB) --out $(B)/rvtests $(SIMMAP) $(if $(SELFCHECK),--self-check) $(TESTS)

# ── Verilator + lock-step ──  源文件没有变就不重新编译。
# -Wno-lint：处理器自己的静态检查由 make lint 做；这里连着 machine.sv 一起编译，它有意留着用不到的线
$(ROOT)/iss/build/libiss.a: $(wildcard $(ROOT)/iss/*.cpp $(ROOT)/iss/*.h)
	@$(MAKE) -s -C $(ROOT)/iss all > /dev/null
$(VSIM): $(SOURCES) $(TB)/machine.sv $(TB)/sim_main.cpp $(ROOT)/iss/build/libiss.a | $(B)
	@$(VERILATOR) --cc --exe --build -O3 --x-assign fast --x-initial fast --noassert -Wno-lint -Wno-style -Wno-TIMESCALEMOD \
	    $(DEFS) $(EXTRA_DEFS) --top-module machine -Mdir $(B)/v_$(TAG) -o sim $(SOURCES) $(TB)/machine.sv $(abspath $(TB)/sim_main.cpp) \
	    $(ROOT)/iss/build/libiss.a -CFLAGS "-std=c++17 -O2 -I$(ROOT)/iss $(if $(filter platform,$(MAP)),-DPLATFORM)" \
	    > $(B)/v_$(TAG).log 2>&1 || (cat $(B)/v_$(TAG).log; false)

vsim-%: $(B)/%.hex $(VSIM)
	@$(VSIM) --isa $(ISA) $(VSFLAGS) $(PLUS) $(B)/$*.hex

SUITES ?= rv32ui
vsim-rvtests: $(VSIM)
	@$(VSIM) --isa $(ISA) --tests --quiet $(VSFLAGS) $(PLUS) $(foreach s,$(SUITES),$(filter-out %/ma_data.hex,$(wildcard $(ROOT)/cpu/tests/hex/$(MAP)/$(s)/*.hex)))

# ── 随机程序 ──
N    ?= 20
LEN  ?= 300
SEED ?= 1
GEN   = --count $(N) --len $(LEN) --seed $(SEED) $(SIMMAP) $(GENFLAGS)
random: $(VVP_TB)
	@$(PY) $(T)/rvgen.py --run --vvp $(VVP_TB) --out $(B)/random $(GEN)

vsim-random: $(VSIM)
	@rm -rf $(B)/vrandom
	@$(PY) $(T)/rvgen.py --emit $(B)/vrandom $(GEN)
	@$(VSIM) --isa $(ISA) --quiet $(VSFLAGS) $(PLUS) $(B)/vrandom/*.hex

# rvgen.py 的 --wide。不并进上面两个目标，因为书里引用了它们数出来的数
WIDE ?= 50
vsim-wide: $(VSIM)
	@rm -rf $(B)/vwide
	@$(PY) $(T)/rvgen.py --emit $(B)/vwide $(GEN) --count $(WIDE) --wide
	@$(VSIM) --isa $(ISA) --quiet $(VSFLAGS) $(PLUS) $(B)/vwide/*.hex

# ── 形式验证 ──  任意指令、任意寄存器内容、任意存储器内容下，每条指令的效果都符合 tb/rv_spec.sv
MODE  ?= bmc
DEPTH ?= $(FVDEPTH)
MAXGAP ?= 4
fv: | $(B)
	@$(PY) $(TB)/fv.py --files "$(SOURCES)" --defs "$(DEFS) $(if $(MISALIGNED),-DMISALIGNED) $(if $(ALIVE),-DMAXGAP=$(MAXGAP))" --mode $(MODE) --depth $(DEPTH) \
	    --name fv_$(TAG)$(if $(MISALIGNED),_misaligned)$(if $(ALIVE),_alive)_$(MODE) $(FVFLAGS)
fv-alive:
	@$(MAKE) -s fv ALIVE=1

# ── 静态检查、综合、逻辑级数 ──
lint:
	$(VERILATOR) $(VLFLAGS) --top-module $(CORE) $(SOURCES)

synth: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(subst ',,$(DEFS)) $(SOURCES) $(TB)/synth_top.sv; synth -top synth_top -flatten; tee -q -o $(B)/$(TAG).stat stat"
	@cat $(B)/$(TAG).stat

# -noabc：不让工具重新组织逻辑，数出来的就是代码写出来的结构
depth: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(subst ',,$(DEFS)) $(SOURCES) $(TB)/depth_top.sv; synth -top depth_top -flatten -noabc; tee -q -o $(B)/depth_$(TAG).txt ltp -noff; tee -q -a $(B)/depth_$(TAG).txt stat"
	@$(PY) $(T)/ltpsum.py $(B)/depth_$(TAG).txt

area:
	@$(PY) $(TB)/area.py --top $(CORE) --files "$(SOURCES)" $(if $(JSON),--json)

SEEDS ?= 3
fpga-%: | $(B)
	@$(PY) $(TB)/fpga.py $* --files "$(SOURCES)" --defs "$(DEFS)" --name $(TAG)$(if $(NOMEM),_nomem)$(if $(BRAM),_bram) --seeds $(SEEDS) $(if $(NOMEM),--top synth_top) $(if $(BRAM),--top bram_top)

# ── 练习 ──  各目录的 Makefile 里定义 ex-名字；加 SOL=1 改为检查参考答案
EXDIR = $(if $(SOL),sol,ex)
solutions: | $(B)
	@for e in $(EX); do $(MAKE) -s ex-$$e SOL=1 > $(B)/ex_$$e.log 2>&1 && echo "PASS  练习 $$e 的参考答案" || { cat $(B)/ex_$$e.log; echo "FAIL  练习 $$e 的参考答案"; exit 1; }; done

CHECKS ?= lint cosim-all rvtests random vsim-rvtests vsim-random fv solutions
# CHECKS 里有随机程序的，自动再加上 vsim-wide
check: $(CHECKS) $(if $(filter random vsim-random,$(CHECKS)),vsim-wide)
	@echo "CHECK PASS：$(CORE)"

clean:
	rm -rf $(B)

FORCE:

include $(ROOT)/tools/grade.mk
