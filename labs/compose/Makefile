# 把设计写大。sim- / lint- / synth- / ex- 等目标的含义见 ../common.mk 开头，这个目录另外有：
#   make sim-panel STEP=2                 灯控器改造到第几步：0 第一版，1 起名字，2 结构体，3 参数和 generate，
#                                         4 拆成小模块（默认，就是 panel/ 里的那一份），if 把握手线换成 interface
#   make sim-panel N=6                    换个灯数（STEP 3、4 才行）；STEP 0 – 2 改成六路的版本是 DUT=step0/panel6.sv N=6
#   make same STEP=3                      和第一版吃同样的输入，tx、lamp 的每一次跳变都要一样
#   make gate-panel                       综合成网表，接回同一个测试台（READER=slang 换一个读入器）
#   make cost                             加两盏灯，每一步的版本各要改几行
#   make steps                            每一步量一遍：文件、行数、警告、触发器、单元
#   make size                             灯数取 1、2、4、8、16，综合出来各有多大
#   make sweep                            灯数从 1 到 16 挑几种，每种都跑一遍；EXEC= 换一份 cmd_exec
#   make peek STEP=1                      一个偷看内部信号的测试台，换一版设计还能不能用
#   make elab P=N_LAMP=17                 只展开，看不合法的参数拦不拦得住
#   make sim-ticker DUT=param/ticker.sv   参数不写类型会怎样
#   make order-macro | order-package      同样几份文件，换个次序
#   make warn                             18 种常见的 lint 警告，逐个触发一遍
#   make -C panel ci                      工程模板自己的整套检查
#   make bugs                             故意写错的版本都要被抓住
OWN_CHECK = 1
EX = review regmap timer delay refactor
include ../common.mk

STEP  ?= 4
PARTS := ../fsm/uart_tx.sv ../fsmd/uart_rx.sv ../stream/fifo.sv
R     := panel/rtl
BENCH := panel/tb/tb_panel.sv
EXEC  ?= $(R)/cmd_exec.sv

# 每一步要哪些文件。包写在最前面：用到它的模块要排在它后面
FILES0  = step0/panel.sv
FILES1  = step1/panel_pkg.sv step1/panel.sv
FILES2  = step2/panel_pkg.sv step2/panel.sv
FILES3  = $(R)/panel_pkg.sv $(R)/tick_gen.sv $(R)/lamp.sv step3/panel.sv
FILES4  = $(R)/panel_pkg.sv $(R)/tick_gen.sv $(R)/lamp.sv $(R)/cmd_rx.sv $(EXEC) $(R)/panel.sv
FILESif = $(R)/panel_pkg.sv $(R)/tick_gen.sv $(R)/lamp.sv iface/stream_if.sv iface/cmd_rx.sv iface/cmd_exec.sv iface/panel.sv

# DUT= 换掉的是这一步的顶层，其余文件不变
ALL_       = $(FILES$(STEP))
DEPS_panel = $(filter %_pkg.sv,$(ALL_)) $(PARTS) $(filter-out %_pkg.sv %/panel.sv,$(ALL_))
sim-panel vsim-panel lint-panel synth-panel fmax-panel gate-panel size elab peek: DUT = $(filter %/panel.sv,$(ALL_))
IVFLAGS += $(if $(filter 0 1 2,$(STEP)),-DFIXED_N) $(if $(N),-P tb_panel.N=$(N))

.PHONY: files same cost steps size sweep peek gate-panel warn bugs review-lint

files:
	@echo $(ALL_)

# 测试台住在 panel/tb/ 里，不在这个目录，所以单独写一条
sim-panel: | $(B)
	$(call iv,$(IVFLAGS) -s tb_panel -o $(B)/tb_panel.vvp $(DEPS_panel) $(DUT) $(BENCH))
	$(call vv,$(B)/tb_panel.vvp $(PLUS))

vsim-panel: | $(B)
	$(VERILATOR) --binary --timing --assert -Wno-fatal -Wno-DECLFILENAME --top-module tb_panel -Mdir $(B)/v_panel -o sim $(if $(filter 0 1 2,$(STEP)),-DFIXED_N) $(if $(N),-GN=$(N)) $(DEPS_panel) $(DUT) $(BENCH) > $(B)/v_panel.log 2>&1 || (cat $(B)/v_panel.log; false)
	$(B)/v_panel/sim $(PLUS)

# 只展开，不运行：看顶层的检查拦不拦得住不合法的参数，例如 P=N_LAMP=17
elab: | $(B)
	$(call iv,-g2012 -s panel $(addprefix -P panel.,$(P)) -o $(B)/elab.vvp $(DEPS_panel) $(DUT))
	@echo "PASS  展开通过：$(or $(P),默认参数)"

