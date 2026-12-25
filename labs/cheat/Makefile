# 附录《SystemVerilog 可综合写法速查》和《测试台、断言与形式验证写法速查》的全部例子
#
#   make check           下面两样都做
#
# 可综合写法（rtl/ 每个文件一个例子）
#   make check-rtl       三件工具各过一遍：lint 没有警告、都能综合、测试台全部 PASS
#   make bugs            把某一份换成 bugs/ 里写错的，测试台必须抓得住
#   make made M=skid     Yosys 把它认成了什么元件；加 FPGA=1 再看 iCE40、ECP5 各用多少资源（M= 不写就是全部）
#   make price           一行代码值多少：各种运算的 LUT 数和延迟
#   make prove-ks        证明前缀加法器和直接写 + 完全相同
#   make field BIT="12 9 0"   结构体综合成一根向量之后，这几位原来是哪个字段
# 错误写法（bad/ 是错的，fixed/ 是改好的）
#   make say-hold        三件工具对 bad/hold.sv 各说什么（hold drive avg alarm swap count sens typo halfrst ramrst gclk）
#   make fixed           改好的那些：三件工具都没有意见
#   make wrong           同样的输入，错的和对的各得到什么
#   make nosyn           延时、$urandom、while、real……放进设计里，Yosys 收不收
# 语言本身（lang/）
#   make lang-ops        各种运算符逐个算给你看；还有 lang-braces、lang-arrays、lang-types、lang-tricks
#   make lang-types SIM=verilator    换成 Verilator 再跑一遍：它只有 0 和 1 两种取值
#   make always          漏了一条路：always_comb、always @*、always_latch 各得到什么待遇
#   make vhdl            同一个计数器用 VHDL 和 SystemVerilog 各写一份，证明是同一个电路
# 给网页画波形：make wave-ram、wave-skid、wave-rst，写到 build/*.vcd
#
# 测试台、断言、形式验证（verif/、formal/）
#   make check-verif     每个例子在该能跑的仿真器上都通过，有错的电路都抓得住，该证明的都证明了
#   make bench           测试台骨架；换上写错的：make bench DUT=bugs/counter_wrap_ignores_en.sv；换仿真器：make vbench
#   make score M=skid    带 scoreboard 的测试台，M 可以是 hs_reg、skid、fifo；加 DUT= 换上写错的
#   make rules           把断言 bind 进 fifo；同样可以加 DUT=
#   make show-print      打印格式逐个试；还有 show-when、show-wait、show-fork、show-queue、show-assoc（只有 Verilator）
#   make files           读写文件；make args 从命令行传东西进去；make timeout 等一件事，等太久就放弃
#   make codecov         代码覆盖率：哪一行没跑到；make covflag 编译时加不加 --coverage-user 差在哪
#   make recipes         断言菜谱：两种写法逐个周期对账
#   make prove           证明三种握手零件和仲裁器；make tricks 归纳的几种手法
#   make class           class 测试台；make py 用 Python 写的测试台（也可以加 DUT=）
OWN_CHECK = 1
include ../common.mk

WRONG = avg alarm swap sens hold typo gclk halfrst

.PHONY: lint synth sim used bugs made price prove-ks field fixed wrong nosyn always vhdl wave-ram wave-skid wave-rst
.PHONY: check-rtl check-verif bench vbench score rules files args timeout codecov covflag anyconst check-tools recipes prove tricks class py
check: check-rtl check-verif check-tools
	@echo "CHECK PASS：cheat"

check-rtl: | $(B)
	@$(PY) run.py lint
	@$(PY) run.py synth
	@$(PY) run.py used
	@$(PY) run.py sim
	@$(PY) say.py --fixed
	@set -o pipefail; $(PY) say.py --nosyn | tail -1
	@echo "CHECK PASS：可综合写法"

check-verif: | $(B)
	@$(PY) verif.py where --brief
	@$(PY) verif.py caught --brief
	@$(PY) verif.py weak --brief
	@set -o pipefail; $(PY) verif.py covflag | tail -1
	@$(PY) recipes.py
	@$(PY) prove.py stream --brief
	@$(PY) prove.py arb --brief
	@$(PY) prove.py tricks --brief
	@$(MAKE) -s py
	@if $(MAKE) -s py DUT=bugs/skid_forgets_spare.sv > $(B)/py_bad.log 2>&1; then echo "FAIL  cocotb 没有抓住有错的 skid"; exit 1; else echo "PASS  cocotb 抓住了有错的 skid"; fi
	@echo "CHECK PASS：验证写法"

