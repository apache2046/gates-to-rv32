# “把处理器测到放心”一章用的命令，都在 cpu/single 里运行：
#   make junk                  拿随机的数当程序，能执行几条
#   make shrink BUG=名字       把一个失败的随机程序自动缩短。SEED= 换种子，GENFLAGS=--wide 换一类程序，SRC= 用自己的程序
#   make cover                 四套测试各碰到了哪些要紧的情形
#   make matrix                七份改坏的处理器 × 六道防线，每一格都是一次真实的运行
#   make mutants               自动埋几百处错误，给每种测试打分（MUTANTS=300，JOBS=几件事同时做）
#   make dpi-sum               同步推进的另一种写法：测试台是 SystemVerilog，参考模型经 DPI-C 来调用；make dpi 检查它抓得住错误
#   make speed                 几种核对方式的速度；make budget 每一种检查要花多少时间
#   make rvformal              用社区的规范 riscv-formal 再查一遍（ONLY="insn_lw reg" 只查几项）；第一次先 make rvformal-install
#   make ex-名字               检查练习：mystery hole assume trio
junk:
	@$(PY) verif/junk.py $(if $(JSON),--json)

shrink: $(VVP_TB)
	@$(PY) verif/shrink.py --vvp $(VVP_TB) $(or $(SRC),--seed $(SEED) --len $(LEN) $(filter --wide,$(GENFLAGS))) $(if $(LOOSE),--loose) $(if $(JSON),--json)

cover: | $(B)
	@$(PY) verif/cover.py $(if $(JSON),--json)

matrix: | $(B)
	@$(PY) verif/matrix.py $(if $(JSON),--json)

MUTANTS ?= 300
JOBS ?= 2
mutants: $(ROOT)/iss/build/libiss.a | $(B)
	@$(PY) verif/mutants.py --n $(MUTANTS) --jobs $(JOBS) --files "$(RTL)" $(if $(JSON),--json)

# ── DPI-C ──  -Wno-lint 的理由和 cpu.mk 里一样：处理器自己的静态检查由 make lint 做
DPISIM = $(B)/dpi_$(TAG)/sim
$(DPISIM): $(SOURCES) $(TB)/machine.sv verif/dpi/tb_dpi.sv verif/dpi/ref_dpi.cpp $(ROOT)/iss/build/libiss.a | $(B)
	@$(VERILATOR) --binary -O3 --x-assign fast --x-initial fast -Wno-lint -Wno-style -Wno-TIMESCALEMOD $(DEFS) \
	    --top-module tb_dpi -Mdir $(B)/dpi_$(TAG) -o sim $(SOURCES) $(TB)/machine.sv verif/dpi/tb_dpi.sv \
	    $(abspath verif/dpi/ref_dpi.cpp) $(ROOT)/iss/build/libiss.a -CFLAGS "-I$(ROOT)/iss" \
	    > $(B)/dpi_$(TAG).log 2>&1 || (cat $(B)/dpi_$(TAG).log; false)
dpi-%: $(B)/%.hex $(DPISIM)
	@$(DPISIM) +verilator+quiet +hex=$(B)/$*.hex | grep -v "Verilog .finish" | tee $(B)/$*.dpi
	@grep -q "^PASS" $(B)/$*.dpi
dpi: dpi-sum dpi-jump
	@if $(MAKE) -s dpi-jump BUG=core_single__jalr > $(B)/dpi.log 2>&1; then echo "FAIL  dpi：没有抓住 jalr 的错误"; exit 1; fi
	@grep -q "第 11 条指令不一致" $(B)/dpi.log || { cat $(B)/dpi.log; exit 1; }
	@echo "PASS  dpi：正确的处理器通过，改坏的那颗抓住了"

speed budget: | $(B)
	@$(PY) verif/$@.py $(if $(JSON),--json)

rvformal-install:
	@$(PY) rvfi/run.py --install
rvformal: | $(B)
	@$(PY) rvfi/run.py --files "$(SOURCES)" --jobs $(JOBS) $(if $(ONLY),--only $(subst $(space),$(comma),$(strip $(ONLY)))) $(if $(MISALIGNED),--misaligned) $(if $(CARELESS),--careless)

# ── 练习 ──
ex-mystery: | $(B)
	@$(MAKE) -s vsim-rvtests vsim-random fv DUT=$(EXDIR)/mystery/lsu.sv
	@echo "PASS  mystery：测试和形式验证都通过了"
ex-hole: $(B)/tb_$(CORE).vvp | $(B)
	@$(MAKE) -s $(B)/tb_$(CORE)_$(CORE)__list.vvp BUG=$(CORE)__list
	@$(PY) ex/judge_hole.py $(EXDIR)/hole.py $(B)/tb_$(CORE).vvp $(B)/tb_$(CORE)_$(CORE)__list.vvp
ex-assume: | $(B)
	@$(PY) ex/judge_assume.py $(EXDIR)/assume/fv_align.sv
ex-trio: | $(B)
	@$(PY) ex/judge_trio.py $(EXDIR)/trio
.PHONY: junk shrink cover matrix mutants dpi speed budget rvformal-install rvformal ex-mystery ex-hole ex-assume ex-trio
