# 打样、焊接与上电。板子是 pcb/flow 的 count4（小板，20 个器件）和 pcb/g1 的 G1（小电脑，150 个器件），这里只读它们的网表和坐标。
# 用 Python 标准库；ngspice、Verilator 没有装，对应的那几个会说一句话跳过。没有一块板真的做出来过，表上的数都是算的。
#
# 付钱之前
#   make cost                 五块 G1 的零件和空板要多少钱
#   make cart                 检查购物车 data/cart.csv（CART=ex/cart.csv 换一份，BOARDS=1 只做一块）
# 焊接
#   make oven                 板子进炉子，几个地方各到几度（WAY=toaster 小烤箱，WAY=plate 加热台，LEAD=1 有铅；
#                             UP= FROM= TO= SOAK= PEAK= HOLD= DOWN= 换曲线，COPPER=0 板里没有铜平面）
#   make oven-ng              和公式、和 ngspice 比
# 测试台：一块有毛病的板子，一只万用表
#   make bench N=1 ASK="R +3V3, on, look"     量第 1 号板；BOARD=g1 换大板；GOOD=1 旁边印上好板子的读数；不写 ASK 就一句一句问
#   make list                 这块板可能有的全部毛病（BOARD=g1）
#   make ng                   和 ngspice 比：每一个节点差多少（BOARD=g1）
#   make smoke                电源限流和不限流，结局差多少（N= 小板的几号；ALL=1 全部毛病）
# 第一次通电
#   make first                步骤表（BOARD=count4 小板的）
#   make first-all            全部毛病走一遍，每一步抓住多少
#   make form                 空白的记录，五块板用
#   make five                 五块板一起量（COUNT=1 和兄弟比，多抓住多少；ANSWER=1 答案）
# 找毛病
#   make halve                哪一表最值得先量，三种量法平均几表（BOARD=g1 要一分钟）
#   make hunt N=3             看程序怎样查第 3 号板
# 板子自己查自己（要 Verilator，第一次编译不到一分钟）
#   make selftest             十二种毛病，自检程序怎么说（CASE=1 只看一种，印出控制台上的字）
#   make who                  步骤表没有抓住的，后来是谁发现的（RUN=1 真的一种一种跑，十分钟上下）
# 仪器
#   make probe                同一个沿，长地线和小弹簧（MM= 地线多长，NG=1 和 ngspice 比）
#   make alias                逻辑分析仪采得太慢（FS= 每秒采多少 M 次）
#   make touch                在 J7 上夹一只探头，存储器的时钟还合不合格
#   make wobble               时好时坏的毛病，要连着好几次才算修好（FAIL=2 RUNS=10 修之前的记录；DICE=1 掷骰子验证）
# 其他
#   make plot-oven            画成网页 build/plot_oven.html。可以画的：oven probe
#   make widgets              网页部件里的 JavaScript 和 Python 对一遍；没有 node 就跳过
#   make ex-NAME              检查练习 ex/NAME.*；加 SOL=1 检查参考答案
#   make check                抽查全部结论，确认弄坏的会被发现，参考答案都通过（约两分钟，第一次多半分钟）
OWN_CHECK := 1
EX := cart runs found recipe limits choose
include ../../labs/common.mk
export PATH := $(PATH):/opt/homebrew/bin:/usr/local/bin

opt = $(foreach n,$(1),$(if $($(n)),--$(n) $($(n))))

.PHONY: cost cart oven oven-ng bench list ng smoke first first-all form five halve hunt selftest who probe alias touch wobble widgets
cost:
	@$(PY) order.py
cart:
	@$(PY) order.py --cart $(or $(CART),data/cart.csv) $(call opt,BOARDS)
oven:
	@$(PY) oven.py $(call opt,WAY LEAD COPPER UP FROM TO SOAK PEAK HOLD DOWN)
oven-ng:
	@$(PY) oven_ng.py $(call opt,WAY)
bench:
	@$(PY) ask.py --board $(or $(BOARD),count4) --n $(or $(N),1) $(call opt,GOOD) $(if $(ASK),--ask "$(ASK)")
list:
	@$(PY) faults.py --board $(or $(BOARD),count4)
ng:
	@$(PY) ng.py --board $(or $(BOARD),count4)
smoke:
	@$(PY) smoke.py $(call opt,ALL N)
first: | $(B)
	@$(PY) first.py --board $(or $(BOARD),g1)
first-all: | $(B)
	@$(PY) first.py --board $(or $(BOARD),g1) --all 1
form: | $(B)
	@$(PY) first.py --board $(or $(BOARD),g1) --form 5
five: | $(B)
	@$(PY) five.py $(call opt,COUNT ANSWER)
halve: | $(B)
	@$(PY) halve.py --board $(or $(BOARD),count4)
hunt: | $(B)
	@$(PY) halve.py --board $(or $(BOARD),count4) --n $(or $(N),1)
selftest: | $(B)
	@$(PY) selftest.py $(if $(CASE),--n $(CASE))
who: | $(B)
	@$(PY) who.py $(call opt,RUN)
probe:
	@$(PY) probe.py $(call opt,MM NG)
alias:
	@$(PY) probe.py --alias $(or $(FS),24)
touch:
	@$(PY) touch.py
wobble:
	@$(PY) wobble.py $(call opt,FAIL RUNS DICE)

plot-%: | $(B)
	@$(PY) plots.py $*

widgets: | $(B)
	@$(PY) widget_check.py

$(addprefix ex-,$(EX)): ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

check: | $(B)
	@$(PY) check.py
	@$(PY) widget_check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：bringup"