lint synth sim used bugs: | $(B)
	@$(PY) run.py $@ $(FILE)

made:
	@$(PY) made.py $(if $(FPGA),--fpga) $(if $(FILE),--file $(FILE)) $(M)

lang-%: | $(B)
ifeq ($(SIM),verilator)
	@$(VERILATOR) --binary --quiet -Wno-fatal -Wno-lint -I. --top-module lang_$* -Mdir $(B)/v_lang_$* -o sim lang/$*.sv > $(B)/v_lang_$*.log 2>&1 || (cat $(B)/v_lang_$*.log; false)
	@set -o pipefail; $(B)/v_lang_$*/sim | grep -v "^- "
else
	@$(IVERILOG) -g2012 -I. -s lang_$* -o $(B)/lang_$*.vvp lang/$*.sv
	@$(VVP) -n $(B)/lang_$*.vvp
endif

vhdl: | $(B)
	@rm -rf $(B)/vhdl; mkdir -p $(B)/vhdl
	ghdl -a --std=08 --workdir=$(B)/vhdl lang/counter4.vhd
	ghdl --synth --std=08 --workdir=$(B)/vhdl --out=verilog counter4 > $(B)/vhdl/counter4_vhdl.v
	$(YOSYS) -s lang/vhdl_eq.ys > $(B)/vhdl/eq.log
	@grep "proven" $(B)/vhdl/eq.log

RAMS = rtl/ram_rf.sv rtl/ram_wf.sv rtl/ram_nc.sv
wave-ram wave-skid wave-rst: | $(B)
	@$(IVERILOG) -g2012 -s $(subst -,_,$@) -o $(B)/$@.vvp $(RAMS) rtl/skid.sv rtl/rst_sync.sv tb/$(subst -,_,$@).sv
	@$(VVP) -n $(B)/$@.vvp | grep -v "finish called" || true
	@echo "波形写到了 $(B)/$(subst -,_,$@).vcd"

price: | $(B)
	@$(PY) price.py $(OP)

# 对全部输入都成立才算证明：求解器找不到任何一组让 ok 等于 0 的 a、b、cin
W ?= 32
KS ?= rtl/add_ks.sv
prove-ks:
	@$(YOSYS) -p "read_verilog -sv $(KS) formal/ks_miter.sv; chparam -set W $(W) ks_miter; hierarchy -top ks_miter; proc; flatten; techmap; opt; sat -verify -prove ok 1 -show-inputs" > $(B)/ks.log; rc=$$?; \
	grep -E "^Solving problem|proof finished|^  \\\\(a|b|cin) " $(B)/ks.log; exit $$rc

field:
	@$(PY) $(ROOT)/tools/svstruct.py rtl/pkt_pkg.sv rtl/pkt_stage.sv -- $(foreach b,$(BIT),"q[$(b)]")

say-%:
	@$(PY) say.py $*

fixed nosyn always:
	@$(PY) say.py --$@

wrong: | $(B)
	@$(IVERILOG) -g2012 -s tb_bad -o $(B)/tb_bad.vvp rtl/mux2.sv $(WRONG:%=bad/%.sv) $(WRONG:%=fixed/%.sv) tb/tb_bad.sv
	@set -o pipefail; $(VVP) -n $(B)/tb_bad.vvp | grep "|"

# ───────────────────────── 测试台、断言、形式验证 ─────────────────────────
VBIN = $(VERILATOR) --binary --timing --assert --quiet -Wno-fatal -Wno-lint -Wno-style -Wno-TIMESCALEMOD -CFLAGS -O0

bench: | $(B)
	$(call iv,-g2012 -s tb_counter -o $(B)/bench.vvp $(or $(DUT),rtl/counter.sv) verif/tb_counter.sv)
	$(call vv,$(B)/bench.vvp $(PLUS))

vbench: | $(B)
	verilator --binary --timing --assert -Wno-fatal --quiet --top-module tb_counter -Mdir $(B)/vbench -o sim $(or $(DUT),rtl/counter.sv) verif/tb_counter.sv 2> $(B)/vbench.log
	$(B)/vbench/sim $(PLUS)

