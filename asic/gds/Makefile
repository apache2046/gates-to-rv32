# asic/gds/ —— 从 RTL 到版图
#   make setup               装工具和工艺库（只要一次，下载约 310 MB）
#   make gds D=counter       从 RTL 跑到 GDS；D 是 designs/ 里的目录名，默认 counter
#                            D=soc 要先下载 SRAM 宏（29 MB）：在课程的根目录运行 python3 tools/setup_gds.py --sram
#   make steps D=counter     这次运行走了哪些步，每步用了多久
#   make stages D=rv32       每一步做完之后的面积、线长、slack
#   make report D=rv32       sign-off：九个 corner 的时序、功耗、压降、DRC、LVS、天线
#   make view D=counter      把版图变成网页，在浏览器里开关每一层，放大到晶体管
#   make files D=counter     DEF 和 GDS 里各有什么；NET=_02_ 只看一条线的原文和长度
#   make cells D=rv32        用了哪些单元，各多少个，占多少面积
#   make fmax D=rv32         触发器到触发器最长要多久，时钟最快能到多少；SYNTH=1 用综合刚做完、还没有线的网表
#   make clock D=rv32        时钟树：多少个缓冲器，时钟最早和最晚什么时候到触发器
#   make congestion D=rv32   拥塞：每一层的走线轨道用掉几成
#   make path D=rv32         最慢的一条路径，逐级列出；HOLD=1 看 hold 最紧的那条
#   make estimate D=rv32     半路上估的 slack 和布完线以后真的，差多少（最慢的 corner）；几次并排：TAGS='split10 run'
#   make recheck D=rv32 SDC=split8.sdc   版图不动，换一份约束再查一遍时序
#   make sim D=rv32          同一个测试台跑三遍：RTL、最后的网表、网表加真实的延迟
#   make pics D=counter      把结果画成图，放在 pics/ 里
#   make broken CASE=drc     故意弄坏计数器，看检查怎么报：drc open short swap dense，none 是对照
#   make equiv D=rv32        证明最后的网表和 RTL 是同一个电路；BREAK=1 先换错一个门
#   make reset F=por_init    上电复位：换成芯片还管不管用；F 是 reset/ 里的 por_init 或 por_pin
#   make antenna D=rv32      天线：几条线超限、怎么修的；再单独查一遍修之前的版图
#   make power D=rv32        功耗：工具的默认假设，和真的跑一遍程序数出来的翻转
#   make supply D=rv32       电源网格：压降和电迁移；加 WEAK=1 让电源只从一个角进来
#   make knobs K=util        四个小实验（util aspect period layer）；SHOW=1 只列做过的
#   make tt                  把 Tiny Tapeout 的一格做成版图，再查能不能交
#   make rules D=rv32        自己写的五条设计规则（tools/gds_rules.py）
#   make density D=rv32      每层金属铺了多满
#   make grade-名字          交练习：floorplan wirelen placer（这一章），drcfix initials lvs por（下一章）；
#                            make reset-名字 恢复骨架；make ex-名字 SOL=1 检查参考答案
#   make versions            工具和工艺库的版本
#   make check               自检：练习的参考答案、RTL 仿真、上电复位；有计数器的版图就再查版图
#   make clean               删掉 build/（所有运行结果）
# TAG=名字  给这次运行起个名字（默认 run）；几次放在一起比：make compare D=rv32 TAGS="run try2"
# C="变量=值 …"  临时改流程的变量：make gds D=rv32 TAG=try2 C="CLOCK_PERIOD=18"
# CFG=文件  用设计目录里的另一份配置：make gds D=rv32 TAG=first CFG=first.yaml
# J=4  占用几个核
ROOT := ../..
PY   ?= python3 -B
T    := $(ROOT)/tools
D    ?= counter
TAG  ?= run
J    ?= 4
TOP   = $(patsubst build/$(D)/$(TAG)/final/gds/%,%,$(wildcard build/$(D)/$(TAG)/final/gds/*.gds))

.PHONY: help setup gds steps stages report view files cells fmax clock congestion path estimate recheck compare sim equiv reset antenna power supply knobs tt pics broken rules density versions check clean ex-floorplan ex-wirelen ex-placer ex-drcfix ex-initials ex-lvs ex-por

help:
	@sed -n 's/^#//p' Makefile

setup:
	$(PY) $(T)/setup_gds.py

gds:
	$(PY) $(T)/gds.py run $(D) --tag $(TAG) $(if $(CFG),--cfg $(CFG)) $(if $(X),--extra designs/$(D)/$(X)) --jobs $(J) $(foreach c,$(C),-c '$(c)')

steps:
	@$(PY) $(T)/gds.py steps $(D) --tag $(TAG)

stages:
	@$(PY) $(T)/gds_report.py stages $(D) --tag $(TAG)

report:
	@$(PY) $(T)/gds_report.py signoff $(D) --tag $(TAG)

view:
	@$(PY) $(T)/gds_view.py $(D) --tag $(TAG) $(if $(JSON),--json $(JSON))

files:
ifdef NET
	@$(PY) $(T)/gds_read.py build/$(D)/$(TAG)/final/def/$(TOP:.gds=.def) --net $(NET)
else
	@$(PY) $(T)/gds_read.py build/$(D)/$(TAG)/final/def/$(TOP:.gds=.def) build/$(D)/$(TAG)/final/gds/$(TOP)
endif

cells:
	@$(PY) $(T)/gds_report.py cells $(D) --tag $(TAG)

fmax:
	@$(PY) $(T)/gds_report.py fmax $(D) --tag $(TAG) $(if $(SYNTH),--synth)

clock congestion:
	@$(PY) $(T)/gds_report.py $@ $(D) --tag $(TAG)

path:
	@$(PY) $(T)/gds_report.py path $(D) --tag $(TAG) $(if $(HOLD),--hold)

estimate:
	@$(PY) $(T)/gds_estimate.py $(D) $(or $(TAGS),$(TAG)) $(if $(HOLD),--hold)

recheck:
	@$(PY) $(T)/gds_recheck.py $(D) $(SDC) --tag $(TAG)

compare:
	@$(PY) $(T)/gds_report.py compare $(D) $(TAGS)

sim:
	@$(PY) $(T)/gds_sim.py $(D) all --tag $(TAG)

equiv:
	@$(PY) $(T)/gds_equiv.py $(D) --tag $(TAG) $(if $(BREAK),--break)

reset:
	@$(PY) $(T)/gds_reset.py reset/$(or $(F),por_init).sv

antenna:
	@$(PY) $(T)/gds_break.py antenna $(D) $(TAG)

power:
	@$(PY) $(T)/gds_power.py $(D) --tag $(TAG)

supply:
	@$(PY) $(T)/gds_supply.py $(D) --tag $(TAG) $(if $(WEAK),--weak)

knobs:
	@$(PY) $(T)/gds_knobs.py $(K) $(if $(SHOW),--show) --jobs $(J)

tt:
	$(PY) $(T)/gds_tt.py harden --jobs $(J)
	$(PY) $(T)/gds_tt.py check

pics:
	$(PY) $(T)/gds_pics.py $(D) --tag $(TAG)

broken:
	@$(PY) $(T)/gds_break.py $(or $(CASE),all)

rules:
	$(PY) $(T)/gds_rules.py build/$(D)/$(TAG)/final/gds/$(TOP)

density:
	@$(PY) $(T)/gds_rules.py --density build/$(D)/$(TAG)/final/gds/$(TOP)

versions:
	@$(PY) $(T)/gds.py versions

check:
	@$(PY) $(T)/gds_check.py

EXDIR = $(if $(SOL),sol,ex)
ex-floorplan:
	@$(PY) ex/check_gds.py floorplan $(EXDIR)/floorplan.txt

ex-wirelen ex-placer: ex-%:
	@$(PY) ex/check_gds.py $* $(EXDIR)/$*.py

ex-drcfix ex-initials ex-lvs: ex-%:
	@$(PY) ex/check_signoff.py $* $(EXDIR)/$*.txt

ex-por:
	@$(PY) ex/check_signoff.py por $(EXDIR)/por.sv

clean:
	rm -rf build

# make grade-名字：检查一道练习，记下结果；make reset-名字：把骨架恢复成最初的样子
include $(ROOT)/tools/grade.mk
