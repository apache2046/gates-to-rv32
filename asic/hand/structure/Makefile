# asic/hand/structure —— 换一个结构：工具想不到的那一步。要 OSS CAD Suite 和 sky130 的工艺库（python3 tools/setup.py）
# 成绩单（几秒，当场从网表重新检查功能、重新量）：
#   make score S=sbox          每个时间以内谁最小。S 可以是 sbox crc8 crc32 mod3 tick，还有 sbox2（只有工具一方）
#   make decoder               译码器的四方成绩，每份网表重新证明一遍
#   make scan                  触发器里自带的二选一
# 一步一步看：
#   make sboxes                data/slp/ 里的每一份 S 盒公式，全部输入重算一遍
#   make coding                余数 0、1、2 用两根线怎样编码最省：1089 对编码试过以后的结果
#   make demo                  打磨：从一个门换一个单元开始，看它怎样变小
#   make exact                 四个输入的小函数：工具有几个没有做到最小（四分钟；N=100 只抽一百个，半分钟）。make look F=0x2aae 查一个；make cells 列出能用的单元
#   make rows CRC="8 07 8"     一种 CRC 的每一位要异或哪几个输入（状态几位、多项式、一次几位）；SHARE=1 再共享
#   make count                 CRC-32 共享以后还剩几个异或，和逐位写、贪心比
#   make basis                 换基以后，环里还剩几个异或；用矩阵等式证明没有算错
#   make sim                   十一种 CRC 检查器用同一个测试台仿真：3000 包，有好有坏
#   make ring N=868            一圈正好 N 个周期的移位寄存器
#   make energy                计数器每个周期翻几根线
#   make glitch                布完线的几块各用多少电，毛刺也算（要先 make layout 做过版图）
#   make cpu                   把省过的译码器装进 core_trap，跑官方指令测试和随机程序
#   make breaks                裁判的考试：几份故意弄坏的网表，必须都被抓住
# 很久的（几分钟到几小时，结果已经存在 data/ 和 nets/ 里）：
#   make tool S=sbox           工具一方重新扫一遍
#   make polish S=sbox J=4     从头打磨一遍
#   make layout S=sbox J=4     各方的网表都布局布线（要 LibreLane：python3 tools/setup_gds.py）；make layout-show S=sbox 只看成绩
#   make back                  打磨过的网表写成式子，再交给工具：赢的是结构，还是挑单元
#   make lump                  同一份网表，一步 improve_placement 就让线布不通（第一次要半个多小时）
#   make rec                   录下来的几份，和现在的源文件还对不对得上；make show W=twins 打印一份；make record W=twins 重录
# 练习：
#   make grade-NAME            交作业：fn4 crc24 tick1000 rem5 bench rem7；make ex-NAME 只检查，加 SOL=1 检查参考答案
# 检查：
#   make check                 成绩单、裁判的考试、参考答案
#   make clean                 删掉中间结果 ../build/structure
ROOT := ../../..
PY   ?= python3 -B
S    ?= sbox
J    ?= 2
N    ?=
F    ?= 0x2aae
CRC  ?= 8 07 8
W    ?=
SHELL := /usr/bin/env bash
LOCALBIN := $(wildcard $(abspath $(ROOT))/.tools/oss-cad-suite/bin)
ifneq ($(LOCALBIN),)
export PATH := $(LOCALBIN):$(PATH)
endif

STORIES := sbox crc8 crc32 mod3 tick
EX      := fn4 crc24 tick1000 rem5 bench rem7
EXDIR    = $(if $(SOL),sol,ex)
HAND     = ../../asic/hand/structure/rtl/decoder__hand.sv

.PHONY: help score decoder scan lump back sboxes coding demo exact look cells rows basis count sim ring energy glitch cpu breaks tool polish layout layout-show rec show record solutions check clean

help:
	@sed -n 's/^#//p' Makefile

score:
	@$(PY) compare.py show $(S)
decoder scan breaks lump glitch back:
	@$(PY) $@.py
sboxes:
	@$(PY) sbox.py check
coding:
	@$(PY) coding.py show
demo:
	@$(PY) polish.py demo
exact:
	@$(PY) exact.py abc $(N)
look:
	@$(PY) exact.py look $(F)
cells:
	@$(PY) exact.py cells
rows:
	@$(PY) crc.py rows $(CRC) $(if $(SHARE),share)
basis count sim:
	@$(PY) crc.py $@
ring:
	@$(PY) lfsr.py $(or $(N),868)
energy:
	@$(PY) lfsr.py energy
cpu:
	@$(MAKE) --no-print-directory -C $(ROOT)/cpu/trap rvtests DUT=$(HAND)
	@$(MAKE) --no-print-directory -C $(ROOT)/cpu/trap random N=30 LEN=600 DUT=$(HAND)

tool polish:
	@$(PY) compare.py $@ $(S) $(J)
layout:
	@$(PY) layout.py run $(S) $(J)
layout-show:
	@$(PY) layout.py show $(S)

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
	@for s in $(STORIES); do $(PY) compare.py show $$s || exit 1; done
	@$(PY) decoder.py
	@$(MAKE) --no-print-directory sim
	@$(PY) breaks.py
	@$(MAKE) --no-print-directory solutions
	@echo "PASS  成绩单、裁判和参考答案都对"

clean:
	rm -rf ../build/structure

# make grade-名字：检查一道练习，记下结果；make reset-名字：把骨架恢复成最初的样子
include $(ROOT)/tools/grade.mk
