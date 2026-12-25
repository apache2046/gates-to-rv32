# cache（下）：写穿和写回、写回 cache、两个核的一致性。sim- / lint- / ex- 等目标的含义见 ../common.mk 开头，这个目录另外有：
#   make writes P=copy SIZE=1K            同一个程序，写穿和写回各在总线上搬多少东西
#   make sim-stale                        演示：刚写好的指令取不到，设备的寄存器变了看不见
#   make sim-two_cores MESI=1             两个核随机读写，MESI 协议；MESI=0（默认）是 MSI
#   make traffic                          五种共享方式，MSI 和 MESI 各用几次总线
#   make order                            两个核的几步读写，把所有的先后都走一遍
#   make formal                           证明写回 cache 读到的总是最后写进去的，并给一个写错的版本找出反例
#   make coherence                        证明 MSI 和 MESI 两种协议，并给两个写错的版本找出反例
#   make combine P=copy                   用 ex/combine.py 数一数：会合并的写缓冲在真实程序上省多少
#   make bugs                             bugs/ 里每个写错的版本都要被抓住
DESIGNS = dcache_wb two_cores
DEMOS   = stale
EX      = mesi combine transpose hunt evict
include ../common.mk

P    ?= sort
SIZE ?= 1K
LINE ?= 16
WAYS ?= 1
ISA  ?= rv32imac
CXX  ?= c++
BENCH ?= $(ROOT)/cpu/bench
ISS_SRC := $(addprefix $(ROOT)/iss/,hart.cpp rvc.cpp bus.cpp disasm.cpp)

# 测试台的零件只给仿真用，综合和静态检查不需要它
sim-dcache_wb vsim-dcache_wb : DEPS_dcache_wb = dcache_bench.sv
DEPS_ex_hunt  = dcache_bench.sv
DEPS_ex_evict = dcache_bench.sv
ex-evict: IVFLAGS += -DMOST=$(MOST)
MOST ?= 212000

# 演示用的两份 cache：上一章的取指 cache，这一章的数据 cache
sim-stale: DUT = ../cache1/icache_dm.sv
DEPS_stale = dcache_wb.sv

# 两个核：CACHE= 可以换成 bugs/ 里写错的 cache，MESI=1 换协议
MESI  ?= 0
CACHE ?= snoop_cache.sv
DEPS_two_cores = $(CACHE)
sim-two_cores: IVFLAGS += -DMESI=$(MESI)

# ── 轨迹：工具是上一章的 ──
$(B)/trace: ../cache1/trace.cpp $(ISS_SRC) $(ROOT)/iss/rv32.h | $(B)
	$(CXX) -std=c++17 -O2 -I$(ROOT)/iss $< $(ISS_SRC) -o $@

$(B)/%.elf: $(BENCH)/build.py $(wildcard $(BENCH)/kernels/* $(BENCH)/runtime/*) | $(B)
	@$(PY) $(BENCH)/build.py --isa $(ISA) $* > $(B)/bench.log || (cat $(B)/bench.log; false)
	@cp $(BENCH)/build/$(ISA)/$*.elf $@

$(B)/%.trace: $(B)/%.elf $(B)/trace
	$(B)/trace $< -o $@

.PRECIOUS: $(B)/%.elf $(B)/%.trace

.PHONY: writes traffic order formal coherence combine bugs
writes: $(B)/$(P).trace
	$(PY) writesim.py $< --size $(SIZE) --line $(LINE) --ways $(WAYS)

traffic: | $(B)
	@for m in 0 1; do $(IVERILOG) $(IVFLAGS) -DMESI=$$m -s tb_traffic -o $(B)/traffic$$m.vvp $(CACHE) two_cores.sv tb_traffic.sv 2> $(B)/iv_traffic.log \
	  || { cat $(B)/iv_traffic.log; exit 1; }; $(VVP) -n $(B)/traffic$$m.vvp || exit 1; done

order:
	$(PY) order.py

formal: | $(B)
	$(SBY) -f --prefix $(B)/fv dcache.sby

coherence: | $(B)
	$(SBY) -f --prefix $(B)/co coherence.sby

# ── 练习 ──
ex-mesi: | $(B)
	@$(PY) ex/test_mesi.py $(EXDIR)/mesi.py
ex-combine: | $(B)
	@$(PY) ex/test_combine.py $(EXDIR)/combine.py
combine: $(B)/$(P).trace
	@$(PY) ex/test_combine.py $(EXDIR)/combine.py $<
ex-transpose: $(B)/trace
	@$(PY) ex/test_transpose.py $(EXDIR)/transpose.c $(B)/trace

# 错误版本：wb_ 开头的是数据 cache，co_ 开头的是会听总线的 cache。co_eshared 只有在 MESI 时才是错的，都用 MESI=1 跑
bugs: | $(B)
	@for f in $(basename $(notdir $(wildcard bugs/wb_*.sv))); do \
	  if $(MAKE) -s sim-dcache_wb DUT=bugs/$$f.sv > $(B)/bug_$$f.log 2>&1 || ! grep -q "FATAL" $(B)/bug_$$f.log; \
	  then cat $(B)/bug_$$f.log; echo "FAIL  tb_dcache_wb 没有抓住 bugs/$$f.sv"; exit 1; else echo "PASS  tb_dcache_wb 抓住了 bugs/$$f.sv"; fi; done
	@for f in $(basename $(notdir $(wildcard bugs/co_*.sv))); do \
	  if $(MAKE) -s sim-two_cores CACHE=bugs/$$f.sv MESI=1 > $(B)/bug_$$f.log 2>&1 || ! grep -q "FATAL" $(B)/bug_$$f.log; \
	  then cat $(B)/bug_$$f.log; echo "FAIL  tb_two_cores 没有抓住 bugs/$$f.sv"; exit 1; else echo "PASS  tb_two_cores 抓住了 bugs/$$f.sv"; fi; done

check: bugs formal coherence traffic order
