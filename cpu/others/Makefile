# cpu/others：把别人的开源处理器接到随课的测试环境里，和我们自己的几颗放在一起量。
# 第一次用之前先下载它们（约 16 MB，放进 .tools/cores/）：python3 tools/setup_cores.py
#
#   make list                        有哪些处理器（核的名字在下面都用得到）
#   make tests CORE="pico serv"      官方指令测试，逐条和模拟器核对；不写 CORE 就是全部
#   make stress CORE=ibex            同样的测试，存储器换成随机快慢、随机不肯收请求的
#   make random CORE=hazard3 N=20    随机程序
#   make run CORE=pico PROG=sort     跑一个程序：cpu/bench 里的名字，或者自己写的 .s；OPTS="--trace --lat 3" 见 tb/sim.cpp
#   make wave CORE=serv PROG=x.s     同上，并写出波形 build/wave.vcd
#   make facts                       几个别人的核有多少行代码、几条断言、几个参数
#   make tree CORE=hazard3           模块树，每个模块有几位触发器
#   make regs CORE=ibex MODULE=if_stage           最宽的寄存器写在哪里
#   make next CORE=pico SIGNAL=reg_next_pc        一个信号的下一个值从哪里来
#   make cycles | cost | latency     同样的程序各要多少周期 / 每种指令几个周期 / 存储器变慢时怎样（CORE= 只量几颗）
#   make size | mhz | gates          放进 ECP5 要多少资源 / 最高多少 MHz（慢）/ 换成 sky130 标准单元有多大
#   make bugs                        故意改坏的核，每一份都要被抓住
#   make hunt                        练习 hunt 里那颗改坏的 Hazard3，出错的样子
#   make ex-名字                     检查练习：find cycles adapter tune hunt；加 SOL=1 检查参考答案
#   make check                       全部检查
CORE   ?=
PROG   ?= sort
N      ?= 20
OPTS   ?=
MODULE ?=
SIGNAL ?= reg_next_pc
JSON   ?=
VCD    ?= build/wave.vcd
MAIN    = single multi pipe trap sys sys_c serv serv4 pico vex hazard3 ibex
MORE    = pico_slow pico_barrel pico_small serv_csr hazard3_fast ibex_wb femto
WITH_M  = pico_m hazard3_m ibex_m sys_m
EX      = find cycles adapter tune hunt

ROOT  := $(abspath ../..)
SHELL := /usr/bin/env bash
PY    ?= python3 -B
B     := build
EXDIR  = $(if $(SOL),sol,ex)
ONE    = $(firstword $(CORE) pico)
CORES  = $(if $(CORE),--cores $(subst $() ,$(comma),$(strip $(CORE))))
comma := ,

.PHONY: help list tests stress random run wave facts tree regs next cycles cost latency size mhz gates bugs hunt check solutions clean $(addprefix ex-,$(EX))
help:
	@sed -n '1,/^CORE/p' Makefile | grep '^#'

list:
	@$(PY) flow.py list
tests:
	@$(PY) flow.py tests $(or $(CORE),$(MAIN) $(MORE) $(WITH_M))
stress:
	@for s in 1 2; do $(PY) flow.py tests $(or $(CORE),$(filter-out single pipe trap,$(MAIN))) --jitter $$s || exit 1; done
random:
	@$(PY) flow.py random $(or $(CORE),$(MAIN)) --n $(N)
run:
	@$(PY) flow.py sim $(ONE) $(OPTS) $(PROG)
wave: | $(B)
	@$(PY) flow.py sim $(ONE) --vcd $(VCD) $(OPTS) $(PROG)
	@echo "波形在 $(VCD)"

# ── 读代码 ──
facts:
	@$(PY) look.py facts $(CORE)
tree:
	@$(PY) look.py tree $(ONE)
regs:
	@$(PY) look.py regs $(ONE) $(MODULE) --n $(N)
next:
	@$(PY) look.py next $(ONE) $(SIGNAL)

# ── 放在一起量 ──
cycles cost latency size mhz gates:
	@$(PY) compare.py $@ $(CORES) $(OPTS) $(if $(JSON),--json)

# ── 改坏的要被抓住 ──
bugs:
	@$(PY) bugs.py

hunt:
	@$(PY) judge.py show ex

# ── 练习 ──
$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge.py $* $(EXDIR)
solutions: | $(B)
	@for e in $(EX); do $(MAKE) -s ex-$$e SOL=1 > $(B)/ex_$$e.log 2>&1 && echo "PASS  练习 $$e 的参考答案" || { cat $(B)/ex_$$e.log; echo "FAIL  练习 $$e 的参考答案"; exit 1; }; done

$(B):
	@mkdir -p $(B)
check: tests stress random bugs solutions
	@echo "CHECK PASS：cpu/others"
clean:
	rm -rf $(B)
include $(ROOT)/tools/grade.mk
