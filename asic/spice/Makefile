# 晶体管级仿真：ngspice + sky130 的晶体管模型。先在课程根目录运行 python3 tools/setup_spice.py（模型）和 python3 tools/setup.py --pdk（.lib）
#
# 手写的网表，直接交给 ngspice：
#   make fets                 一只 N 管、一只 P 管的电流曲线
#   make inv_dc               反相器的传输曲线、翻转点、噪声容限
#   make inv_tran             反相器的延迟和转换时间；加 SA=raw 用没处理过的提取网表，加 RC=none 去掉单元内部的寄生电容，看看各差多少
# 用脚本批量运行：
#   make char CELL=inv_1      整张 7 × 7 延迟表，和 .lib 逐格对照（PIN=B 换输入，CORNER=ss|ff 换工艺角）
#   make point CELL=inv_1     只量一格（SLEW= ns，LOAD= pF）
#   make compare              几个单元、三个工艺角各和 .lib 比一遍，只看最大相差多少
#   make fo4    make ring N=11    make cin    make pvt    make vt    make size-vtc    make size-speed    make stack
#   make setup EDGE=fall|rise     make hold EDGE=rise|fall     make meta
#   make leak   make leak-temp    make leak-gmin    make leak-path
#   make sram   make sram-read    make sram-write    make sram-mc    make sram-vmin
#   make energy    make energy-slew    make energy-lib    make energy-vdd
# 看曲线：
#   make plot-inv_dc          画成网页 build/plot_inv_dc.html。可以画的：fets inv_dc inv_tran char ring size setup meta leak sram energy
# 其他：
#   make model                晶体管的模型文件里有什么
#   make thresholds           .lib 开头写着的测量定义
#   make sa CELL=inv_8        提取网表里每只管子的 SA、SB
#   make ex-NAME              检查练习 ex/NAME.*；加 SOL=1 检查参考答案
#   make check                抽查上面各项，并确认几份故意弄坏的会被发现；全部参考答案都要通过
OWN_CHECK := 1
EX := aoi21 measure bulk vm driver bitcell
include ../../labs/common.mk
export PATH := $(PATH):/opt/homebrew/bin:/usr/local/bin

SA     ?= fix
RC     ?=
CELL   ?= inv_1
PIN    ?= A
CORNER ?= tt
N      ?= 11
EDGE   ?= fall
SLEW   ?= 0.0531
LOAD   ?= 0.00952
export SA RC
# ngspice 的开场白，页面和终端上都不看；全文在 build/*.log
NOISE  := ^$$|^Note:|^Circuit:|^option SCALE|^Doing analysis|^Using KLU|^No\. of Data

.PHONY: cells model fets inv_dc inv_tran char point thresholds sa compare fo4 ring cin pvt vt size-vtc size-speed stack setup hold meta leak leak-temp leak-gmin leak-path sram sram-read sram-write sram-mc sram-vmin energy energy-slew energy-lib energy-vdd

# SA=raw、RC=none 用另外生成的网表；手写的 .sp 里 include 的那一行跟着换
VARIANT := $(if $(filter-out fix,$(SA)),_$(SA))$(if $(RC),_norc)
cells: | $(B)
	@$(PY) cells.py --sa $(SA) $(if $(RC),--rc $(RC)) > $(B)/cells.log || (cat $(B)/cells.log; false)

fets inv_dc inv_tran: cells
	@$(if $(VARIANT),sed 's#cells.spice#cells$(VARIANT).spice#' $@.sp > $(B)/$@$(VARIANT).sp)
	@$(if $(quiet),,echo "ngspice -b $(if $(VARIANT),$(B)/$@$(VARIANT).sp,$@.sp)")
	@ngspice -b $(if $(VARIANT),$(B)/$@$(VARIANT).sp,$@.sp) > $(B)/$@.log 2>&1 || (cat $(B)/$@.log; false)
	@grep -vE '$(NOISE)' $(B)/$@.log

char:
	@$(PY) char.py $(CELL) --pin $(PIN) --corner $(CORNER)
point:
	@$(PY) char.py $(CELL) --pin $(PIN) --corner $(CORNER) --point $(SLEW) $(LOAD)
model:
	@$(PY) model.py
thresholds:
	@$(PY) libhead.py
sa:
	@$(PY) cells.py --list-sa $(CELL)
compare:
	@$(PY) char.py --compare
fo4 cin pvt vt:
	@$(PY) chain.py $@ --corner $(CORNER)
ring:
	@$(PY) chain.py ring $(N)
size-vtc size-speed:
	@$(PY) sizing.py $(@:size-%=%)
stack:
	@$(PY) stack.py
setup hold:
	@$(PY) ff.py $@ $(EDGE)
meta:
	@$(PY) ff.py meta
leak:
	@$(PY) leak.py states
leak-temp leak-gmin leak-path:
	@$(PY) leak.py $(@:leak-%=%)
sram:
	@$(PY) sram.py butterfly
sram-read sram-write sram-mc sram-vmin:
	@$(PY) sram.py $(@:sram-%=%)
energy:
	@$(PY) energy.py load
energy-slew energy-lib energy-vdd:
	@$(PY) energy.py $(@:energy-%=%)

plot-%: cells
	@$(PY) plots.py $*

$(addprefix ex-,$(EX)): ex-%: cells
	@$(PY) judge.py $* $(EXDIR)

check: cells
	@$(PY) check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：spice"
