# 翻开工艺库：读文件、量器件、算连线、查规则。大半只用 Python 标准库；量器件要 ngspice，和正式的工具对照要全套工艺库
#
#   make census        全套工艺库里有哪些文件夹，各多大
#   make where         同一个数写在哪几个文件里；Q=via4 只看一个问题
#   make lef           技术 LEF：每一层金属多宽、多厚、电阻多大         make cell C=inv_1    单元 LEF：多大，引脚在哪里
#   make rcx M=met2    OpenRCX 的一张表：线距和电容                     make stack           每一层多高、多厚
#   make records       一份 GDS 开头的记录，一个字节一个字节地认        make layers C=inv_1  一个单元用了哪些层；F=文件.gds 换一份版图
#   make recog         从图形里认出晶体管，和网表对；C=nand2_1 只看一个
#   make fets          每一种晶体管的阈值、开和关的电流                 make width           手册里 5 V 管子的电流对不上，换几种宽度试
#   make corners       五个工艺角   make res  电阻   make caps  电容   make bipolar  双极晶体管   make match  失配和面积
#   make leak          关着的管子漏多少：两套模型和手册各说各的         make pairs           硅片上一对一对的管子差多少
#   make temper        两种电阻的温度：照文件笔算、原样仿真、补过再仿真 make well            其中一种和硅片比
#   make tc            温度系数写在哪里才算数，四个小电阻               make steps           大数吃小数：电导只能一格一格地变
#   make ohm M=met1 LEN=100    一根线几个方块、多少欧姆                 make eps            从电容反推绝缘材料
#   make metals        每一层走 1 mm   make via  过孔等于几微米的线     make best RD=1000   哪一层最快   make matter  两种电阻差在哪里
#   make wires         五根线，手算、Magic、OpenRCX 各算一遍            make rv32           处理器的版图，换电阻的来源
#   make measured      硅片上量到的四根线                               make solve          从两根线解出每方块电阻和窄了多少
#   make mini F=broken/endcap.txt    自己的检查器                       make deck F=…       工艺库里的三份规则文件
#   make rules         每份画错的版图，几份规则文件各说什么             make cover          手册里的规则，三份文件各写了哪些
#   make others        三份工艺库，同样的问题                           make record         重新录 rec/（要全套工艺库）
#   make widgets       网页上两个部件的算法和这里的程序对一遍（要 Node.js）
#   make ex-NAME       检查练习：where pick ohm fet rule；加 SOL=1 检查参考答案
#   make check         和网表、和纸笔算的比，故意弄坏的必须被发现，参考答案都要通过
OWN_CHECK := 1
EX := where pick ohm fet rule
include ../../labs/common.mk

C ?= inv_1
M ?= met1
LEN ?= 100
RD ?= 1000
.PHONY: census where lef cell rcx stack records layers recog fets width corners leak res caps bipolar match temper tc steps well pairs ohm eps metals via best matter wires rv32 measured solve mini deck rules cover others record widgets
census:
	@$(PY) census.py
where:
	@$(PY) where.py $(Q)
lef stack:
	@$(PY) readtech.py $@
cell:
	@$(PY) readtech.py cell $(C)
rcx:
	@$(PY) readtech.py rcx $(M)
records:
	@$(PY) readgds.py records $(C)
layers:
	@$(PY) readgds.py layers $(or $(F),$(C))
recog:
	@$(PY) recog.py $(if $(filter command line,$(origin C)),$(C))
fets width corners leak res caps bipolar match: | $(B)
	@$(PY) zoo.py $@
temper: | $(B)
	@$(PY) temper.py file
tc: | $(B)
	@$(PY) temper.py small
steps: | $(B)
	@$(PY) temper.py steps
well: | $(B)
	@$(PY) temper.py silicon
pairs:
	@$(PY) silicon.py match
ohm:
	@$(PY) wire.py r $(M) $(LEN) $(W)
eps:
	@$(PY) wire.py c
metals:
	@$(PY) wire.py layers
via matter:
	@$(PY) wire.py $@
best:
	@$(PY) wire.py best $(RD)
wires rv32: | $(B)
	@$(PY) extract.py $@
measured:
	@$(PY) measured.py
solve:
	@$(PY) measured.py solve
mini:
	@$(PY) mini.py $(F)
deck: | $(B)
	@$(PY) deck.py $(or $(F),broken/endcap.txt)
rules: | $(B)
	@$(PY) rules.py
cover:
	@$(PY) cover.py $(K)
others:
	@$(PY) others.py
record:
	@$(PY) record.py all
widgets: | $(B)
	@$(PY) widget_check.py

ex-where ex-pick ex-fet: ex-%:
	@$(PY) judge.py $* $(EXDIR)/$*.txt
ex-ohm ex-rule: ex-%:
	@$(PY) judge.py $* $(EXDIR)/$*.py

check: | $(B)
	@$(PY) check.py
	@$(PY) widget_check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：pdk"
