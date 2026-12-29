# 手工搭门：直接用 sky130 的库单元搭加法器、比较器、移位器、ALU、乘法器，再和综合工具比。先在课程根目录运行 python3 tools/setup.py --pdk（.lib）
#
# 第一份手工网表：
#   make first                 32 位二选一，32 个 o22ai_1；make first-tool 工具做的同一个电路；make first-broken 故意接错一根线
#   make first-asked           同一行 RTL，换一种照式子映射的配方；make first-named 配方不换，RTL 里点名一只反相器
# 搭一个，马上看多大、多快、对不对：
#   make adder K=bk            加法器。K 是前缀网络的名字（ripple bk sklansky ks hc sk2 sk4 skip4 …）、fa 或者 gates；加 LOW=8，最低 8 位用一串全加器
#   make steps                 从课本上的画法开始，一次加一个主意
#   make mult                  32 × 32 位乘法器，两种；整个证明一遍，再故意弄错几处
# 和工具比：
#   make show B=adder          录下来的比较。B 可以是 adder eq lt branch shift alu_core mul
#   make cells B=shift T=1500  各方的赢家在这个目标延迟下用了哪些单元
#   make compare B=eq          重新比一遍（eq、lt 几分钟，alu_core、mul 要一个小时以上；JOBS=4 同时跑四个）
#   make tries                 试过没有用的几样，重新比一遍
#   make find T=1100           自己搜一个前缀网络，几分钟；加 START=ks 换起点，SEED=2 换随机数
# 给工具换配方：
#   make best SRC=rtl/sum8.sv TOP=sum8     任何一份 RTL：全部配方各综合几次，同样快的时候比大小，再写出一份能拿走的 Yosys 脚本
#   make recipes               哪种配方适合哪种电路，录下来的表；重新跑：python3 recipes.py，几分钟
#   make fasteps               32 × 32 位乘法器从一行 x * y 到手工，一步一步，几分钟
# 布局布线以后（结果是录下来的；自己重新布要装 LibreLane，几个小时：python3 layout.py alu_core）：
#   make layout                ALU，三方各种填充率的结果
# 手工 ALU 的想法，写成普通的 RTL：
#   make lean                  rtl/alu_lean.sv 三块分开综合，三种进位树，和课程的 ALU 证明等价；make lean-test 装进处理器跑测试
# 装回处理器：
#   make core                  手工的 ALU 装进 core_trap，跑官方指令测试和随机程序；make core-broken 换一份接错线的
#   make context               ALU 在处理器里的处境：操作数什么时候到，结果出来以后还要多久
#   make power                 用处理器里录下来的操作数，算 ALU 的功耗，毛刺也算
# 录下来的长时间运行：
#   make runs                  录了哪些、过期没有；make run-NAME 打印一份
# 其他：
#   make ex-NAME               检查练习 ex/NAME.*；加 SOL=1 检查参考答案
#   make check                 录下来的网表重新量、重新证明；故意弄坏的必须被发现；全部参考答案都要通过
OWN_CHECK := 1
EX := eq32 mul8 lt32 zbbctl myadd
include ../../../labs/common.mk
export PATH := $(PATH):/opt/homebrew/bin:/usr/local/bin

K     ?= bk
LOW   ?=
T     ?= 1100
START ?= bk
SEED  ?= 1
JOBS  ?= 2
NET   ?= nets/alu_core_hand_1600.v
SRC   ?= rtl/sum8.sv
TOP   ?= sum8
export JOBS

.PHONY: first first-tool first-asked first-named first-broken adder steps mult show cells compare tries find best recipes fasteps lean lean-test layout core core-broken context power runs

first:
	@$(PY) first.py build
first-tool:
	@$(PY) first.py tool
first-asked:
	@$(PY) first.py asked
first-named:
	@$(PY) first.py named
first-broken:
	@$(PY) first.py broken

adder:
	@$(PY) adders.py $(K) $(LOW)
steps:
	@$(PY) adders.py steps
mult:
	@$(PY) algebra.py

show:
	@$(PY) compare.py show $(or $(B),adder)
cells:
	@$(PY) compare.py cells $(or $(B),shift) $(T)
compare:
	@$(PY) compare.py $(or $(B),eq)
tries:
	@$(PY) tries.py
find:
	@$(PY) search.py $(T) --start $(START) --seed $(SEED)

best:
	@$(PY) recipes.py use $(SRC) $(TOP)
recipes:
	@$(PY) recipes.py show
fasteps:
	@$(PY) usefa.py

lean:
	@$(PY) lean.py
lean-test:
	@$(PY) lean.py test

layout:
	@$(PY) layout.py show alu_core

core:
	@$(PY) incore.py test $(NET)
core-broken:
	@$(PY) incore.py broken $(NET)
context:
	@$(PY) context.py show
power:
	@$(PY) power.py alu

runs:
	@$(PY) runs.py
run-%:
	@$(PY) runs.py show $*

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge_ex.py $* $(EXDIR)

check:
	@$(PY) check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：hand/gate"
