# cache（上）：轨迹、模拟器和一个只读的 cache。sim- / lint- / synth- / ex- 等目标的含义见 ../common.mk 开头，这个目录另外有：
#   make picture P=sort KIND=d            画出一个程序的访存轨迹 build/sort-d.svg（KIND=i 看取指；TO=200000 只画前面一段）
#   make miss P=sort KIND=d SIZE=1K,2K WAYS=1,2      用 cachesim.py 数 miss（LINE=32 改行的大小）
#   make three P=dhrystone KIND=i SIZE=1K            把 miss 分成冷、容量、冲突三种
#   make crowd P=dhrystone SIZE=2K                   I-cache 直接映射时，常用的行挤在哪几格里，是哪些函数
#   make shift P=dhrystone KIND=i SIZE=1K            把整个程序往后挪 0、2、…、14 个字节，各数一遍
#   make lines P=sort AT=1840,1851                   看轨迹文件里的几行
#   make policy P=dhrystone KIND=i WAYS=2            比 LRU、FIFO 和下一行预取，后两种用 ex/ 里你写的
#   make sweep P=coremark                 几十种形状一次扫完（C++）    make sweep-linux   同上，程序是启动 Linux
#   make compare P=dhrystone              核对 C++ 的 sweep 和 cachesim.py 数得一样
#   make replay P=dhrystone C=icache_2way LAT=10     把程序的取指轨迹喂给硬件，数 miss 和周期
#   make formal                           证明两份 cache 永远交出对的字，并给一个写错的版本找出反例
#   make size                             两份 cache 放进 iCE40：多大、多快      make size-nox   不写 'x 的话要补多少电路
#   make bugs                             bugs/ 里每个写错的版本都要被抓住
# P 是 cpu/bench 里的程序名（python3 ../../cpu/bench/build.py --list 看有哪些）。
DESIGNS = icache_dm icache_2way
EX      = split fifo prefetch tagbits stream
DEPS_ex_stream = icache_bench.sv
include ../common.mk

P    ?= sort
KIND ?= d
SIZE ?= 1K
LINE ?= 16
WAYS ?= 1
LAT  ?= 10
C    ?= icache_dm
ISA  ?= rv32imac
TO   ?=
CXX  ?= c++
BENCH ?= $(ROOT)/cpu/bench
ISS_SRC := $(addprefix $(ROOT)/iss/,hart.cpp rvc.cpp bus.cpp disasm.cpp)

# 测试台的零件只给仿真用，综合和静态检查不需要它
sim-icache_dm   vsim-icache_dm   : DEPS_icache_dm   = icache_bench.sv
sim-icache_2way vsim-icache_2way : DEPS_icache_2way = icache_bench.sv

# ── 工具和轨迹 ──
$(B)/trace $(B)/sweep: $(B)/%: %.cpp $(ISS_SRC) $(ROOT)/iss/rv32.h | $(B)
	$(CXX) -std=c++17 -O2 -I$(ROOT)/iss $< $(ISS_SRC) -o $@

