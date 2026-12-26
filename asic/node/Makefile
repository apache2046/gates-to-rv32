# 更小的晶体管：名字和尺寸、短沟道、鳍和片、EUV、连线、同一个核放进 7 nm 的预测工艺
#
# 只要 Python 就能跑：
#   make nodes           十二种工艺：名字，和真正的尺寸          make nodes-area   名字说小多少，尺寸说小多少
#   make nodes-sram      SRAM 位元一代一代                      make nodes-plan   行业路线图
#   make field           沟道变短：平面、鳍、线三种结构          make field-map L=20    哪里在听漏极的
#   make field-lambda FIN=6.5    漏极的影响能伸多远             make field-depth       平面管想留在 30 nm 要付什么
#   make fin-flavour     同一片鳍，三种阈值                     make width        一个反相器里摆得下多宽的栅极
#   make cell            公布的晶体管密度是怎样算出来的          make cell-tracks  单元压矮，鳍跟着少
#   make cell-try GATE=48 HIGH=120 GAP=1    自己定一个单元
#   make euv             193 nm 和 13.5 nm，一次曝光能印多密     make photons      光子够不够
#   make rough DOSE=30   同样的线，剂量不同，边缘有多毛
#   make wire-why        线变细，电阻为什么涨得更快              make wire-power WATT=2   电从正面送下来要多少根柱子
#   make field-check     电势算得对不对，和纸笔比；BUG=1、BUG=2 各故意弄坏一处   make field-real   和两种别人的鳍比
# 还要 ngspice 和 SKY130 的晶体管模型（python3 tools/setup.py --spice）：
#   make short           SKY130 的 N 管从 8 µm 缩到 0.15 µm      make fin          一片鳍和一只平面管，同一把尺子
# 还要工艺库（python3 tools/setup.py --pdk --ics55 --ihp --asap7）和 Yosys；没装的那一种会跳过：
#   make core            同一个核，四种工艺；RECIPE=speed 图快    make core-why     面积差几十倍，差在哪几项
#   make wire            1 mm 的线要走多久，中继放几个
# 选做，没装就跳过：
#   make fin-live        在自己的机器上重跑 FinFET 的曲线（怎样准备看 data/SOURCE.txt）
# 练习和检查：
#   make ex-NAME         检查练习：honest drive split repeat；加 SOL=1 检查参考答案
#   make widgets         网页上两个部件里的公式和 Python 对一遍（要有 Node.js，没有就跳过）
#   make check           每个结论抽查一项，故意弄坏的必须被发现，参考答案都要通过
#
# ASAP7 是预测工艺：没有工厂照它生产。这里所有的面积和频率都只有单元，没有连线。
OWN_CHECK := 1
EX := honest drive split repeat
include ../../labs/common.mk
export PATH := $(PATH):/opt/homebrew/bin:/usr/local/bin

L      ?= 20
FIN    ?= 6.5
DOSE   ?= 30
GATE   ?= 54
HIGH   ?= 270
GAP    ?= 2
WATT   ?= 2
RECIPE ?= area

.PHONY: nodes field fin width cell euv photons rough short wire core widgets
nodes field fin width cell euv short wire:
	@$(PY) $@.py
nodes-area nodes-sram nodes-plan:
	@$(PY) nodes.py $(@:nodes-%=%)
field-lambda:
	@$(PY) field.py lambda $(FIN)
field-depth:
	@$(PY) field.py depth
field-check:
	@$(PY) field.py check $(BUG)
field-real:
	@$(PY) field.py real
field-map:
	@$(PY) field.py map $(L)
fin-flavour:
	@$(PY) fin.py flavour
fin-live:
	@$(PY) finlive.py
cell-tracks:
	@$(PY) cell.py tracks
cell-try:
	@$(PY) cell.py try $(GATE) $(HIGH) $(GAP)
photons:
	@$(PY) euv.py photons
rough:
	@$(PY) euv.py rough $(DOSE)
wire-why:
	@$(PY) wire.py why
wire-power:
	@$(PY) wire.py power $(WATT)
core:
	@$(PY) core.py $(RECIPE)
core-why:
	@$(PY) core.py why
widgets:
	@$(PY) widgets.py

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge.py $* $(EXDIR)

# 练习 repeat 要用 SKY130 和 ASAP7 两种库；没装就不查它的参考答案
KITS := $(and $(wildcard $(ROOT)/.tools/pdk/sky130_fd_sc_hd),$(wildcard $(ROOT)/.tools/pdk/asap7))
check: | $(B)
	@$(PY) check.py
	@$(PY) widgets.py
	@$(MAKE) -s solutions $(if $(KITS),,EX="$(filter-out repeat,$(EX))")
	@$(if $(KITS),,echo "跳过  练习 repeat：先运行 python3 tools/setup.py --pdk --asap7")
	@echo "CHECK PASS：node"
