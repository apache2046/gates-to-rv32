# asic/hand/llm —— 让大语言模型当优化工程师。要 OSS CAD Suite 和 sky130 的工艺库（python3 tools/setup.py）
#   make board                 成绩榜：四道题，工具、书上、你
#   make ideas P=rr8           一道题试过的每一种写法。P 可以是 bcd8 rr8 med3 clz32
#   make arena P=rr8 F=my.sv   交一份：.sv 由工具综合 604 次，.v 是网表，.py 里要有 build(limit)；过了裁判才上榜
#   make judges                考裁判：七种错，七个裁判，谁抓得到
#   make judge-one S=打架       只看一份，每个裁判说了什么。S 可以是 接反 一根针 打架 看错题 看漏了 借口 白送
#   make read P=rr8 T=0        把书上的一份网表按次序打印成一行一个单元。T 是哪一档时间，ps
#   make give P=rr8 T=0        把那份网表写成 RTL：一个单元一条 assign。存成文件，就能再交给工具
#   make measure               重新量一遍全部写法，和书上的结构写成的式子（几分钟）
#   make layout                书上的网表和工具的网表都布局布线（要 LibreLane：python3 tools/setup.py --gds）
#   make fight                 两个单元推一根线，线上是多少伏（要 ngspice：python3 tools/setup.py --spice）
#   make resize                工具的网表只重新挑大小号，还能省多少（几分钟）
#   make rec                   录下来的几份，和现在的源文件还对不对得上；make show W=layout 打印一份
# 练习：
#   make grade-NAME            交作业：cheat judge pick2；make ex-NAME 只检查，加 SOL=1 检查参考答案
#   make check                 裁判的考试、书上的网表、参考答案
#   make clean                 删掉中间结果 ../build/llm（你在赛场上的成绩也在里面）
ROOT := ../../..
PY   ?= python3 -B
P    ?= rr8
F    ?=
S    ?= 打架
T    ?= 0
W    ?=
SHELL := /usr/bin/env bash
LOCALBIN := $(wildcard $(abspath $(ROOT))/.tools/oss-cad-suite/bin)
ifneq ($(LOCALBIN),)
export PATH := $(LOCALBIN):$(PATH)
endif

EX    := cheat judge pick2
EXDIR  = $(if $(SOL),sol,ex)

.PHONY: help board ideas arena judges judge-one read give measure layout fight resize rec show record solutions check clean

help:
	@sed -n 's/^#//p' Makefile

board:
	@$(PY) arena.py
ideas:
	@$(PY) arena.py ideas $(P)
arena:
	@$(PY) arena.py $(P) $(F)
judges:
	@$(PY) judges.py
judge-one:
	@$(PY) judges.py $(S)
read:
	@$(PY) read.py $(P) $(T)
give:
	@$(PY) read.py $(P) $(T) sv
measure:
	@$(PY) arena.py measure
layout:
	@$(PY) layout.py run

fight:
	@$(PY) fight.py
resize:
	@$(PY) resize.py

rec:
	@$(PY) runs.py
show:
	@$(PY) runs.py show $(W)
record:
	@$(PY) runs.py $(or $(W),all)

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge_ex.py $* $(EXDIR)
solutions:
	@for e in $(EX); do $(PY) judge_ex.py $$e sol || exit 1; done
check:
	@$(PY) judges.py
	@$(PY) judges.py widget
	@$(PY) arena.py nets
	@$(MAKE) --no-print-directory solutions
	@echo "PASS  裁判、书上的网表和参考答案都对"

clean:
	rm -rf ../build/llm

# make grade-名字：检查一道练习，记下结果；make reset-名字：把骨架恢复成最初的样子
include $(ROOT)/tools/grade.mk
