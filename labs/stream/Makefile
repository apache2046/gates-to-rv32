# 握手、FIFO 与仲裁。sim- / lint- / synth- / ex- 等目标的含义见 ../common.mk 开头，这个目录另外有：
#   make level BURST=64 TAKE=3 EVERY=4    连着来 64 个、下游每 4 个周期收 3 个，FIFO 里最多积多少
#   make through-NAME                     哪个输入能不经过寄存器直通到哪个输出
#   make seeds-NAME                       放进 iCE40 HX8K，换 5 个种子布局，取中间的频率；参数写进 P=，例如 P="-set N 32"
#   make ice40-NAME                       综合到 iCE40，数一数用了多少查找表、触发器、块 RAM
#   make formal-fifo  formal-skid         用 SymbiYosys 证明，同一组断言还要抓住一个写错的版本；结果在 build/ 里
#   make bugs                             bugs/ 里每个写错的版本都要被测试台抓住
# 编译时带着 -y . -Y .sv：缺哪个模块，就到当前目录里找同名的 .sv，所以命令里不用把测试台的零件一个个列出来。
DESIGNS = halfbuf hsreg skid regslice fifo fifo_cnt fifo_bram fifo_std kioskq chain fork2 join2 sumfirst
DEMOS   = pair stall width arb credit credits
EX      = evens wrap afull depth pktmerge pktfifo
IVFLAGS = -g2012 -Wall -Wno-timescale -y . -Y .sv
VLSIM   = -y .
include ../common.mk
VLFLAGS += -y . -Wno-PINCONNECTEMPTY

DEPS_chain       = hsreg.sv regslice.sv
DEPS_chain_top   = hsreg.sv regslice.sv chain.sv
DEPS_stall       = pair.sv
DEPS_sumfirst    = fork2.sv fifo_cnt.sv widen.sv
DEPS_kioskq      = fifo.sv $(addprefix ../fsm/,vending.sv say.sv uart_tx.sv)
DEPS_credit_rx   = fifo_cnt.sv
DEPS_credit_link = credit_tx.sv credit_rx.sv fifo_cnt.sv

# 有几个测试台不和设计同名：DUT 是其中可以换成错误版本的那一份
sim-width   vsim-width   : DUT = widen.sv
sim-arb     vsim-arb     : DUT = arb_rr.sv
sim-credit  vsim-credit  : DUT = credit_tx.sv
sim-credits vsim-credits : DUT = credit_tx.sv
sim-stall   vsim-stall   : DUT = regslice.sv
sim-kioskq  vsim-kioskq  : DEPS_kioskq += ../fsm/kiosk.sv

.PHONY: level
level: | $(B)
	@$(IVERILOG) $(IVFLAGS) -s tb_level -o $(B)/tb_level.vvp tb_level.sv
	@$(VVP) -n $(B)/tb_level.vvp +burst=$(or $(BURST),64) +r=$(or $(TAKE),3) +p=$(or $(EVERY),4) $(PLUS)

through-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); $(if $(P),chparam $(P) $*; )synth -top $* -flatten; write_json $(B)/$*_thru.json"
	@$(PY) through.py $(B)/$*_thru.json $*

seeds-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); $(if $(P),chparam $(P) $*; )synth_ice40 -top $* -json $(B)/$*_seeds.json"
	@$(PY) seeds.py $(B)/$*_seeds.json "$*$(if $(P), · $(P))" $(or $(SEEDS),5)

ice40-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(DEPS_$*) $(src); $(if $(P),chparam $(P) $*; )synth_ice40 -top $*; tee -q -o $(B)/$*_ice40.stat stat"
	@$(PY) ../mem/res.py $(B)/$*_ice40.stat "$* · iCE40$(if $(P), · $(P))"

# 证明的工作目录放进 build/，不留在源文件旁边
formal-fifo formal-skid: formal-%: | $(B)
	$(SBY) -f --prefix $(B)/fv_$* $*.sby

# 错误版本，写成“测试台:文件名”。测试台必须报错，而且是自己查出来的错，不是编译不过
BUGS = pair:pair_drop pair:pair_dup pair:pair_wait hsreg:hsreg_always skid:skid_order regslice:regslice_lost fifo:fifo_lap fifo:fifo_push \
       fifo_cnt:fifo_cnt_both fifo_bram:fifo_bram_stale kioskq:kioskq_nowait width:widen_early width:narrow_drop fork2:fork2_dup join2:join2_half arb:arb_nolock credit:credit_leak
.PHONY: bugs
bugs: | $(B)
	@for p in $(BUGS); do t=$${p%%:*}; f=$${p##*:}; \
	  if $(MAKE) -s sim-$$t DUT=bugs/$$f.sv > $(B)/bug_$$f.log 2>&1 || ! grep -q "FATAL" $(B)/bug_$$f.log; \
	  then cat $(B)/bug_$$f.log; echo "FAIL  tb_$$t 没有抓住 bugs/$$f.sv"; exit 1; \
	  else echo "PASS  tb_$$t 抓住了 bugs/$$f.sv"; fi; done

check: $(addprefix lint-,widen narrow arb_fixed arb_rr credit_tx credit_rx credit_link chain_top) bugs formal-fifo formal-skid