# panel/lint/waive.vlt 里写着一条放行，理由也写在那里
lint-panel: | $(B)
	$(VERILATOR) $(VLFLAGS) --top-module panel $(if $(N),-GN_LAMP=$(N)) panel/lint/waive.vlt $(DEPS_panel) $(DUT)

same: | $(B)
	@$(MAKE) -s sim-panel STEP=0 DUT=step0/panel.sv PLUS="+trace=$(B)/trace_0.txt" > $(B)/same_0.log || (cat $(B)/same_0.log; false)
	@$(MAKE) -s sim-panel STEP=$(STEP) PLUS="+trace=$(B)/trace_$(STEP).txt" > $(B)/same_$(STEP).log || (cat $(B)/same_$(STEP).log; false)
	@$(PY) same.py $(B)/trace_0.txt $(B)/trace_$(STEP).txt

cost:
	@$(PY) steps.py cost
steps: | $(B)
	@$(PY) steps.py

size: | $(B)
	@for n in $(or $(N),1 2 4 8 16); do \
	  $(YOSYS) -q -p "read_verilog -sv $(DEPS_panel) $(DUT); chparam -set N_LAMP $$n panel; synth -top panel -flatten; tee -q -o $(B)/size.stat stat" || exit 1; \
	  awk -v n=$$n '/ cells$$/ {c=$$1} /DFF/ {f+=$$1} END {print "N_LAMP = " n "：" c " 个单元，其中 " f " 个触发器"}' $(B)/size.stat; done

sweep: | $(B)
	@set -o pipefail; for n in 1 2 3 4 6 16; do $(MAKE) -s sim-panel N=$$n | grep -vE 'VCD info|finish called' || exit 1; done

peek: | $(B)
	$(call iv,$(IVFLAGS) -s tb_peek -o $(B)/peek.vvp $(DEPS_panel) $(DUT) tb_peek.sv)
	$(call vv,$(B)/peek.vvp)

# 综合成网表，再接回同一个测试台。时钟、波特率换成测试台用的那一组
READER ?= yosys
CLKS    = CLK_HZ 1000000|BAUD 125000|TICK_HZ 20000
ifeq ($(READER),slang)
READ_ = read_slang --top panel $(patsubst %,-G %,$(subst |, ,$(subst $(space),=,$(CLKS)))) $(DEPS_panel) $(DUT)
else
READ_ = read_verilog -sv $(DEPS_panel) $(DUT); chparam -set CLK_HZ 1000000 -set BAUD 125000 -set TICK_HZ 20000 panel
endif
gate-panel: | $(B)
	@$(YOSYS) -q -p "$(READ_); synth -top panel -flatten; rename -top panel; tee -q -o $(B)/gate.stat stat; write_verilog -noattr $(B)/panel_net.v" > $(B)/gate.log 2>&1 || (cat $(B)/gate.log; false)
	@grep -v "implicitly declared" $(B)/gate.log | head -$(or $(WARN),6); true
	@awk '/ cells$$/ {c=$$1} /DFF/ {f+=$$1} END {print "网表：" c " 个单元，其中 " f " 个触发器"}' $(B)/gate.stat
	$(call iv,-g2012 -DNETLIST -s tb_panel -o $(B)/tb_gate.vvp $(B)/panel_net.v $(BENCH))
	$(call vv,$(B)/tb_gate.vvp $(PLUS))

sim-ticker: | $(B)
	$(call iv,$(IVFLAGS) -s tb_ticker -o $(B)/tb_ticker.vvp $(or $(DUT),param/ticker_int.sv) param/tb_ticker.sv)
	$(call vv,$(B)/tb_ticker.vvp)

clog2: | $(B)
	@$(IVERILOG) -g2012 -s clog2 -o $(B)/clog2.vvp param/clog2.sv
	@$(VVP) -n $(B)/clog2.vvp | grep -v finish

DEPS_lamp      = $(R)/panel_pkg.sv
DEPS_iface_dir = iface/stream_if.sv
DEPS_two_views = $(R)/panel_pkg.sv

order-%: | $(B)
	@$(PY) order.py $*

warn:
	@$(PY) warn.py

# ── 练习 ──
ex-review:
	@$(PY) review.py $(EXDIR)/review.txt

# 练习 review 的那份代码交给 lint：原样查一遍，再删掉里面的 lint_off 查一遍
review-lint: | $(B)
	@grep -v lint_off ex/review.sv > $(B)/review_nowaive.sv
	@echo "原样："; $(VERILATOR) $(VLFLAGS) --top-module fan_ctrl ex/review.sv 2>&1 | grep -oE "^%Warning-[A-Z]+: .*"; true
	@echo "删掉 lint_off 之后："; $(VERILATOR) $(VLFLAGS) --top-module fan_ctrl $(B)/review_nowaive.sv 2>&1 | grep -oE "^%Warning-[A-Z]+: .*"; true

