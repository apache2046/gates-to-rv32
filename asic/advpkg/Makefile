# 封装（下）：倒装、2.5D 与 3D。全部是标准库 Python，一秒左右出结果；ngspice 只有 reach-spice 用得到，没有就跳过
#
# 每个目标都能临时改输入：make cost SET="area=400 node=7"。有哪些输入、哪些是我们假设的：
#   make inputs               全部输入和依据；G=cost 只看一组（pitch drop escape panel reach budget stack warp cost）
#
# 接得出多少根线，电从哪里进
#   make pitch                我们的裸片用每一种办法能接出几根；SET="side=10" 换边长
#   make bumps                照 IHP 公开的规则摆满焊点；RULE=p40 只摆一种并画图；FILE=bugs/bumps_close.csv 检查一份现成的表
#   make drop                 我们的键合线、四条边、整面焊点，供电各掉多少
#   make escape               里面几排的线，能不能从焊盘之间穿出来，要几层布线
#   make panel                几种大小的封装，圆晶圆和方面板各放几个
# 线能走多远，带宽要占多少地方
#   make reach                一根细线能把数据送多远；reach-rate 换速率；reach-scale 线画细画粗会怎样；reach-spice 和 ngspice 对照
#   make wirecap              一根线每毫米的电容是怎么来的
#   make budget               2 TB/s 用每一种接法要占多长的边、花多少瓦；SET="tb=8" 换带宽
# 叠起来
#   make stack                8 到 20 层：多高、多热；stack-parts 热阻在哪里；stack-nowire 忘了布线层会算错多少
#   make warp                 从桌上到炉子里，封装朝哪边弯、弯多少；warp-thick 基板越厚越好吗
# 值不值
#   make cost                 做一颗大的，还是拆成 n 颗
#   make cost-cross  cost-moves  cost-kgd      从多大面积起划算；哪个输入最要紧；不先测试会怎样
# 其他
#   make widgets              页面上三个部件里的公式和这里的 Python 一不一样（要有 node，没有就跳过）
#   make ex-NAME              检查练习 ex/NAME.*；加 SOL=1 检查参考答案。NAME：bumps memory split kgd wire amd
#   make check                每个程序和已知的结果对一遍，再确认故意弄坏的会被发现；全部参考答案都要通过
OWN_CHECK := 1
EX := bumps memory split kgd wire amd
include ../../labs/common.mk

SET  ?=
G    ?=
RULE ?=
FILE ?=

.PHONY: inputs pitch bumps drop escape panel reach reach-rate reach-scale reach-spice wirecap budget stack stack-parts stack-nowire warp warp-thick cost cost-cross cost-moves cost-kgd widgets

inputs:
	@$(PY) common.py $(G)
pitch drop escape reach budget stack warp cost:
	@$(PY) $@.py $(SET)
panel:
	@$(PY) panel.py --list $(SET)
bumps:
	@$(PY) bumps.py $(if $(RULE),rule=$(RULE)) $(if $(FILE),file=$(FILE))
wirecap:
	@$(PY) wirecap.py
reach-rate reach-scale reach-spice:
	@$(PY) reach.py --$(@:reach-%=%) $(SET)
stack-parts stack-nowire:
	@$(PY) stack.py --$(@:stack-%=%) $(SET)
warp-thick:
	@$(PY) warp.py --thick $(SET)
cost-cross cost-moves cost-kgd:
	@$(PY) cost.py --$(@:cost-%=%) $(SET)
widgets:
	@$(PY) widgets.py

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge.py $* $(EXDIR)

check:
	@$(PY) check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：advpkg"
