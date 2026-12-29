# asic/hand/cell/ —— 自己画标准单元：棍棒图、布线、检查、特征化，再拿一整块电路和库里的比
# 只要 C++ 编译器和 OSS CAD Suite：
#   make cells               画了哪些单元，各几格、几只管子、棍棒图怎么写
#   make draw C=名字         照存好的棍棒图和种子重新布线一次；C=hand__fan_1
#   make search C=名字       从头找一遍，直到布通（TIME=最多几秒 JOBS=几个一起）
#   make rules               自己写的规则检查：常用的规则、连没连通、有没有短路；C= 只查一个
#   make truth C=名字 F=文件 一个版图文件，规则查一遍，再当成开关算一遍：是不是 C 该有的功能
#   make look C=名字         画成一张图 build/look/名字.svg；F=文件 画别的版图文件
#   make rf-formal rf-sim    寄存器堆的网表和 RTL 一样吗；BUG=select strobe data x0 bank 故意弄坏，LIB=1 换成对手那一份，PARK=1 换成 bank 会停下的那一份；
#                            rf-formal MOVE=1：输入在 clk 低的时候也会动，有反例
#   make banks               没有问到的 bank 停下来，最多能省多少电（P=sort 或 crc）
#   make mul                 两种乘法器：fa_1 的和自己的全加器的；BUG=carry half pp
#   make mul-tree            两种乘法器的加法树里有没有白放的加法器；BUG=1 故意放两个；TOOL=1 工具自己综合同一个乘法器，几百种设置，看它最小最快能到多少
#   make narrow              把窄一格的四种门加进库里，让综合工具自己挑；D="alu mul16" 选设计
# 要 ngspice 和晶体管模型，还要版图工具（提取寄生）：
#   make chain               进位链：fa_1、五个门、自己的全加器；K="tt ss ff" 选工艺角
#   make yard                同一把尺子：我们量的和代工厂的差多少；make gates 窄一格的门和库里的比
#   make measure C=名字 K=tt 量一个单元，结果存进 data/；再 make lib 写成 .lib
#   make tempting            诱人的错主意：从存储节点直接读；OWN=1 真正用的读法；SRAM=1 真的 SRAM 怎样做到
#   make robust T=read       存储单元经不经得起折腾：read line overlap write mc margin
# 要版图工具（在课程根目录运行 python3 tools/setup.py --gds）：
#   make build               layouts/ → out/ 里的 GDS、LEF、SPICE、Verilog
#   make verify              功能、设计规则（Magic 和 KLayout）、版图对网表、和库里的单元挨着摆
#   make klayout             只用 KLayout 的两份规则文件：C= 只查一个；OLD=1 把 npc 照第一版画错，看它会不会响；N=版图名 查一整块
#   make rf-layout N=名字    自己的单元搭的寄存器堆：摆、布线、提取；LIB=1 对手，PARK=1 bank 会停下的那一份
#   make rf-time N=名字      三个工艺角的时序        make rf-bare 没有连线时的时序
#   make rf-check N=名字     布完线的网表带着延迟仿真
#   make rf-period N=名字    仿真里周期缩到多短开始读错，和静态时序比；IDEAL=1 故意漏一句，看检查会不会响
#   make rf-table N="…"      几份布好的寄存器堆摆在一起比：面积、周期、线长
#   make rf-power N="…"      照着处理器的读写量功耗；make mul-power N="…" 乘法器，喂随机数
#   make mul-layout A=fast   乘法器的版图：fa_1 库里的，own 自己画的里最小的，fast 面积乘延迟最小的；TOOL=1 让工具摆；不写 A 列出做好的
#   make sign N=名字         Magic 和 KLayout 查设计规则，Netgen 比网表
# 录下来的结果（没有装版图工具也能看）：
#   make rec                 录了哪些；W=名字 打印那一份；make record W=名字 重新录
# 练习：
#   make grade-NAME          交作业：stick mend edge ripple；make ex-NAME 只检查，加 SOL=1 检查参考答案
# 检查：
#   make check               不用版图工具的全部检查，该对的对，故意弄错的要被发现
#   make clean               删掉 build/
ROOT := ../../..
PY   ?= python3 -B
SHELL := /usr/bin/env bash
C    ?=
K    ?= tt
N    ?= handcell_rf
T    ?= read
D    ?=
F    ?=
W    ?=
P    ?=
A    ?=
COMMA := ,
EX    := stick mend edge ripple
EXDIR = $(if $(SOL),sol,ex)

.PHONY: mul-tree klayout rf-table rf-power mul-power mul-layout banks truth tempting rf-period help cells draw search rules look rf-formal rf-sim mul narrow chain yard gates measure lib robust build verify rf-layout rf-time rf-bare rf-check sign rec record solutions check clean

help:
	@sed -n '/^#/!q;s/^# \{0,1\}//p' Makefile

cells:
	@$(PY) cells.py
draw search:
	@$(PY) cells.py $@ $(or $(C),hand__nand2_1)
rules:
	@$(PY) rules.py $(C)
truth:
	@$(PY) cells.py truth $(F) $(C)
tempting:
	@$(PY) tempting.py $(if $(OWN),--own) $(if $(SRAM),--sram)
look:
	@$(PY) look.py $(or $(F),$(C),hand__nand2_1)
rf-formal rf-sim: rf-%:
	@$(PY) rf_check.py $* $(if $(BUG),--bug $(BUG)) $(if $(LIB),--lib) $(if $(PARK),--park) $(if $(MOVE),--move) $(if $(CYCLES),--cycles $(CYCLES))
banks:
	@$(PY) banks.py $(P)
mul:
	@$(PY) mul.py $(if $(BUG),--bug $(BUG)) $(if $(ALL),--all)
mul-tree:
	@$(PY) mul_tree.py $(if $(TOOL),tool,waste --one $(if $(BUG),--bug))
narrow:
	@$(PY) narrow.py $(D)
chain:
	@$(PY) chain.py $(K)
yard:
	@$(PY) yard.py foundry $(K)
gates:
	@$(PY) yard.py gates
measure:
	@$(PY) cells.py measure $(K) $(C)
lib build:
	@$(PY) cells.py $@
verify:
	@$(PY) cells.py check $(C)
klayout:
	@$(PY) klay.py $(if $(OLD),--old,$(if $(filter-out handcell_rf,$(N)),--block $(N),$(C)))
robust:
	@$(PY) robust.py $(T)
rf-layout:
	@$(PY) rf_array.py hand --name $(N) $(if $(LIB),--lib) $(if $(PARK),--size park=1$(COMMA)parkn=nand2_1$(COMMA)park0=nor2_1)
rf-time:
	@$(PY) rf_array.py time $(N)
rf-bare:
	@$(PY) rf_array.py bare
rf-check:
	@$(PY) rf_check.py sim $(N)
rf-period:
	@$(PY) rf_check.py period $(N) --cycles 200 $(if $(IDEAL),--ideal --corners tt)
rf-table:
	@$(PY) rf_array.py table $(N)
rf-power mul-power: %-power:
	@$(PY) power.py $* $(N)
mul-layout:
	@$(PY) mul_layout.py $(if $(A),$(A) 90 $(if $(TOOL),--tool),table)
sign:
	@$(PY) rf_array.py sign $(N)
rec:
	@$(PY) runs.py $(if $(W),show $(W))
record:
	@$(PY) runs.py $(or $(W),all)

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