$(B)/%.elf: $(BENCH)/build.py $(wildcard $(BENCH)/kernels/* $(BENCH)/runtime/*) | $(B)
	@$(PY) $(BENCH)/build.py --isa $(ISA) $* > $(B)/bench.log || (cat $(B)/bench.log; false)
	@cp $(BENCH)/build/$(ISA)/$*.elf $@

$(B)/%.trace: $(B)/%.elf $(B)/trace
	$(B)/trace $< -o $@

.PRECIOUS: $(B)/%.elf $(B)/%.trace

.PHONY: picture bins lines miss three crowd shift policy sweep sweep-linux who who-linux compare replay formal size size-nox bugs
picture: $(B)/$(P).trace
	$(PY) locality.py $< --kind $(KIND) $(if $(TO),--to $(TO)) --svg $(B)/$(P)-$(KIND).svg

bins: $(B)/$(P).trace
	$(PY) locality.py $< --kind $(KIND) $(if $(TO),--to $(TO)) --bins

AT ?= 1,20
lines: $(B)/$(P).trace
	@sed -n "$(AT)p" $<

miss: $(B)/$(P).trace
	$(PY) cachesim.py $< --kind $(KIND) --size $(SIZE) --line $(LINE) --ways $(WAYS)

three: $(B)/$(P).trace
	$(PY) cachesim.py $< --kind $(KIND) --size $(SIZE) --line $(LINE) --ways $(WAYS) --three

crowd: $(B)/$(P).trace
	$(PY) crowd.py $< $(B)/$(P).elf --size $(SIZE) --line $(LINE)

shift: $(B)/$(P).trace
	$(PY) cachesim.py $< --kind $(KIND) --size $(SIZE) --line $(LINE) --ways $(WAYS) --three --shift 0,2,4,6,8,10,12,14

policy: $(B)/$(P).trace
	$(PY) policies.py $< --kind $(KIND) --size $(SIZE) --line $(LINE) --ways $(WAYS) --dir $(EXDIR)

sweep: $(B)/sweep $(B)/$(P).elf
	$(B)/sweep $(B)/$(P).elf

compare: $(B)/sweep $(B)/$(P).trace
	$(PY) compare.py $(B)/sweep $(B)/$(P).elf $(B)/$(P).trace

# 内核镜像约 1.4 MB，第一次会下载到 .tools/linux/
$(B)/linux.bin: | $(B)
	$(PY) $(ROOT)/tools/setup_linux.py --flat $@

sweep-linux: $(B)/sweep $(B)/linux.bin
	$(B)/sweep --linux $(B)/linux.bin

# SHAPE=容量,行长,路数：D-cache 做成这样，miss 最多的是哪几条指令
SHAPE ?= 4K,16,2
who: $(B)/sweep $(B)/$(P).elf
	$(B)/sweep --who $(SHAPE) $(B)/$(P).elf
who-linux: $(B)/sweep $(B)/linux.bin
	$(B)/sweep --who $(SHAPE) --top 16 --linux $(B)/linux.bin

# ── 硬件 ──
REPLAY := $(B)/replay_$(subst /,_,$(C))
$(REPLAY)/sim: $(C).sv tb_replay.sv | $(B)
	@$(VERILATOR) --binary --timing -Wno-fatal -Wno-DECLFILENAME -Wno-TIMESCALEMOD -DDUT=$(notdir $(C)) --top-module tb_replay \
	  -Mdir $(REPLAY) -o sim $(C).sv tb_replay.sv > $(REPLAY).log 2>&1 || (cat $(REPLAY).log; false)

replay: $(REPLAY)/sim $(B)/$(P).trace
	$(REPLAY)/sim +trace=$(B)/$(P).trace +lat=$(LAT) | grep -v "^- "

formal: | $(B)
	$(SBY) -f --prefix $(B)/fv icache.sby

size: | $(B)
	@$(PY) size.py icache_dm icache_2way
size-nox: | $(B)
	@$(PY) size.py --no-x icache_dm

# ── 练习 ──
ex-split: | $(B)
	@$(PY) ex/test_split.py $(EXDIR)/split.py
ex-fifo ex-prefetch: ex-%: | $(B)
	@$(PY) ex/test_sim.py $* $(EXDIR)/$*.py
ex-tagbits: | $(B)
	@$(PY) judge_tagbits.py $(EXDIR)/tagbits.sv $(B)

# 错误版本，写成“设计:文件名”。测试台必须自己查出来，不能是编译不过
BUGS = icache_dm:dm_lastword icache_dm:dm_noreplay icache_dm:dm_noreset icache_dm:dm_fillindex icache_2way:way2_lruhit icache_2way:way2_bothtags
bugs: | $(B)
	@for p in $(BUGS); do t=$${p%%:*}; f=$${p##*:}; \
	  if $(MAKE) -s sim-$$t DUT=bugs/$$f.sv > $(B)/bug_$$f.log 2>&1 || ! grep -q "FATAL" $(B)/bug_$$f.log; \
	  then cat $(B)/bug_$$f.log; echo "FAIL  tb_$$t 没有抓住 bugs/$$f.sv"; exit 1; \
	  else echo "PASS  tb_$$t 抓住了 bugs/$$f.sv"; fi; done

check: bugs formal compare
