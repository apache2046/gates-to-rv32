# 布局布线：两层的小板 count4 和四层的 core，怎样摆、怎样布、怎样查。板子是 ../flow/out/ 里做好的，不需要 KiCad。
#
#   make place                  六种摆法：随便摆三次、退火两次、逐个摆，各布一次线（十几秒）；图在 build/place_*.svg
#   make mine                   量一量你自己的摆放 ex/place.txt，布一次线，画一张图；F= 换一个文件
#   make lee                    水波在一张小地图上走一遍；A=1 换成 A*
#   make cells                  真的板上，水波和 A* 各看过几格
#   make share                  三个信号抢一个路口，怎么谈拢；H=0 不记账
#   make mini                   三块小板：布线的次序全部试一遍，再谈判；H=0 不记账，FREE=1 不记账、罚款也不封顶
#   make route                  当场把 count4 布一遍（十几秒）；H=0 不记账，BOARD=core 换四层板（一两分钟）
#   make planes                 把四层板中间的两片铜拿掉，再布一次：存好的结果
#   make other                  别人的布线器布同一块四层板：存好的结果，和我们的比
#   make move                   整台电脑的板上，一个芯片挪开，时钟线长多少：存好的结果
#   make control                老规矩和新规矩，十五块板；LIMIT=60 只许谈 60 轮，HIST=1 记账和不记账
#   make cut                    四层板上，谁的线跨过了电源层里的岛；I= 换一座岛
#   make escape                 脚距 0.5 mm，过孔要排成几行；REAL=1 数一数真的板
#   make drc                    自己写的规则检查；BOARD=core 换四层板，R= 换一份布线
#   make breaks                 故意弄坏九处，看查不查得出，和 KiCad 说的放在一起
#   make kicad                  同上，让 KiCad 当场再查一遍（没有装就跳过）
#   make hw                     两台水波机的考试：随机 400 题，穷举 4096 题；DUT= 只考这一份
#   make bugs                   七处错，一次放进去一处，考题抓不抓得住
#   make race                   三张大地图，两台机器各要几个周期；DUT= 换掉 lee_row.sv
#   make size                   放进 iCE40UP5K 有多大、跑多快
#   make last                   寄出去以前：这一套文件互相对不对得上；BAD=1 改坏七次，BOARD=core 换四层板
#   make widgets                网页里的两个部件和这里的 Python 对一遍（要 node，没有就跳过）
#   make ex-NAME                检查练习 ex/NAME.*；加 SOL=1 检查参考答案。NAME：place route repair island both band
#   make check                  上面的程序自己对不对，参考答案过不过
OWN_CHECK := 1
EX := place route repair island both band
include ../../labs/common.mk

F     ?= ex/place.txt
BOARD ?= count4

.PHONY: place mine lee cells share mini route planes other move control cut escape drc breaks kicad hw \
        bugs race size last widgets lint

place:
	@$(PY) place.py all
mine:
	@$(PY) place.py yours --file $(F)
lee:
	@$(PY) lee.py $(if $(A),--astar)
cells:
	@$(PY) lee.py --board count4
share:
	@$(PY) share.py $(if $(H),--no-history)
mini:
	@$(PY) mini.py $(if $(FREE),--free,$(if $(H),--no-history))
route:
	@$(PY) route.py $(BOARD) $(if $(H),--no-history)
planes:
	@$(PY) planes.py
other:
	@$(PY) other.py
move:
	@$(PY) move.py
control:
	@$(PY) control.py $(if $(LIMIT),--limit $(LIMIT)) $(if $(HIST),--history)
cut:
	@$(PY) cut.py core $(if $(I),--island $(I))
escape:
	@$(PY) escape.py $(if $(REAL),--real core)
drc:
	@$(PY) rules.py $(BOARD) $(if $(R),--routes $(R))
breaks:
	@$(PY) rules.py --bugs
kicad:
	@$(PY) rules.py --bugs --kicad
hw:
	@$(PY) hw.py test $(if $(DUT),--dut $(DUT))
bugs:
	@$(PY) hw.py bugs
race:
	@$(PY) hw.py race $(if $(DUT),--dut $(DUT))
size:
	@$(PY) hw.py size
last:
	@$(PY) last.py $(BOARD) $(if $(BAD),--bugs)
widgets:
	@$(PY) widget_check.py
lint:
	@$(VERILATOR) $(VLFLAGS) --top-module fit fit.sv lee_row.sv lee_queue.sv
	@$(VERILATOR) $(VLFLAGS) -GROW=0 --top-module fit fit.sv lee_row.sv lee_queue.sv
	@$(VERILATOR) $(VLFLAGS) --top-module lee_row sol/band.sv
	@echo "PASS  lint：lee_row、lee_queue 和练习 band 的答案"

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge.py $* $(EXDIR)

check:
	@$(PY) check.py
	@$(PY) hw.py test
	@$(PY) hw.py bugs
	@$(MAKE) -s lint
	@$(PY) rules.py --bugs
	@$(PY) last.py --bugs
	@$(MAKE) -s solutions
	@echo "CHECK PASS：pcb/layout"
