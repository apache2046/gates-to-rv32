# 封装：从晶圆到一颗能焊的芯片。只用 Python 标准库；地弹另外要 ngspice（macOS：brew install ngspice，Ubuntu：sudo apt install ngspice）
# 焊盘的位置读 asic/chip/pads.csv，引脚读 computer/pins.csv；没有前一个文件，就自己造一圈差不多的
#
# 封装里有什么、封装线怎么走：
#   make weigh                 称一颗 QFN-48：每种材料多少，厚度和线长从质量里推出来
#   make gold                  键合线用铜、用金，材料钱差多少
#   make line                  一片晶圆走过封装线，查得到速度的几道工序各要多久
#   make street                划片槽从 50 加宽到 150 µm，少多少颗；DIE=1 换成 1 mm 见方的裸片        make bend  线长一倍，塑封时弯多少
# 打线图：
#   make bonds                 排出打线表 build/bonds.csv，用六条规则检查
#   make sizes                 焊盘排得密一点，裸片能小多少，线和线之间还剩多少
#   make bond-check FILE=…     检查任意一张打线表            make draw FILE=…  画出来（build/*.svg，用浏览器打开）
#   make break NAME=mirror     弄错一种再检查：straight swap mirror rotate tiny shift thick forgot
#   make breaks                八种都试，每一种都要被该抓它的规则抓住
# 一根线是一个线圈：
#   make coil                  电感的公式，和 TI 的表对照    make together  几根线并联    make ours  自己的线
#   make adi                   和 ADI 公布的数对照：我们偏低    make melt  多大的电流烧断一根线
#   make fit                   让驱动管的模型凑 IHP 公布的边沿
#   make bounce                16 个输出一起翻转，地线的四种接法    make count  1 到 32 个    make remedy  补救办法    make guess  第一次凭感觉的结果
# 散热：
#   make heat                  解导热方程的程序，和两道精确解对照
#   make up5k                  预测 iCE40UP5K-SG48 的 θJA    make theta  十四组公布值逐条对照（约 15 秒）    make grid  网格切细
#   make unsolder              底部焊盘不焊、过孔换几个、板子换一换    make die  裸片从小到大    make ours-heat  自己的裸片
# 选封装、能活多久、多少钱：
#   make pick WISH="pins=48 area=60 h=1.0 theta=40"          不写 WISH 就列出整张表
#   make steam                 回流焊时封装里的水汽压力      make floor LEVEL=3 OUT="9 20 0 30"  开袋计时
#   make life PARTS=231 HOURS=1000    寿命试验证明了什么     make esd  人体放电的级别
#   make quote                 封装十颗要多少钱；PITCH=80 把焊盘挤密、裸片缩小再算              make others  另外两条路
# 检查：
#   make widget                网页上两个部件的算法，和这里的 Python 逐个数比对（要有 node）
#   make ex-NAME               检查练习 diagram ground vias floor life；加 SOL=1 检查参考答案
#   make check                 抽查上面各项，确认故意弄坏的会被发现；参考答案都要通过（约半分钟）
OWN_CHECK := 1
EX := diagram ground vias floor life
include ../../labs/common.mk
export PATH := $(PATH):/opt/homebrew/bin:/usr/local/bin

FILE  ?= build/bonds.csv
NAME  ?= mirror
WISH  ?=
LEVEL ?= 3
OUT   ?= 9 20 0 30
DIE   ?=
PITCH ?=
PARTS ?= 231
HOURS ?= 1000

.PHONY: weigh gold line street bend bonds sizes bond-check draw break breaks coil together ours adi melt fit bounce count remedy guess heat up5k theta grid unsolder die ours-heat pick steam floor life esd quote others widget

weigh:
	@$(PY) weigh.py
gold:
	@$(PY) weigh.py gold
line:
	@$(PY) line.py
street:
	@$(PY) line.py street $(DIE)
bend:
	@$(PY) line.py bend

bonds:
	@$(PY) bond.py plan
sizes:
	@$(PY) bond.py sizes
bond-check:
	@$(PY) bond.py check $(FILE)
draw:
	@$(PY) draw.py $(FILE)
break:
	@$(PY) bond.py break $(NAME)
breaks:
	@$(PY) bond.py breaks

coil:
	@$(PY) coil.py table
together ours adi melt:
	@$(PY) coil.py $@
fit count remedy guess:
	@$(PY) bounce.py $@
bounce:
	@$(PY) bounce.py ground

heat:
	@$(PY) heat.py
up5k grid die:
	@$(PY) qfn.py $@
theta:
	@$(PY) qfn.py table
unsolder:
	@$(PY) qfn.py pad
ours-heat:
	@$(PY) qfn.py ours

pick:
	@$(PY) pick.py $(WISH)
steam esd:
	@$(PY) life.py $@
floor:
	@$(PY) life.py floor $(LEVEL) $(OUT)
life:
	@$(PY) life.py test $(PARTS) $(HOURS)
quote:
	@$(PY) quote.py $(if $(PITCH),pitch=$(PITCH))
others:
	@$(PY) quote.py others
widget:
	@$(PY) widget.py

$(addprefix ex-,$(EX)): ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

check: | $(B)
	@$(PY) check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：package"
