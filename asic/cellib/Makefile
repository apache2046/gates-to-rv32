# 标准单元库：打开单元看里面，量它，比它。先在课程根目录运行 python3 tools/setup.py --pdk（.lib）；带 ngspice 的几项还要 python3 tools/setup_spice.py（模型）
#
# 看单元里面：
#   make show C=a21oi_1            一级一级列出上拉、下拉各是什么；C="a b c" 一次看几个；F=文件 换一份网表
#   make truth C=xor2_1            把晶体管当开关，跑出真值表
#   make verify                    全部单元：晶体管搭出来的功能和 Liberty 写的逐一比对；make verify-break 故意接错一只管子
#   make outputs                   输出引脚叫 Y 还是 X，差在哪里
#   make row C=a21oi_1             两行晶体管怎样排，扩散区在哪里断开；加 ORDER="A1 B1 A2" 换个次序
#   make width                     按同一条规矩算每个单元的宽度，和真的比
# 拼几个单元：
#   make mini T='n = nand2_1(a, b); y = inv_1(n)'      多大、多快；加 T2='…' 再给一个，顺便检查功能是不是一样
#   make pins C=mux2_1             输入引脚的次序
#   make bargain                   每种功能和最省的拼法比；C="xor3_1 or4b_1" 只看几个；make bargain-all 全部
#   make load                      库单元和自己拼的，推多重的负载时谁快；C=and3b_1 只看一个，大号也放进来
#   make asktool                   把十种偏大的功能交给综合工具，用三份脚本，看它挑什么
#   make catalogue                 三套库各有多少种功能，多有什么用
# 逻辑努力：
#   make effort                    常用单元的 g 和 p，两种量法   make effort-spice    用 ngspice 量三个，和查表得到的对照
#   make path                      一条路径用三种办法定大小   make stages          同样的负载，分成几级最快
# 用单元的人要知道的：
#   make fast                      信号走哪个输入最快        make slew C=nand2_1    输入的边沿变缓，要付什么代价
#   make free                      面积一样、驱动更强的单元
# Liberty：
#   make leak C=nand2_1            每种输入状态漏多少        make arcs C=dfrtp_1   有哪些弧、哪些约束
#   make char                      自己给 a21oi_1 做一份 .lib，和工厂的逐格比；make char-compare 只比
#   make char-states               同一条弧，其余输入不同时差多少；make char-sta 两份 .lib 各给 OpenSTA 用一次
#   make family                    触发器一家：多大，几只管子，多快
#   make point C=nand2_1 PIN=A     只量一点，三种精细程度的网表各量一次（SLEW= ns，LOAD= pF）
#   make setup                     dfxtp_1 的建立时间，自己量的和工厂的并排；make setup-measure 重新量，约三分钟
# 别的库：
#   make sisters                   hs ms ls hd hdll 排在一起（CORNER=ss 换慢角，多一套 lp）；make sisters-chain 同一个小电路各要多久
#   make sisters-leak              各库的反相器漏多少：文件里写的，和同一套模型仿真的；make sisters-leak-measure 重新仿真（要完整的工艺包）
#   make sisters-fetch             重新下载原始文件（约 18 MB），再摘成 data/sisters.json
# 其他：
#   make data-check                data/ 里的管子和版图，跟完整的 PDK 再对一遍（没有装就跳过）
#   make ex-NAME                   检查练习 ex/NAME.txt；加 SOL=1 检查参考答案
#   make check                     上面各项都跑一遍，并确认故意弄坏的会被发现；全部参考答案都要通过
OWN_CHECK := 1
EX := who pins row sleep size trap
include ../../labs/common.mk
export PATH := $(PATH):/opt/homebrew/bin:/usr/local/bin

C      ?= a21oi_1
PIN    ?= A
SLEW   ?= 0.0531
LOAD   ?= 0.00913
CORNER ?= tt

.PHONY: show truth outputs verify verify-break row width mini pins bargain bargain-all load asktool catalogue effort effort-spice path stages fast slew free leak arcs family char char-compare char-states char-sta point setup setup-measure sisters sisters-chain sisters-leak sisters-leak-measure sisters-fetch data-check

show:
	@$(PY) net.py $(if $(F),--file $(F)) $(C)
truth:
	@$(PY) net.py $(if $(F),--file $(F)) --truth $(C)
outputs:
	@$(PY) net.py --outputs
verify:
	@$(PY) net.py --verify
verify-break:
	@$(PY) net.py --verify --break
row:
	@$(PY) euler.py $(C) $(if $(ORDER),--order "$(ORDER)")
width:
	@$(PY) euler.py --width

mini:
	@$(PY) mini.py $(if $(OUT),--load $(OUT)) '$(T)' $(if $(T2),'$(T2)') $(if $(T3),'$(T3)')
pins:
	@$(PY) mini.py --pins $(C)
bargain:
	@$(PY) bargain.py $(if $(filter command line,$(origin C)),$(C))
bargain-all:
	@$(PY) bargain.py --all
load:
	@$(PY) cross.py $(if $(filter command line,$(origin C)),$(C))
asktool:
	@$(PY) asktool.py
catalogue:
	@$(PY) catalogue.py

effort:
	@$(PY) effort.py table
effort-spice:
	@$(PY) effort.py spice
path stages:
	@$(PY) effort.py $@

fast slew free:
	@$(PY) behave.py $@ $(C)
leak arcs family:
	@$(PY) entry.py $@ $(C)
char:
	@$(PY) char.py
char-compare char-states char-sta:
	@$(PY) char.py --$(@:char-%=%)
point:
	@$(PY) sim.py $(C) $(PIN) --slew $(SLEW) --load $(LOAD)
setup:
	@$(PY) ffsetup.py
setup-measure:
	@$(PY) ffsetup.py --measure

sisters:
	@$(PY) sisters.py --corner $(CORNER)
sisters-chain:
	@$(PY) sisters.py --chain --corner $(CORNER)
sisters-leak sisters-leak-measure:
	@$(PY) sisters.py --$(@:sisters-%=%)
sisters-fetch:
	@$(PY) sisters.py --fetch
data-check:
	@$(PY) extract.py --check

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge.py $* $(EXDIR)

check:
	@$(PY) check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：cellib"
