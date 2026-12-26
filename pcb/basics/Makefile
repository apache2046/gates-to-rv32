# 电路板：读生产文件，在 Python 里开一家工厂，量一量别的工厂做不做得了。只用 Python 标准库；两块板的文件在 ../flow/out/ 里。
#
#   make hello                  十几行的 Gerber 文件，用字符画出来
#   make layer L=F_Cu           把一层画成 build/F_Cu.png。L 可以是 F_Cu B_Cu F_Mask B_Mask F_Silkscreen Edge_Cuts；加 BOARD=core 换四层板，还有 In1_Cu In2_Cu
#   make compare                自己画的每一层，和 KiCad 自己画的逐个像素比；BOARD=core 换四层板
#   make stages                 正面铜分三步画：只盖章，加上线，加上填满的区域，每一步差多少
#   make etest                  照文件原样做出来，通不通：断路、短路；BOARD=core 换四层板
#   make factory                十二道工序照正常的次序做一遍，再检查
#   make film                   同上，每一步存一张图：build/steps/01.png …… 12.png
#   make clinic                 六块病板的报告和照片
#   make bugs                   把生产文件改坏一处，看哪种检查发现得了
#   make stackup                四层板 core 由哪几张片压成；BOARD=count4 换两层的小板
#   make copper                 走线和过孔的电阻、能走的电流
#   make net FROM=J1-1 TO=U2-16 从一只脚到另一只脚，沿着真的铜箔算电阻
#   make dfm                    四家工厂做不做得了这块板；BOARD=core 换四层板
# 工厂里出点事，直接运行 python3 factory.py --swap 钻孔,沉铜、--skip 图形电镀、--drill 0.4,0、--etch 330，选项见 python3 factory.py -h
#   make ex-NAME                检查练习 ex/NAME.*；加 SOL=1 检查参考答案。NAME：hand order clinic ledger old comp
#   make check                  上面的程序自己对不对，参考答案过不过
OWN_CHECK := 1
EX := hand order clinic ledger old comp
include ../../labs/common.mk

L    ?= F_Cu
FROM ?= J1-1
TO   ?= U2-16

.PHONY: hello layer compare stages etest factory film clinic bugs stackup copper net dfm

hello:
	@cat samples/hello.gbr
	@$(PY) gerber.py samples/hello.gbr --text 5
layer:
	@$(PY) gerber.py $(wildcard ../flow/out/$(or $(BOARD),count4)/fab/*-$(L).g*) -o build/$(L).png
compare:
	@$(PY) compare.py $(BOARD)
stages:
	@$(PY) compare.py $(BOARD) --stages
etest:
	@$(PY) etest.py $(BOARD)
factory:
	@$(PY) factory.py
film:
	@$(PY) factory.py -o build/steps
clinic:
	@$(PY) clinic.py
bugs:
	@$(PY) bugs.py
stackup:
	@$(PY) stackup.py $(BOARD)
copper:
	@$(PY) copper.py
net:
	@$(PY) copper.py --net $(FROM) $(TO)
dfm:
	@$(PY) dfm.py $(BOARD)

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge.py $* $(EXDIR)

check:
	@$(PY) check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：pcb/basics"
