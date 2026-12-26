# asic/chip/ —— 整颗芯片：焊盘环、打线焊盘、SRAM 宏、封口环、填充
#   make setup               装 IHP 的工艺库和晶体管模型的编译器（只要一次，下载约 580 MB）
#   make ring                从 computer/pins.csv 生成焊盘环，打印一圈的次序；SIZE=1760 看这么大的芯片放不放得下
#   make sim D=hello         从 48 个引脚外面仿真 RTL；NET=1 仿真布完线的网表；D=ram 只试 SRAM 宏的包装
#   make lint                让 Verilator 给设计文件挑一遍毛病
#   make hello               第一颗芯片：从 RTL 一直做到能送去制造的 GDS，再打印成绩单
#   make sram                第二颗：核心里多两块 SRAM 宏
#   make chip D=hello TO=OpenROAD.PadRing      只做到这一步；FROM=next 从停下的地方接着做
#   make flow D=hello        流程一共有哪些步骤（TO= 和 FROM= 后面写什么）
#   make report D=hello      成绩单：多大、多快、多费电，每项检查过了没有
#   make steps D=hello       每一步用了多久
#   make slow D=hello        最慢的两条路，时间各花在哪里：一条到引脚，一条在两只触发器之间
#   make chip D=computer     小电脑：处理器、cache、外设，十二块 SRAM 宏（约两小时四十分，内存要 12 GB）
#   make sim D=computer NET=1   让它布完线的网表开一次机：JTAG 叫停处理器，串口打招呼（约 5 分钟）
#   make pads D=computer     从它的 GDS 里量出每个焊盘的位置，写成 pads.csv，封装那一章照着它打线
#   make selftest            查规则、查密度的两个脚本，先拿 IHP 的考题考一遍
#   make breaks              故意弄坏十一处，每一处都要被抓住（要先跑完 hello）；W=lvs 只做一处
#   make extra D=hello       IHP 的“额外规则”单独再查一遍，流程的最后一步也是它；W="--only LU" 只查闩锁的五条，W=--selftest 考它自己
#   make ant                 三块小版图，问两份天线检查：同一根线，为什么一份报错，一份不报
#   make pad W=out           仿真 IO 单元里的晶体管：out in power clamp esd check
# 不用做版图的小实验：
#   make size                焊盘越多、电路越大，芯片至少要多大；W="56 0.014" 只算一种
#   make latch               闩锁：抽头离多远会锁住（要 ngspice）；W=map 要灌多少，W=beta 假设换几个值，W="--dist 5 --inj 4" 自己定
#   make flop                一个触发器至少要多少功耗，功耗报告说得对不对（要 IHP 的标准单元库和 OpenSTA）；W=why  W=lib
#   make plot-latch          画成网页 build/plot_latch.html。可以画的：edges ripple power clamp esd latch latchmap size
#   make widgets             网页上两个部件里的算法，和这里的 Python 逐个数对（要有 Node.js）
# 录下来的结果（没有装工艺库也能看）：
#   make rec                 录了哪些，和现在的源文件还对不对得上；W=hello 打印那一份
#   make record W=hello      重新录一份，要先做完对应的版图；W=all 全部
#   make taps D=hello        从做好的 GDS 里量：晶体管离最近的抽头有多远
#   make survey              从做好的 GDS 里重新量一遍插图用的图形，存进 rec/shapes_*.json
# 练习：
#   make grade-NAME          交作业：diesize taps bank dummy probe；make ex-NAME 只检查，加 SOL=1 检查参考答案
# 检查：
#   make check-lab           上面的小实验、部件和练习：该对的对，故意弄错的要被发现
#   make check               不用跑版图的检查：焊盘环是最新的、lint、三个仿真、考题、IO 单元的电流，再加 check-lab
#   make clean               删掉 build/（所有运行结果）
# TAG=名字  给这次运行起个名字（默认 run）；C="变量=值 …"  临时改流程的变量；J=4  占用几个核
ROOT := ../..
PY   ?= python3 -B
D    ?= hello
TAG  ?= run
J    ?= 4
W    ?=
CHIP := $(PY) chip.py
SHELL := /usr/bin/env bash

