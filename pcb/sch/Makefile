# 原理图：一颗芯片周围要有什么。板子是 pcb/g1 里的 G1，这里只读它的网表。
# 只用 Python 标准库和 Icarus；ngspice、KiCad 没有装，对应的那几个会说一句话跳过。
#
#   make rules                检查单：数据手册的要求写成程序，对着整块板的网表查
#                             ONLY="U1 …" 桌上只有这几个器件   WITHOUT="C6 …" 漏焊   SWAP="U2.2 U2.5" 接反   CUT=U1.30 没有接   NET=文件 换网表
#                             EDIT=R50=10k 换一个值，EDIT=R7.1=+5V 改接到别的网络
#   make grow                 从一颗芯片开始，一步一步搭起来，看单子变短
#   make budget               电的账和稳压器的温度（TA= 周围几度，VIN= USB 送来几伏，U5= 换一只稳压器）
#   make carry                标着 500 mA 的稳压器，实际能送多少
#   make spread               同一颗稳压器的两种封装，热怎样摊到板上，和手册的热阻对一对（约一分钟；VIAS= 焊盘底下几个过孔，FINE= 格子多细）
#   make startup              上电的头几毫秒（CT= 开关的斜率电容 pF，0 是空着；SWITCH=0 不要开关）
#   make cap                  去耦电容：芯片忽然要电的时候谁顶上（FAR= 电容离芯片几毫米）
#   make first                复位和 flash 谁先醒（CHIP=0 只用上拉电阻，SLOPE= 每毫秒升几伏）
#   make first-table          把允许的斜率试一遍
#   make dac                  两个电阻凑成的数模转换（HI= LO= 电阻，PAD= 芯片的脚自己多少欧）
#   make best                 在 E24 系列里试遍每一对
#   make shifter              键盘的电平转换（DIRECT=1 一根线直接接，DEAD=1 板子还没有电，CABLE= 线的电容 pF）
#   make bss138               晶体管的模型和数据手册的曲线对一遍
#   make draw                 用 KiCad 画自己的复位小板，ERC 检查（BUG=flag、typo、lamp、pull 故意画错一处）
#   make sim-reset            复位小板的仿真（SWAP= WITHOUT=；NET= 自己用鼠标画的那一份）
#   make erc                  让 KiCad 检查整块 G1（SWAP="U2.2 U2.5" 先接反两只脚）
#   make boot                 给整块板通电，几秒钟（WITHOUT= SWAP= CUT= EDIT= NET=；FLIP=1 插头翻过来插；REAL=1 真的等 240 ms，慢十倍）
# 看曲线：
#   make plot-startup         画成网页 build/plot_startup.html。可以画的：grow carry startup cap first dac shifter
# 其他：
#   make record               要 KiCad：重新记下 ERC 对每一种画法说的话，写进 data/erc.txt
#   make widgets              网页部件里的 JavaScript 和 Python 对一遍；没有 node 就跳过
#   make ex-NAME              检查练习 ex/NAME.*；加 SOL=1 检查参考答案
#   make check                抽查全部结论，确认弄坏的会被发现，参考答案都通过（不到一分钟）
OWN_CHECK := 1
EX := repair choose dac3 missing rule
include ../../labs/common.mk
export PATH := $(PATH):/opt/homebrew/bin:/usr/local/bin

opt = $(foreach n,$(1),$(if $($(n)),--$(n) $($(n))))
CHANGE = $(if $(ONLY),--only $(ONLY)) $(if $(WITHOUT),--without $(WITHOUT)) $(if $(SWAP),--swap $(SWAP)) $(if $(CUT),--cut $(CUT)) $(if $(EDIT),--edit $(EDIT)) $(if $(NET),--net $(NET))

.PHONY: rules grow budget carry spread startup cap first first-table dac best shifter bss138 draw sim-reset erc record boot widgets
rules:
	@$(PY) rules.py $(CHANGE)
grow:
	@$(PY) rules.py --grow $(CHANGE)
budget:
	@$(PY) budget.py $(call opt,TA VIN U5)
carry:
	@$(PY) budget.py --carry 1 $(call opt,VIN)
spread:
	@$(PY) spread.py $(if $(VIAS),--vias $(VIAS)) $(if $(FINE),--fine $(FINE))
startup:
	@$(PY) startup.py $(call opt,CT SWITCH)
cap:
	@$(PY) cap.py $(call opt,FAR)
first: | $(B)
	@$(PY) first.py $(call opt,CHIP SLOPE TRIP EXTRA)
first-table: | $(B)
	@$(PY) first.py --table 1
dac:
	@$(PY) dac.py $(call opt,HI LO PAD)
best:
	@$(PY) dac.py --best 1 $(call opt,PAD)
shifter:
	@$(PY) shifter.py $(call opt,CABLE DIRECT DEAD)
bss138:
	@$(PY) shifter.py --part 1
draw:
	@cd ../flow && BUG=$(BUG) $(PY) sch.py ../sch/reset/reset.py
sim-reset: | $(B)
	@$(PY) small.py $(if $(WITHOUT),--without $(WITHOUT)) $(if $(SWAP),--swap $(SWAP)) $(if $(NET),--net $(NET))
erc: | $(B)
	@$(PY) erc.py $(SWAP)
record: | $(B)
	@$(PY) record.py
boot: | $(B)
	@$(PY) boot.py $(if $(REAL),,--quick) $(if $(FLIP),--flip) $(if $(WAVE),--wave) $(CHANGE)

plot-%: | $(B)
	@$(PY) sch_plots.py $*

widgets: | $(B)
	@$(PY) widget_check.py

$(addprefix ex-,$(EX)): ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

check: | $(B)
	@$(PY) check.py
	@$(PY) widget_check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：sch"
