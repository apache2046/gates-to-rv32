# 晶圆厂：用真实反相器的掩膜做工艺模拟，算光能印多细，往晶圆上撒缺陷。只用 Python 标准库，什么都不用另装
#
#   make line        印一层图形的四步，在终端里画剖面；R=recipes/copper.txt 换一份小配方
#   make inverter    从空白硅片做到第 1 层金属，通电、量尺寸；EDIT="drop spacer" 改一处（写法见 recipe.py 开头），R=文件 换配方
#   make measure     全部尺寸和公开的数对照         make film     每道工序一张图，拼成网页 build/inverter.html
#   make sabotage    把 bugs/faults.txt 里的十三种错都犯一遍，看哪种检查抓得住
#   make shift       接触孔的掩膜放歪多少才出事     make profile  杂质随深度怎样分布
#   make k1          光刻：对比度随 k1 怎样变       make pitch    同一条线，旁边远近不同，印出来多宽；SRC=ring、SRC=dipole 换光源
#   make focus       离焦多少就糊了                 make opc      让程序自己修掩膜
#   make metal       从薄层电阻推断连线是什么金属
#   make wafer       两片晶圆，缺陷一样多，一片乱撒一片扎堆      make yield   良率：数出来的和公式算的
#   make patterns    四张有毛病的测试图             make masks    掩膜数据和工艺库的原件核对（要装完整的 PDK）
#   make ex-NAME     检查练习：flow which bias repair harvest sadp；加 SOL=1 检查参考答案
#   make check       和纸笔算的比，故意弄坏的必须被发现，参考答案都要通过
OWN_CHECK := 1
EX := flow which bias repair harvest sadp
include ../../labs/common.mk

R ?= recipes/inverter.txt
.PHONY: line inverter measure film sabotage shift profile k1 pitch focus opc metal wafer yield patterns masks
line: R := $(if $(filter command line,$(origin R)),$(R),recipes/line.txt)
line:
	@$(PY) recipe.py $(R)
inverter:
	@$(PY) recipe.py $(R) $(if $(EDIT),--edit "$(EDIT)")
measure:
	@$(PY) recipe.py $(R) --measure $(if $(EDIT),--edit "$(EDIT)")
film:
	@$(PY) recipe.py $(R) --film $(if $(EDIT),--edit "$(EDIT)")
profile:
	@$(PY) implant.py $(if $(EDIT),"$(EDIT)")
sabotage:
	@$(PY) faults.py
shift:
	@$(PY) faults.py shift $(or $(MASK),LICM1)
k1 pitch focus:
	@$(PY) litho1d.py $@ $(if $(filter pitch,$@),$(SRC))
opc: | $(B)
	@$(PY) litho2d.py opc $(or $(N),8) $(B)/opc.json
metal:
	@$(PY) metal.py
wafer:
	@$(PY) defects.py map $(or $(SIDE),14)
yield patterns:
	@$(PY) defects.py $@
masks:
	@$(PY) cell.py check

ex-flow ex-which ex-repair ex-sadp: ex-%:
	@$(PY) judge.py $* $(EXDIR)/$*.txt
ex-bias ex-harvest: ex-%:
	@$(PY) judge.py $* $(EXDIR)/$*.py

check: | $(B)
	@$(PY) check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：fab"
