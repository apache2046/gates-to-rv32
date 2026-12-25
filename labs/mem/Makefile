# 存储器与寄存器堆。sim- / lint- / synth- / ex- 等目标的含义见 ../common.mk 开头，这个目录另外有：
#   make sim-ram          异步读、同步读两个 RAM 加同一组输入        make sim-ram_scan   把一块同步读的 RAM 从头加到尾
#   make sim-bram         写的周期里读出端给什么：写优先、读优先、不变
#   make sim-clear        复位清零的两种办法         make sim-shift   移位寄存器：触发器版和 RAM 版
#   make ice40-NAME       综合到 iCE40，数一数用了多少查找表、触发器、块 RAM；参数写进 P=，例如 P="-set DEPTH 256"
#   make ecp5-NAME        同上，目标换成 ECP5        make gates-NAME   同上，只用通用的门（和 synth- 一样，多了 P=）
#   make path-ram_sum     最高频率，以及最慢的那条路由哪几段组成（P="-set OUTREG 1" 是多一级输出寄存器的那一份）
#   make sim-secded       纠错码：错一位的 39 种、错两位的 741 种，一种不落
#   make formal-secded    同一件事对 2^32 个数据一次证完；同一组断言还要抓住一个写错的版本，结果在 build/ 里
#   make depth-NAME       最长的一条路穿过几级门；编码器叫 secded_enc，解码器叫 secded_dec
#   make bugs             bugs/ 里每个写错的版本都要被测试台抓住
DESIGNS = ram_scan ram_2p ram_tdp ram_sum rom squares regfile rf_ports
DEMOS   = ram bram clear shift secded
EX      = sine ram_be delay rfirst onerw ram_ecc
DEPS_ex_rfirst = macro_wf.sv
DEPS_ex_onerw  = ram_1p.sv
DEPS_ex_ram_ecc = secded.sv
include ../common.mk

# 有几道练习仿真通过之后，还要看综合结果：块 RAM 的块数，触发器的上限
LIMIT_sine   = 1 20
LIMIT_ram_be = 2 40
LIMIT_delay  = 1 40
LIMIT_rfirst = 1 40
LIMIT_onerw  = 1 60
LIMIT_ram_ecc = 3 60
$(addprefix ex-,$(EX)): ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/ex_$*.vvp $(DEPS_ex_$*) $(EXDIR)/$*.sv ex/tb_$*.sv)
	$(call vv,$(B)/ex_$*.vvp $(PLUS))
	@$(PY) judge_res.py $* $(LIMIT_$*) $(DEPS_ex_$*) $(EXDIR)/$*.sv

# 有几个测试台要同时例化两三份设计：DUT 是其中可以换成错误版本的那一份；secded.sv 里写着编码器和解码器两个模块
DEPS_ram_scan = ram_2p.sv
DEPS_ram   = ram_async.sv
DEPS_bram  = bram_rf.sv bram_nc.sv
DEPS_clear = ram_rst.sv
DEPS_shift = shift_ff.sv
sim-ram   vsim-ram   : DUT = ram_sync.sv
sim-bram  vsim-bram  : DUT = bram_wf.sv
sim-clear vsim-clear : DUT = ram_clr.sv
sim-shift vsim-shift : DUT = shift_ram.sv
$(foreach t,lint ice40 gates depth,$(t)-secded_enc $(t)-secded_dec) : DUT = secded.sv

ice40-%: | $(B)
	$(YOSYS) -q -p "read_verilog -sv $(src); $(if $(P),chparam $(P) $*; )synth_ice40 -top $*; tee -q -o $(B)/$*_ice40.stat stat"
	@$(PY) res.py $(B)/$*_ice40.stat "$* · iCE40$(if $(P), · $(P))"

ecp5-%: | $(B)
	$(YOSYS) -q -p "read_verilog -sv $(src); $(if $(P),chparam $(P) $*; )synth_ecp5 -top $*; tee -q -o $(B)/$*_ecp5.stat stat"
	@$(PY) res.py $(B)/$*_ecp5.stat "$* · ECP5$(if $(P), · $(P))"

gates-%: | $(B)
	$(YOSYS) -q -p "read_verilog -sv $(src); $(if $(P),chparam $(P) $*; )synth -top $* -flatten; tee -q -o $(B)/$*_gates.stat stat"
	@$(PY) res.py $(B)/$*_gates.stat "$* · 通用门$(if $(P), · $(P))"

# 布局布线之后，最慢的那条路由哪几段组成
path-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(src); $(if $(P),chparam $(P) $*; )synth_ice40 -top $* -json $(B)/$*.json"
	@nextpnr-ice40 --hx8k --package ct256 --json $(B)/$*.json --pcf-allow-unconstrained --seed $(or $(SEED),1) --quiet --report $(B)/$*_path.json 2> $(B)/$*_path.log
	@$(PY) critpath.py $(B)/$*_path.json "$* · iCE40 HX8K$(if $(P), · $(P))"

# 证明的工作目录放进 build/，不留在源文件旁边
formal-secded: | $(B)
	$(SBY) -f --prefix $(B)/fv_secded secded.sby

# 错误版本，写成“测试台:文件名”。测试台必须报错，而且是自己查出来的错，不是编译不过
BUGS = ram:ram_sync_twice ram_scan:ram_scan_early bram:bram_wf_order ram_2p:ram_2p_old ram_tdp:ram_tdp_copy ram_sum:ram_sum_same rom:rom_name squares:squares_narrow \
       clear:ram_clr_short shift:shift_ram_wrap secded:secded_eager regfile:regfile_x0 regfile:regfile_func rf_ports:rf_ports_prio
.PHONY: bugs
bugs: | $(B)
	@for p in $(BUGS); do t=$${p%%:*}; f=$${p##*:}; \
	  if $(MAKE) -s sim-$$t DUT=bugs/$$f.sv > $(B)/bug_$$f.log 2>&1 || ! grep -q "FATAL" $(B)/bug_$$f.log; \
	  then cat $(B)/bug_$$f.log; echo "FAIL  tb_$$t 没有抓住 bugs/$$f.sv"; exit 1; \
	  else echo "PASS  tb_$$t 抓住了 bugs/$$f.sv"; fi; done
	@if $(MAKE) -s ex-ram_ecc EXDIR=sol/raw > $(B)/bug_ram_ecc.log 2>&1 || ! grep -q "FATAL" $(B)/bug_ram_ecc.log; \
	  then cat $(B)/bug_ram_ecc.log; echo "FAIL  练习 ram_ecc 的测试台没有抓住 sol/raw/ram_ecc.sv"; exit 1; \
	  else echo "PASS  练习 ram_ecc 的测试台抓住了 sol/raw/ram_ecc.sv"; fi

check: $(addprefix lint-,ram_async ram_sync bram_wf bram_rf bram_nc ram_rst ram_clr shift_ff shift_ram secded_enc secded_dec) bugs formal-secded