# 三道关：行为、N 不合法要拒绝、计数器的位数不许浪费
ex-timer: | $(B)
	$(call iv,$(IVFLAGS) -s tb_timer -o $(B)/ex_timer.vvp $(EXDIR)/timer.sv ex/tb_timer.sv)
	$(call vv,$(B)/ex_timer.vvp)
	@if $(IVERILOG) -g2012 -s timer -P timer.N=0 -o $(B)/ex_timer0.vvp $(EXDIR)/timer.sv > $(B)/ex_timer0.log 2>&1; \
	 then echo "FAIL  timer：N = 0 也照样编译过去了，应当在展开时报错"; exit 1; else echo "PASS  timer：N = 0 被拒绝"; fi
	@$(YOSYS) -q -p "read_verilog -sv $(EXDIR)/timer.sv; chparam -set N 1000 timer; synth -top timer; tee -q -o $(B)/ex_timer.stat stat"
	@awk '/DFF/ {n += $$1} END {if (n > 12) {print "FAIL  timer：N = 1000 用了 " n " 个触发器，12 个就够"; exit 1} print "PASS  timer：N = 1000 用了 " n " 个触发器"}' $(B)/ex_timer.stat

ex-refactor: | $(B)
	@echo "第一关：N_CH = 4，和老版本逐个周期比"
	$(call iv,$(IVFLAGS) -s tb_refactor -o $(B)/ex_refactor.vvp ref/guard_old.sv $(EXDIR)/refactor.sv ex/tb_refactor.sv)
	$(call vv,$(B)/ex_refactor.vvp)
	@echo "第二关：lint 一条警告也没有，也没有关掉哪一种"
	@if grep -n "lint_off" $(EXDIR)/refactor.sv; then echo "FAIL  refactor：不许用 lint_off"; exit 1; fi
	@$(VERILATOR) $(VLFLAGS) --top-module guard $(EXDIR)/refactor.sv > $(B)/ex_refactor.lint 2>&1 || { \
	 grep -E "^%(Warning|Error)-" $(B)/ex_refactor.lint | head -5; echo "FAIL  refactor：还有 $$(grep -cE '^%(Warning|Error)-' $(B)/ex_refactor.lint) 条警告"; exit 1; }
	@echo "PASS  refactor：没有警告"
	@echo "第三关：N_CH = 8，和两份老版本拼起来的八路比"
	$(call iv,$(IVFLAGS) -DWIDE -P tb_refactor.N=8 -s tb_refactor -o $(B)/ex_refactor8.vvp ref/guard_old.sv $(EXDIR)/refactor.sv ex/tb_refactor.sv)
	$(call vv,$(B)/ex_refactor8.vvp)

# ── 整个目录的检查 ──
# caught 说明,命令,日志里应当出现的字：命令必须失败，而且是因为这句话
define caught
	@if $(MAKE) -s $(2) > $(B)/caught.log 2>&1 || ! grep -q "$(3)" $(B)/caught.log; then tail -20 $(B)/caught.log; echo "FAIL  没有抓住：$(1)"; exit 1; else echo "PASS  抓住了：$(1)"; fi
endef
bugs: | $(B)
	$(call caught,第五盏灯粘贴之后忘了改,sim-panel STEP=0 N=6 DUT=bugs/panel6_paste.sv,FAIL  panel)
	$(call caught,灯号的比较写成 4 位,sweep EXEC=bugs/cmd_exec_cast.sv,FAIL  panel)
	$(call caught,Yosys 读错结构体的数组,gate-panel DUT=alt/panel_cfgarray.sv,FAIL  panel)
	$(call caught,没有写类型的参数收到了小数,sim-ticker DUT=param/ticker.sv,FAIL  ticker)
	$(call caught,十七盏灯,sim-panel N=17,N_LAMP must be 1 to 16)
	$(call caught,偷看内部的测试台换一版设计就用不了,peek STEP=1,Unable to bind)

.PHONY: refactored
refactored: | $(B)
	@for s in 1 2 3 4 if; do $(MAKE) -s same STEP=$$s 2> /dev/null || exit 1; $(MAKE) -s lint-panel STEP=$$s || exit 1; done

check: refactored sweep gate-panel sim-ticker bugs warn order-package solutions
	@$(MAKE) -s peek STEP=0
	@$(MAKE) -s -C panel ci
	@echo "CHECK PASS：$(notdir $(CURDIR))"
