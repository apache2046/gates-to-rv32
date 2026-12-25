# cpu/multi：多周期处理器。每条命令是什么意思，见 ../cpu.mk 开头。这一章常用的有：
#   make run-sum                     在处理器上跑 sum.s，停机时的寄存器和模拟器核对
#   make path                        每一类指令，每个周期做了什么
#   make cosim-sum PLUS=+lat=3       存储器每次访问先等 3 个周期，逐条核对
#   make cosim-sum PLUS=+jitter=1    等待改成 0 – 7 之间的随机数，1 是种子
#   make waits                       41 个官方测试，存储器快慢各种情形都跑一遍
#   make rvtests DUT=alt/prefetch/core_multi.sv     换一份改进过的处理器，跑同一套测试
#   make cpi                         几种改进，存储器快慢不同时各要几个周期
#   make area | fpga-ice40 BRAM=1    多大 / 连同 4 KiB 块 RAM 能跑多快
#   make ex-名字                     检查练习：table count fixwait merge serial
#   make check                       全部检查
CORE     = core_multi
RTL      = $(COMMON)/alu_pkg.sv $(COMMON)/rv_pkg.sv $(COMMON)/alu.sv regfile_1r.sv \
           $(COMMON)/decoder.sv $(COMMON)/lsu.sv core_multi.sv
PROGS    = sum fib li bytes call hello arith mem branch jump
ONE_PORT = 1
FVDEPTH  = 8
EX       = table count fixwait merge serial
FVFLAGS  = $(if $(filter bmc,$(MODE)),--engine "abc bmc3")
MAXGAP   = 3
CHECKS   = lint path cosim-all rvtests random vsim-rvtests vsim-random waits fv fv-alive caught variants solutions
include ../cpu.mk

# ── 每个周期做了什么 ──
$(B)/tb_path.vvp: FORCE | $(B)
	$(call iv,$(IVFLAGS) $(DEFS) -s tb_path -o $@ $(SOURCES) $(TB)/machine.sv path/tb_path.sv)
path: $(B)/tb_path.vvp
	@$(PY) $(T)/rvasm.py path/path.s -o $(B)/path.hex
	@$(VVP) -n $< +hex=$(B)/path.hex > $(B)/path.out || { cat $(B)/path.out; exit 1; }
	@$(PY) path/path.py $(B)/path.out $(if $(JSON),--json)

# ── 存储器让它等多久都要对 ──
waits: $(VSIM)
	@for p in +lat=1 +lat=5 +jitter=1 +jitter=2; do echo "$$p"; $(MAKE) -s vsim-rvtests PLUS=$$p || exit 1; done

# ── 改坏的处理器要被抓住：前两份在快的存储器上全对，一等就错；第三份正好相反，存储器快的时候才错 ──
caught:
	@$(MAKE) -s vsim-rvtests BUG=core_multi__nowait > /dev/null && $(MAKE) -s vsim-rvtests BUG=core_multi__hold > /dev/null
	@for d in "bugs/core_multi__nowait.sv PLUS=+lat=1" "bugs/core_multi__hold.sv PLUS=+lat=1" "alt/prefetch_stale/core_multi.sv PLUS=+lat=0"; do \
	  if $(MAKE) -s vsim-rvtests DUT=$$d > $(B)/caught.log 2>&1; then echo "FAIL  $${d% *} 没有被抓住"; exit 1; else echo "PASS  $${d% *} 被抓住了"; fi; done

# ── 改进过的几份：同一套测试 ──
variants:
	@for d in alt/prefetch/core_multi.sv alt/both/core_multi.sv; do for p in +lat=0 +lat=2 +jitter=4; do $(MAKE) -s vsim-rvtests DUT=$$d PLUS=$$p || exit 1; done; done
cpi:
	@$(PY) cpi.py $(if $(JSON),--json)

# ── 练习 ──
ex-table ex-count: ex-%: | $(B)
	@$(PY) ex/judge.py $* $(EXDIR)/$*.txt
ex-fixwait: | $(B)
	@echo "存储器每次先等 2 个周期："
	@$(MAKE) -s cosim-mem DUT=$(EXDIR)/fixwait/core_multi.sv PLUS="+lat=2 +max=20000"
	@$(MAKE) -s vsim-rvtests DUT=$(EXDIR)/fixwait/core_multi.sv PLUS=+jitter=1
	@echo "PASS  fixwait：存储器慢的时候也对了"
ex-merge: | $(B)
	@$(PY) ex/judge.py merge $(EXDIR)/merge/core_multi.sv
# 串行 ALU：先单独核对十种运算，再装进会等它的处理器跑官方测试，最后看面积
SERIAL = CORE=core_serial DUT=$(EXDIR)/serial/alu_serial.sv RTL="$(COMMON)/alu_pkg.sv $(COMMON)/rv_pkg.sv sol/serial/alu_serial.sv \
         regfile_1r.sv $(COMMON)/decoder.sv $(COMMON)/lsu.sv alt/serial/core_serial.sv"
$(B)/ex_serial.vvp: FORCE | $(B)
	$(call iv,$(IVFLAGS) -s tb_alu_serial -o $@ $(COMMON)/alu_pkg.sv $(COMMON)/alu.sv $(EXDIR)/serial/alu_serial.sv ex/tb_alu_serial.sv)
ex-serial: $(B)/ex_serial.vvp
	@$(VVP) -n $<
	@$(MAKE) -s vsim-rvtests $(SERIAL)
	@$(PY) ex/judge.py area alu_serial 3000 $(COMMON)/alu_pkg.sv $(EXDIR)/serial/alu_serial.sv
serial-area:
	@$(MAKE) -s area $(SERIAL)
.PHONY: path waits caught variants cpi serial-area ex-table ex-count ex-fixwait ex-merge ex-serial
