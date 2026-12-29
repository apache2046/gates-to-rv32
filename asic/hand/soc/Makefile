# asic/hand/soc/ —— 整颗处理器和一颗带存储器的小芯片，手工再做一遍
# 不用版图工具的（Python 就够；标 * 的要 OSS CAD Suite 和 sky130 的单元库）：
#   make score               成绩单：做完并且查过的版图，一行一个
#   make corners N=hand      一份版图在九个 corner 下各剩多少
#   make where A=flow,hand   面积花在哪里，可以两份并排
#   make wires A=free,recipe 线花在哪里，两份并排；寄存器堆要点过名的才分得清（free recipe block hand）
#   make steps               一刀一刀，每一刀省多少
#   make front               工具这一边试过多少种设置，做得到多小
#   make lost                没有省到的
#   make skew                时钟早一点晚一点：三种排法；S="0.5 0.6 …" 自己给七个到达时间
#   make forward             * 证明：正在写的寄存器，读口这个周期不用
#   make regfile             * 证明：锁存器搭的寄存器堆和触发器的一样
#   make alu                 * 证明：给工具的那份 ALU 和课程的等价
#   make count               * 证明：点名单元的计数器和平常写法的一样
#   make order               * 证明：写成 RTL、只留住次序的寄存器堆和点名搭的那份一样
#   make same                * 证明：改过的核和原来的核永远一样；综合完的网表就是那份 RTL；手工的寄存器堆没有搭错
#   make prove               * 证明：手工的版图和综合完的网表是同一个电路（一分钟）
#   make spoil               * 在网表里各改坏一处，上面那个证明必须报错
#   make sim                 * 版图的网表和原来的 RTL 并排跑官方测试，每个周期比引脚（取指地址最低两位除外）
#   make bugs                * 部件里故意放的错误，证明必须报错
#   make cpu                 * 改过的 RTL 跑处理器的全套测试
#   make shuffle             * 把做好的核打散，再摆回来
# 要版图工具（在课程根目录运行 python3 tools/setup.py --gds）：
#   make recipe              只钉住寄存器堆那一块，其余全部交给工具，从综合做到签核，再证明一次等价，一个半到两个小时；TALL=98 核心多少行（100 到 90；94 行停在只剩 2 处冲突）
#   make core N=名字 ROWS=92 从网表到摆好、补好、证明过，一分钟；O="lim=1.2 pins=0" 换选项（core.py 开头有表）
#   make chip N=名字 ROWS=44 SITES=1110  整台小计算机
#   make route N=名字        接着布线、提取、DRC、LVS，一小时左右
#   make tool N=设置         流程的一种设置从头跑到尾；python3 tool.py list 看有哪些
#   make sweep P=small       扫一组设置，只到全局布线
#   make power N=名字        布完线的核跑一个程序，耗多少电
# 录下来的结果：
#   make rec                 录了哪些，和现在的源文件还对不对得上；W=名字 打印那一份
#   make record W=名字       重新录一份
# 练习：
#   make grade-NAME          交作业：report hold tree floor；make ex-NAME 只检查，加 SOL=1 检查参考答案
# 检查：
#   make check               不用版图工具的全部检查，该对的对，故意弄错的要被发现
#   make clean               删掉 build/
ROOT := ../../..
PY   ?= python3 -B
SHELL := /usr/bin/env bash
N    ?= hand
A    ?= flow,hand
S    ?=
W    ?=
P    ?= small
O    ?=
ROWS ?= 92
TALL ?= 96
SITES ?= 1110
EX    := report hold tree floor
EXDIR = $(if $(SOL),sol,ex)

.PHONY: help score corners where wires steps front lost skew forward regfile alu count order same prove spoil sim bugs cpu shuffle recipe core chip route tool sweep power rec record widgets solutions check clean

help:
	@sed -n '/^#/!q;s/^# \{0,1\}//p' Makefile

score:
	@$(PY) score.py
corners:
	@$(PY) score.py corners $(N)
where:
	@$(PY) score.py where $(A)
wires:
	@$(PY) score.py wires $(A)
steps front lost:
	@$(PY) score.py $@
skew:
	@$(PY) skew.py $(S)
forward regfile alu count order same bugs:
	@$(PY) verify.py $@
prove:
	@$(PY) verify.py stored $(N)
spoil:
	@$(PY) verify.py spoil $(N)
sim:
	@$(PY) verify.py sim $(N)
cpu:
	@$(PY) cpu.py quick RTL=rtl2
shuffle:
	@$(PY) core.py shuffle
recipe:
	@$(PY) sweep.py route recipe_a2_r$(TALL)_td
	@$(PY) verify.py layout recipe_a2_r$(TALL)_td
core:
	@$(PY) core.py make $(N) rows=$(ROWS) $(O)
chip:
	@$(PY) core.py make $(N) soc rows=$(ROWS) sites=$(SITES) $(O)
route:
	@$(PY) core.py route $(N)
tool:
	@$(PY) tool.py full $(N)
sweep:
	@$(PY) sweep.py run $(P)
power:
	@$(PY) power.py $(N)
rec:
	@$(PY) runs.py $(if $(W),show $(W))
record:
	@$(PY) runs.py $(or $(W),all)
widgets:
	@$(PY) skew.py widget

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) grader.py $* $(EXDIR)
solutions:
	@for e in $(EX); do $(PY) grader.py $$e sol || exit 1; done
check: solutions widgets forward regfile alu count order same bugs prove spoil sim
	@echo "PASS  该对的都对，故意弄错的都被发现"

clean:
	rm -rf build

# make grade-名字：检查一道练习，记下结果；make reset-名字：把骨架恢复成最初的样子
include $(ROOT)/tools/grade.mk
