# asic/hand/place/ —— 手工布局布线：同一份网表换一种摆法；一个整齐的寄存器堆
# 不用版图工具的（OSS CAD Suite 和 sky130 的单元库就够）：
#   make small               读得完的布局程序：随便摆、按位摆、搜索，各多长；M=300000 多试几步，SEED=3 换种子
#   make circuits            这一章用来比的几份网表：多少单元、多大、多快，功能对不对
#   make rf                  寄存器堆的几种搭法各多大（没有算连线）
#   make rf-pairs            992 对存储门的接法查一遍；BUG=swap loop select strobe 故意弄坏
#   make rf-formal           证明手工的网表和 cpu/common/regfile.sv 每个周期末尾都一样；W=high 换成另一种写法
#   make rf-sim              门级网表仿真两万个周期，每个周期比全部 992 位；BUG= 同上
#   make rf-rtl              同一个结构写成 RTL（rtl/rf_low.sv 的 AOI、ORDER），综合以后也查一遍：接法、证明、仿真；L=版图名 查布线以后写出来的网表
# 要 ngspice 和版图工具里的单元网表：
#   make bitcell             两个 a21oi_1 咬在一起当锁存器：五个工艺角写得进、守得住吗；BUG=1 故意弄坏
# 要版图工具（在课程根目录运行 python3 tools/setup.py --gds）：
#   make tile                存储阵列先剪一小块布线试试；CELL=qnr FLIP=101 SPARE=0 换一种排法
#   make rf-layout N=名字    整个寄存器堆：坐标用公式算，布线，提取，量时间；SIZE="g=nand2_1+inv_6 grp=nor2_2" 换几种单元
#   make rf-time N=名字      三个工艺角下的读延迟、最短周期、保持
#   make rf-skew N=名字      时钟晚到寄存器堆多少还守得住，静态和仿真各算一次
#   make loop                一对互相咬住的门：时序工具漏掉哪条路，怎样补
#   make rf-power N=名字     拿处理器跑程序时的读写去喂它，算功耗
#   make rf-check N=名字     布完线的网表带着延迟仿真，三个工艺角
#   make look N="甲 乙"      空地有多少，线有多长；NETS=1 再列出最长的十根
#   make signoff N=名字      Magic 查设计规则，Netgen 比网表
# 录下来的结果（没有装版图工具也能看）：
#   make rec                 录了哪些，和现在的源文件还对不对得上；W=名字 打印那一份
#   make record W=名字       重新录一份
# 练习：
#   make grade-NAME          交作业：legal order array faster port；make ex-NAME 只检查，加 SOL=1 检查参考答案
# 检查：
#   make check               不用版图工具的全部检查，该对的对，故意弄错的要被发现
#   make clean               删掉 build/
ROOT := ../../..
PY   ?= python3 -B
SHELL := /usr/bin/env bash
LIB  := ../lib
M    ?= 60000
SEED ?= 1
W    ?=
L    ?=
SIZE ?=
N    ?= handplace_rf
CELL ?= qnr
FLIP ?= 101
SPARE ?= 0
WR   := $(if $(filter high,$(W)),--write high)
EX    := legal order array faster port
EXDIR = $(if $(SOL),sol,ex)

.PHONY: help small circuits rf rf-pairs rf-formal rf-sim rf-rtl bitcell tile rf-layout rf-time rf-power rf-skew loop rf-check look signoff rec record solutions check clean widgets

help:
	@sed -n '/^#/!q;s/^# \{0,1\}//p' Makefile

small:
	@$(PY) small.py --moves $(M) --seed $(SEED) --svg build/small.svg
circuits:
	@$(PY) circuits.py
rf:
	@$(PY) rf.py
rf-pairs rf-formal rf-sim: rf-%:
	@$(PY) rf_check.py $* $(WR) $(if $(BUG),--bug $(BUG)) $(if $(CYCLES),--cycles $(CYCLES))
rf-rtl:
	@$(PY) rf_check.py rtl $(L) $(if $(BUG),--bug $(BUG))
bitcell:
	@$(PY) bitcell.py $(if $(BUG),--broken)
tile:
	@$(PY) rf_tile.py $(CELL)_$(FLIP)_$(SPARE) --cell $(CELL) --flip $(FLIP) --spare $(SPARE)
rf-layout:
	@$(PY) rf_place.py $(N) $(if $(SIZE),--size $(SIZE))
rf-time:
	@$(PY) rf_time.py $(N)
rf-skew:
	@$(PY) rf_check.py skew $(N)
loop:
	@$(PY) loop.py
rf-power:
	@$(PY) rf_power.py $(N)
rf-check:
	@$(PY) rf_check.py sim $(N)
look:
	@$(PY) look.py $(N) $(if $(NETS),--nets)
signoff:
	@$(PY) $(LIB)/signoff.py $(N)
rec:
	@$(PY) runs.py $(if $(W),show $(W))
record:
	@$(PY) runs.py $(or $(W),all)
widgets:
	@$(PY) widget_check.py

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) grader.py $* $(EXDIR)
solutions:
	@for e in $(EX); do $(PY) grader.py $$e sol || exit 1; done
check: solutions
	@$(PY) check.py

clean:
	rm -rf build

# make grade-名字：检查一道练习，记下结果；make reset-名字：把骨架恢复成最初的样子
include $(ROOT)/tools/grade.mk
