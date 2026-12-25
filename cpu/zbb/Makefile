# cpu/zbb —— 项目 4：给 core_trap 加上 Zbb 的 18 条位操作指令。通用的目标见 ../cpu.mk 开头。
# 你改的文件全在 ex/ 里。五个里程碑，按次序做：
#   make grade-isa                 1  汇编器和模拟器认得这 18 条          ex/isa.py
#   make grade-rtl                 2  处理器认得，旧的功能一样不少        ex/rtl/
#   make grade-prove               3  写一份规范，证明处理器和它一致      ex/prove/zbb_spec.sv
#   make grade-fast                4  用新指令改写四个函数，量快了多少    ex/fast.s
#   make grade-small               5  合用电路，把面积压到限额以内        ex/small/alu.sv
#   make accept                    五关一起检查，打印验收单
# 平时用得上的（加 SOL=1 就换成参考答案 sol/）：
#   make iss-demo | cosim-demo     在模拟器上 / 你的处理器上跑 prog/demo.s
#   make zbbtests | zbbtests-iss   官方的 18 个 Zbb 测试，在你的处理器上 / 模拟器上
#   make zrandom N=20 SEED=1       带 Zbb 的随机程序；GENFLAGS="--inject 37" 再加上中断
#   make zarea [ALU=ex/small/alu.sv]    ALU 和译码器一共多少个晶体管，比原来多多少
#   make ways                      几种写法的 ALU 各多大、多深
#   make sha MSG="随便什么话"        同一份 SHA-256 程序，编译器不许用 / 许用 Zbb，各跑一遍
#   make defences                  八种常犯的错，四道防线各抓得到哪些（几分钟）
CORE    = core_trap
RTLDIR  = $(EXDIR)/rtl
RTL     = $(RTLDIR)/alu_pkg.sv $(RTLDIR)/rv_pkg.sv $(RTLDIR)/alu.sv $(COMMON)/regfile.sv $(RTLDIR)/decoder.sv \
          $(COMMON)/lsu.sv ../trap/csr.sv ../trap/core_trap.sv
PROGS   = demo
ISA     = rv32i_zicsr_zicntr
TRAPS   = 1
PARAMS  = EBREAK_HALTS
ifeq ($(MAP),platform)
EBREAK_HALTS = 0
endif
EX      = isa rtl prove fast small
CHECKS  = solutions caught bugs-fresh
include ../cpu.mk

# 汇编、模拟、随机程序、对照：都换成 tools/ 里多认识 Zbb 的那几个（见 tools/plug.py）。
# 表：默认用你填的那一张；裁判给硬件判分时用它自己的。这里不能写 ?=：套着的 make 会从环境里继承外层的值
T      := $(CURDIR)/tools
export ZTABLE = $(EXDIR)/isa.py
REF     = ZTABLE=judge/ref.py

.PHONY: zbbtests zbbtests-iss zrandom zarea ways sha defences caught bugs-fresh accept $(addprefix ex-,$(EX))
zbbtests-iss:
	@ZTESTS=tests/hex $(PY) $(T)/rvtests.py --py --map small --suite rv32uzbb --isa $(ISA)
zbbtests: $(VVP_TB)
	@$(REF) ZTESTS=tests/hex $(PY) $(T)/rvtests.py --vvp $(VVP_TB) --out $(B)/zbbtests --map small --suite rv32uzbb --isa $(ISA) $(TESTS)
zrandom: $(VVP_TB)
	@$(REF) $(PY) $(T)/rvgen.py --run --vvp $(VVP_TB) --out $(B)/zrandom $(GEN)
zarea:
	@$(PY) judge/judge.py area --rtl $(RTLDIR) $(if $(ALU),--alu $(ALU))
ways:
	@$(PY) ../../labs/alu/area.py --quick alu:$(COMMON)/alu_pkg.sv,$(COMMON)/alu.sv \
	  $(foreach f,alt/alu_each.sv sol/rtl/alu.sv sol/small/alu.sv alt/alu_onezero.sv alt/alu_onecount.sv alt/alu_same.sv,alu:sol/rtl/alu_pkg.sv,$(f))
sha: $(VVP_TB)
	@$(PY) c/sha.py --vvp $(VVP_TB) --out $(B)/sha $(if $(MSG),--msg "$(MSG)") $(if $(JSON),--json)

# ── 五个里程碑 ──  随机数据的种子每次不同；SEED=… 固定下来，用来重现
JB      = build/judge_$(EXDIR)
JARGS   = --rtl $(RTLDIR) --build $(JB)
JSEED   = $(if $(filter command,$(origin SEED)),--seed $(SEED))
ex-isa:   ; @$(PY) judge/judge.py isa $(ZTABLE)
ex-rtl:   ; @$(PY) judge/judge.py rtl $(JARGS) $(JSEED)
ex-prove: ; @$(PY) judge/judge.py prove $(JARGS) --spec $(EXDIR)/prove/zbb_spec.sv $(if $(ALU),--alu $(ALU)) $(if $(DEC),--dec $(DEC))
ex-fast:  ; @$(PY) judge/judge.py fast $(JARGS) $(JSEED) --prog $(EXDIR)/fast.s
ex-small: ; @$(PY) judge/judge.py small $(JARGS) --alu $(EXDIR)/small/alu.sv
accept:   ; @$(PY) judge/judge.py accept $(if $(SOL),--sol)

# ── 裁判自己可靠吗 ──  故意改坏的版本，一个也不许放过
defences: ; @$(PY) judge/defences.py $(if $(JSON),--json)
caught:   ; @$(PY) judge/defences.py --quick
bugs-fresh: ; @$(PY) bugs/make.py --check
