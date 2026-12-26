# 供电、串扰、电迁移：线自己的物理。用到的版图数据已经在 data/ 里，不需要先做版图。
# 带 * 的要 ngspice 和 sky130 的晶体管模型：先在课程根目录运行 python3 tools/setup_spice.py
#
# 供电：
#   make static            静态压降：自己解电阻网，和 PDNSim 逐个单元对账
#   make crowd             哪里的电流最挤：金属和通孔各用掉上限的几成，和 PDNSim 对（NET=VGND 换成地）
#   make pads              电源从几个地方进来
#   make straps            电源条加密、加宽：压降降多少，占掉多少走线的轨道
#   make one PADS="0,0.5 1,0.5" PITCH=0.5 WIDTH=1.6 CUT=22,181       自己定一种；CUT 是故意少打的那个通孔
#   make load              处理器的电流波形：平均、峰值
#   make decap *           去耦电容单元各有多大，整片一共多少
#   make droop *           电源最低掉到多少：自己积分，和 ngspice 对
#   make sweep             引脚数、片上电容，各有多大用处
#   make slow *            电源在抖的时候，一串门慢多少
#   make volts             电压低一点，处理器最慢的路慢多少（工艺库自带的几档电压）
# 串扰：
#   make cap               两根线之间的电容：自己解电场，和 PDK 的两份数据对
#   make space             线距、隔一根地线，耦合电容各是多少
#   make share             处理器里的线，有多少电容是和邻居之间的
#   make xtalk *           邻居不动、同向、反向：延迟和毛刺
#   make length *          线多长才要紧
#   make align *           邻居早一点、晚一点动
#   make wires *           自己写的两根线的仿真器（网页部件用的就是它），和 ngspice 对
#   make fix *             六种对策
#   make miller            整颗处理器：耦合电容乘 0、1、2、3，再加上时间窗口
# 电迁移：
#   make stress            一根线里的应力随时间怎样变，和级数解对
#   make black             电流加倍，多久裂开，空洞又长得多快；和论文里的数对
#   make blech             多短的线裂不了；线里原来有拉应力又怎样
#   make twoway            电流来回换方向
#   make life              温度和电流变一点，寿命变成几倍
#   make many              一个通孔的寿命和许多个串在一起的寿命
#   make heat              线自己热几度
# 合起来：
#   make report            报告里和线有关的数，各用掉上限的几成，先改哪一样
# 其他：
#   make plot-current      画成网页 build/plot_current.html。可以画的：current droop volts xtalk * align *
#   make data              从做完的处理器版图重新取一遍 data/（要先在 asic/gds 里 make gds D=rv32；这一步约 4 分钟）
#   make widgets           网页上三个部件里的算法，和这里的 Python 逐个数对（要有 Node.js）
#   make ex-NAME           检查练习 ex/NAME.*；加 SOL=1 检查参考答案
#   make check *           每一样都和独立的结果比，并确认几份故意弄错的会被发现；全部参考答案都要通过
OWN_CHECK := 1
EX := pads width decap pair star
include ../../labs/common.mk
export PATH := $(PATH):/opt/homebrew/bin:/usr/local/bin

NET   ?= VPWR
PADS  ?= corner
PITCH ?= 1
WIDTH ?= 1.6
CUT   ?=

.PHONY: static crowd pads straps one load decap droop sweep slow volts cap space share xtalk length align fix wires widgets miller stress black blech twoway life many heat report data
static pads straps:
	@$(PY) grid.py $@ --net $(NET)
crowd:
	@$(PY) grid.py crowd --net $(NET)
one:
	@$(PY) grid.py one --net $(NET) --pads "$(PADS)" --pitch $(PITCH) --width $(WIDTH) $(if $(CUT),--cut $(CUT))
load decap droop sweep slow: | $(B)
	@$(PY) pulse.py $@
cap:
	@$(PY) cap2d.py table
space:
	@$(PY) cap2d.py space
volts share miller:
	@$(PY) sta.py $@
length align fix: | $(B)
	@$(PY) xtalk.py $@
xtalk: | $(B)
	@$(PY) xtalk.py cases
wires: | $(B)
	@$(PY) wires.py
widgets: | $(B)
	@$(PY) widget_check.py
stress black blech twoway life many heat:
	@$(PY) em.py $@
report:
	@$(PY) report.py
data:
	@$(PY) extract.py all
plot-%: | $(B)
	@$(PY) plots.py $*

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge.py $* $(EXDIR)

check: | $(B)
	@$(PY) check.py
	@$(PY) widget_check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：pdn"
