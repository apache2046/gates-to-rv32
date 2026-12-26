# 信号完整性：线不只是线。全部实验只用 Python 标准库；和 ngspice 的比较，没有装就跳过。
#
# 零件：line.py（传输线仿真器） field.py（走线截面的场求解器） plane.py（铜平面里的电流） net.py（从布好的板子 pcb/g1/out 上读一根网）
#       show.py（表格、选项） ng.py（调用 ngspice）
#
#   make edge                 过冲随“线长 / 边沿长”怎样变；三条流行的规矩各说多长算一根线
#   make bounce               一个台阶在线上来回弹，手算和仿真（RS= 驱动器，RL= 线尾的电阻）
#   make bounce-ng            换成我们板子上的线，和 ngspice 比
#   make term                 三种端接放在一起（MM= 线长）
#   make net                  我们板子上的 QSPI_SCK：在哪里分岔，每一段多长（NET=first 板子第一次布好的样子）
#   make redo                 第一次布好的板子不合格：剪短枝、加电阻，各救回多少
#   make r50                  串联电阻 R50 该取多大
#   make sck                  三种输出脚推动现在的 QSPI_SCK，几种串联电阻（R= 再加一种）
#   make z0                   特性阻抗：求解器、精确解、两条公式（W= H= ER= 只算一种截面，单位 mm）
#   make ground               U 形走线下面，电流从平面的哪里回来（H= CU= 换板子，单位 mm、um）
#   make cut                  快电流在平面里的分布，和公式比
#   make slot                 平面上切一道缝，回流绕多远（ROW= 缝在第几行）
#   make emit                 SCK 的谐波和 FCC 的限值：两种芯片推，各有各的时钟（改第一对：EDGE= 边沿 ns，R= 串联电阻，MHZ= 时钟）
#   make xtalk                串扰：同样两根线，只把平面推远
#   make gap                  串扰：平面不动，把线拉开；中间塞一根接地的线
#   make decap                几种去耦电容的配法，和目标阻抗比
#   make caps                 五只真的电容：谐振，加上直流以后还剩多少，100 MHz 上还是不是电容
#   make decap-ng             和 ngspice 的交流分析比
#   make pair                 差分对：USB 要的 90 Ω，两根线长短不一（W= GAP=）
#   make eye                  8 Gbit/s 走过有损耗的长线，眼睛还张不张得开（GBPS= MM= BOOST=）
#   make myths                四条流传很广的说法，各算一笔
# 故意弄坏：
#   make bounce BUG=echo      回去的波忘了减掉来的波。还有 z0 BUG=bare，slot BUG=blind，decap BUG=pure
# 看曲线：
#   make plot-term            画成网页 build/plot_term.html。可以画的：edge bounce term sck z0 cut emit xtalk decap eye
# 其他：
#   make widgets              网页部件里的 JavaScript 和 Python 对一遍；没有 node 就跳过
#   make ex-NAME              检查练习 ex/NAME.*；加 SOL=1 检查参考答案
#   make check                抽查全部结论，确认弄坏的零件会被发现，参考答案都通过
OWN_CHECK := 1
EX := term fifty caps slots acterm
include ../../labs/common.mk
export PATH := $(PATH):/opt/homebrew/bin:/usr/local/bin

EXPERIMENTS := edge bounce term net sck z0 ground slot emit xtalk decap pair eye myths
NAMES := RS RL TRIPS MM NET R W H T ER CU ROW EDGE MHZ GAP GBPS BOOST BUG
OPTS = $(foreach n,$(NAMES),$(if $($(n)),--$(n) $($(n))))

.PHONY: $(EXPERIMENTS) bounce-ng redo r50 cut gap caps decap-ng widgets
$(EXPERIMENTS):
	@$(PY) $@.py $(OPTS)

bounce-ng:
	@$(PY) bounce.py --ng $(OPTS)
redo r50:
	@$(PY) sck.py --$@ $(OPTS)
cut:
	@$(PY) ground.py --cut $(OPTS)
gap:
	@$(PY) xtalk.py --gap $(OPTS)
caps:
	@$(PY) decap.py --real $(OPTS)
decap-ng:
	@$(PY) decap.py --ng $(OPTS)

plot-%: | $(B)
	@$(PY) si_plots.py $* $(OPTS)

widgets: | $(B)
	@$(PY) widget_check.py

$(addprefix ex-,$(EX)): ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

check: | $(B)
	@$(PY) check.py
	@$(PY) widget_check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：si"