EX    := diesize taps bank dummy probe
EXDIR = $(if $(SOL),sol,ex)

.PHONY: help setup ring sim lint hello sram chip flow report steps slow ant extra pads selftest breaks pad check check-pdk clean size latch flop widgets rec record taps survey solutions check-lab

help:
	@sed -n 's/^#//p' Makefile

setup:
	$(PY) $(ROOT)/tools/setup_gds.py --ihp --spice

ring:
	@$(PY) ring.py
	@$(PY) ring.py $(if $(SIZE),--size $(SIZE),--show)

sim:
	@$(CHIP) sim $(D) --tag $(TAG) $(if $(NET),--net)

lint:
	@$(CHIP) lint

hello sram:
	@$(MAKE) --no-print-directory chip D=$@

chip:
	@$(CHIP) run $(D) --tag $(TAG) --jobs $(J) $(if $(FROM),--from $(FROM)) $(if $(TO),--to $(TO)) $(foreach c,$(C),-c '$(c)')
	@$(if $(TO),true,$(CHIP) report $(D) --tag $(TAG))

flow report steps:
	@$(CHIP) $@ $(D) --tag $(TAG)

slow:
	@$(PY) slow.py $(D)

pads:
	@$(CHIP) tool python finish.py pads $(lastword $(sort $(wildcard build/$(D)/$(TAG)/*-chip-filler/chip_top.gds))) gen/ring.csv pads.csv

selftest:
	@$(CHIP) tool python drc.py --selftest
	@$(CHIP) tool python finish.py selftest

breaks:
	@$(CHIP) tool python breaks.py $(W)

ant:
	@$(CHIP) tool python ant.py
extra:
	@$(CHIP) tool python extra.py $(if $(filter --selftest,$(W)),,$(lastword $(sort $(wildcard build/$(D)/$(TAG)/*-chip-filler/chip_top.gds)))) $(W)

pad:
	@$(PY) pad.py $(or $(W),out)

size latch:
	@$(PY) $@.py $(W)
flop:
	@$(PY) flop_power.py $(W)
widgets:
	@$(PY) widget_check.py
plot-%:
	@$(PY) plots.py $*
rec:
	@$(PY) record.py $(if $(W),show $(W))
record:
	@$(PY) record.py $(or $(W),all)
taps:
	@$(CHIP) tool python taps.py $(lastword $(sort $(wildcard build/$(D)/$(TAG)/*-chip-filler/chip_top.gds)))
survey:
	@$(CHIP) tool python survey.py cells
	@$(CHIP) tool python survey.py cut sram
	@$(CHIP) tool python survey.py floor hello
	@for d in sram computer; do if [ -d build/$$d/$(TAG)/final ]; then for w in floor fill scene; do $(CHIP) tool python survey.py $$w $$d; done; fi; done

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge.py $* $(EXDIR)
solutions:
	@for e in $(EX); do $(PY) judge.py $$e sol || exit 1; done
check-lab: solutions
	@$(PY) check_lab.py

# 版图工具和工艺库是选做的：没有装，用得到它们的几项就跳过，别的照查
HOME_GDS := $(ROOT)/.tools/librelane
READY    := $(and $(wildcard $(HOME_GDS)/venv/bin/librelane),$(wildcard $(HOME_GDS)/pdk/ciel/ihp-sg13/versions/*/ihp-sg13g2/libs.ref/sg13g2_io))
check:
	@$(PY) ring.py --check
	@$(if $(READY),$(MAKE) --no-print-directory check-pdk,echo "跳过：没有装版图工具或者 IHP 的工艺库，在课程根目录运行 python3 tools/setup_gds.py --ihp。lint、仿真和考题没有做")
	@$(PY) pad.py check
	@$(MAKE) --no-print-directory check-lab
check-pdk:
	@$(CHIP) lint
	@$(CHIP) sim hello
	@$(CHIP) sim sram
	@$(CHIP) sim ram
	@$(MAKE) --no-print-directory selftest

clean:
	rm -rf build

# make grade-名字：检查一道练习，记下结果；make reset-名字：把骨架恢复成最初的样子
include $(ROOT)/tools/grade.mk