M ?= fifo
score: | $(B)
	$(call iv,-g2012 -DDUT=$(M) -s tb_score -o $(B)/score.vvp $(or $(DUT),rtl/$(M).sv) verif/tb_score.sv)
	$(call vv,$(B)/score.vvp $(PLUS))

rules: | $(B)
	@$(VBIN) --coverage-user --top-module tb_score -Mdir $(B)/rules -o sim $(or $(DUT),rtl/fifo.sv) verif/fifo_rules.sv verif/tb_score.sv
	$(B)/rules/sim +verilator+coverage+file+$(B)/rules.dat

show-%: | $(B)
ifeq ($(SIM),verilator)
	@$(VBIN) -I. --top-module show_$* -Mdir $(B)/v_show_$* -o sim verif/show/$*.sv
	@set -o pipefail; $(B)/v_show_$*/sim | grep -v "^- "
else
	@$(IVERILOG) -g2012 -I. -s show_$* -o $(B)/show_$*.vvp verif/show/$*.sv
	@$(VVP) -n $(B)/show_$*.vvp
endif

show-assoc: | $(B)
	@$(VBIN) -I. --top-module show_assoc -Mdir $(B)/v_show_assoc -o sim verif/show/assoc.sv
	@set -o pipefail; $(B)/v_show_assoc/sim | grep -v "^- "

files timeout: | $(B)
ifeq ($(SIM),verilator)
	@$(VBIN) --top-module $@ -Mdir $(B)/v_$@ -o sim verif/$@.sv 2> $(B)/v_$@.log || (cat $(B)/v_$@.log; false)
	@set -o pipefail; $(B)/v_$@/sim | grep -v "^- "
else
	$(call iv,-g2012 -s $@ -o $(B)/$@.vvp verif/$@.sv)
	$(call vv,$(B)/$@.vvp)
endif

args: | $(B)
	$(call iv,-g2012 -s args -Pargs.WIDTH=16 -DDEBUG -o $(B)/args.vvp verif/args.sv)
	$(call vv,$(B)/args.vvp +n=20 +addr=8000_0010 +prog=b.hex +quick)

codecov: | $(B)
	@$(VBIN) --coverage --top-module tb_score -Mdir $(B)/codecov -o sim $(or $(DUT),rtl/fifo.sv) verif/tb_score.sv
	@$(B)/codecov/sim +verilator+coverage+file+$(B)/codecov.dat > $(B)/codecov.log
	verilator_coverage --annotate $(B)/annotated --annotate-all $(B)/codecov.dat

covflag:
	@$(PY) verif.py covflag

# 工具那一页：命令、典型的报错、坑、断言的改写、保留字。没有装的工具跳过
check-tools: | $(B)
	@$(PY) cmds.py
	@$(PY) msgs.py
	@$(PY) traps.py
	@$(PY) rewrites.py
	@set -o pipefail; $(PY) keywords.py | tail -1
	@echo "CHECK PASS：工具的命令和坑"

# 同一份代码用两种前端读：read_verilog 认得 (* anyconst *)，read_slang 不认，也不说
anyconst: | $(B)
	@for t in verilog slang; do sby -f --prefix $(B)/anyconst formal/anyconst.sby $$t > $(B)/anyconst_$$t.log 2>&1; \
	echo "$${t}：$$(grep -oE 'DONE .(PASS|FAIL|ERROR|UNKNOWN)' $(B)/anyconst_$$t.log | cut -c7-)  $$(grep -oE 'anyconst.sv:[0-9]+' $(B)/anyconst_$$t.log | sort -u | tr '\n' ' ')"; done

recipes:
	@$(PY) recipes.py

prove:
	@$(PY) prove.py stream
	@$(PY) prove.py arb

tricks:
	@$(PY) prove.py tricks

class: | $(B)
	@$(VBIN) --coverage-user --top-module tb_class -Mdir $(B)/class -o sim $(or $(DUT),rtl/fifo.sv) verif/tb_class.sv
	$(B)/class/sim +verilator+quiet +verilator+coverage+file+$(B)/class.dat

py: | $(B)
	tabbypy3 -B verif/py/run.py $(or $(DUT),rtl/fifo.sv) $(SIM)
