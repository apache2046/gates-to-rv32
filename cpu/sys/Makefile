# cpu/sys/ —— core_sys：能启动 Linux 的顺序处理器（RV32IMAC，M / U 态，cache，分支预测，调试口）
#
#   make lint                      静态检查：默认配置不允许有任何警告，其余配置放宽“用不到的信号”
#   make sim P=程序.elf            运行一个程序，逐条和 ISS 对照；A="--lat 10 --perf" 是给仿真程序的选项
#                                  （A=--trace 每条指令打印一行；全部选项见 tb/sim_sys.cpp 开头）
#   make wave P=程序.hex           同上，并写出波形 build/wave.vcd（A="--from 1000 --to 2000" 只写一段）
#   make riscv-tests               官方指令测试
#   make random                    随机程序：N 个，种子从 SEED 开始；latency、反压、中断都随机
#                                  （A=--every-kind 换成定向的程序：每种 32 位指令都跨在两个字上）
#   make debug                     调试口的随机测试
#   make cover                     随机程序走到过哪些“刁钻的情形”，各多少次
#   make matrix                    几十种配置各跑一遍官方测试和随机程序
#   make rvc                       65536 种 16 位编码，逐个和 ISS 的展开器比较
#   make fv                        形式验证：没有 cache 的配置，任意指令、任意总线时序（A="--depth 17" 看得更远）
#   make netlist                   综合出来的网表再跑一遍官方测试（检查综合工具读的和仿真的是不是同一个设计）
#   make bugs                      植入错误，看哪一道测试抓得住（B=名字 只试一个）
#   make synth                     放进 ECP5：资源、最高频率、最长的路径（sky130 的面积在 make numbers 里）
#   make linux                     启动 Linux，登录，执行几条命令，关机，逐条对照（几分钟）
#   make numbers                   各种配置的 CPI、面积、频率，写进 results/（T="ladder bpred" 只做这几张表）
#   make check                     平时的回归：静态检查、穷举、官方测试、随机程序、情形覆盖、调试口、网表
#   make clean
# 配置用 C=名字，默认 full；也可以现改参数，例如 C=full,BPRED=2 。全部配置见 python3 flow.py list 。
# JOBS=4 是同时跑几个仿真（不写就是 4）。
SHELL := /usr/bin/env bash
PY    ?= python3 -B
FLOW  := $(PY) flow.py
C     ?= full
N     ?= 400
SEED  ?= 1
export JOBS

.PHONY: help lint sim wave riscv-tests random debug cover matrix rvc fv netlist bugs synth linux numbers check clean
help:
	@sed -n '2,23p' Makefile

lint:
	$(FLOW) lint

sim:
	$(FLOW) sim $(C) $(abspath $(P)) $(A)

wave:
	$(FLOW) sim $(C) $(abspath $(P)) --wave --vcd build/wave.vcd $(A)

riscv-tests:
	$(FLOW) tests $(C) $(A)

random:
	$(FLOW) random $(C) --n $(N) --seed $(SEED) $(A)

debug:
	$(FLOW) debug $(C) --n $(N) --seed $(SEED) $(A)

cover:
	$(FLOW) cover $(C) --n $(N) --seed $(SEED) $(A)

matrix:
	$(FLOW) matrix --n $(N) --seed $(SEED)

rvc:
	$(FLOW) rvc

fv:
	$(FLOW) fv $(A)

netlist:
	$(FLOW) netlist $(C)

bugs:
	$(FLOW) bugs $(B)

synth:
	$(FLOW) synth $(C)

linux:
	$(FLOW) linux $(C) $(A)

numbers:
	$(PY) numbers.py $(T)

check:
	$(FLOW) check

clean:
	rm -rf build
