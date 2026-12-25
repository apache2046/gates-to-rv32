# cpu/perf —— 量性能：七颗核放在同一把尺子下面。每个目标都真的编译、真的跑，结果存在 build/ 里，源文件不变就不重跑。
#   make walk                 程序给自己计时：把一张表按行加、按列加
#   make walk-hpm             同一个程序，再用四个性能计数器问一句“周期花在哪里”（处理器里装上 rtl/hpm.sv）
#   make run P=sort           一个程序在一颗核上的读数和账本。C=sys（默认）| single multi pipe trap dual ooo，LAT=10
#   make race P=sort          同一个程序，七颗核各要多少个周期
#   make account C=trap       十个程序在一颗小核上，周期丢在哪里
#   make top LAT=10           十二个程序在 core_sys 上，每个周期归进五类里的一类
#   make pair | amdahl | grow | means        两种 cache 分别加和一起加 | 乘法器：先算上限再量 | 规模变大 | 四种平均数
#   make case                 一次完整的优化，六步；make lines  它的最后一步，别的程序答不答应；make bright  不跳的写法，快了还是慢了
#   make flags                换编译选项，CoreMark 和 Dhrystone 各得几分
#   make score                照规则跑 CoreMark，两组种子各满 10 秒（第一次要几分钟）
#   make table                七颗核的大表；make steps  core_sys 一级一级加功能（这两张要用到硬件的数字）
#   make hardware             量每颗核的频率和面积：Yosys、nextpnr、OpenSTA，量齐的记进 results/hardware.json，RTL 不变就不重量。H="trap ooo" 只量这几颗；make status 看还差什么
#   make ex-名字              检查练习：iron stopwatch layout hunt faster；make shelf、make suspect 是练习里用的两张表
#   make check                全部检查
# P 是 cpu/bench 里的程序：coremark dhrystone sort matmul matmul_ikj matmul_blk fib list interp crc copy divide。JOBS=2 是同时跑几个。
ROOT  := $(abspath ../..)
SHELL := /usr/bin/env bash
empty :=
space := $(empty) $(empty)
LOCALBIN := $(wildcard $(ROOT)/.tools/oss-cad-suite/bin)
ifneq ($(strip $(LOCALBIN)),)
export PATH := $(subst $(space),:,$(strip $(LOCALBIN))):$(PATH)
endif
PY  ?= python3 -B
P   ?= sort
C   ?= sys
LAT ?= 10
JOBS ?= 2
export JOBS
B := $(or $(PERF_BUILD),build)
EX  := iron stopwatch layout hunt faster
EXDIR = $(if $(SOL),sol,ex)

.PHONY: help walk walk-hpm run race account top pair amdahl grow means case flags score table steps hardware status widget bright lines shelf suspect solutions lint check clean
help:
	@sed -n '1,16p' Makefile

walk:     ; @$(PY) demo.py walk
walk-hpm: ; @$(PY) demo.py walk --hpm
run:      ; @$(PY) perf.py run --core $(C) --program $(P) --lat $(LAT) $(FLAGS)
race:     ; @$(PY) perf.py race --program $(P) $(FLAGS)
account:  ; @$(PY) perf.py account --core $(C) $(FLAGS)
top pair amdahl lines: ; @$(PY) perf.py $@ --lat $(LAT) $(FLAGS)
grow means case bright flags score table steps widget: ; @$(PY) perf.py $@ $(FLAGS)
hardware: ; @$(PY) hw.py $(H)
status:   ; @$(PY) hw.py --status

shelf suspect: ; @$(PY) judge.py $@ $(EXDIR)
ex-%:     ; @$(PY) judge.py $* $(EXDIR)
solutions:
	@for e in $(EX); do $(MAKE) -s ex-$$e SOL=1 > $(B)/ex_$$e.log 2>&1 && echo "PASS  练习 $$e 的参考答案" || { cat $(B)/ex_$$e.log; echo "FAIL  练习 $$e 的参考答案"; exit 1; }; done

# hpm.sv 自己的静态检查；装上它以后的整颗核，官方测试和随机程序逐条对照
lint:
	verilator --lint-only -Wall --quiet --top-module hpm ../sys/rtl/sys_pkg.sv rtl/hpm.sv -Wno-UNUSEDSIGNAL -Wno-UNUSEDPARAM
check: lint
	@$(PY) demo.py check
	@$(PY) perf.py widget --check
	@$(PY) perf.py top > $(B)/top.log && echo "PASS  十二个程序在 core_sys 上逐条一致，每个周期都有归属"
	@$(PY) perf.py case > $(B)/case.log && echo "PASS  模糊一张图：六步的结果相同"
	@$(MAKE) -s solutions
	@echo "CHECK PASS：perf"
clean:
	rm -rf $(B)

include $(ROOT)/tools/grade.mk
