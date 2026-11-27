# 第 8 章 · 验证四式：同一个 FIFO，四种查法
#   make test-fifo                    第 7 章的定向测试（深度 4）
#   make test-random                  随机激励 + 参考模型 + 记分板（深度 16）
#   make test-random CHK=1            再挂上断言检查器 fifo_chk.sv
#   make cov-random                   用 Verilator 跑同一个测试台并统计代码覆盖率
#   make fv-bmc | fv-prove | fv-cover 用 SymbiYosys 做形式验证
#   make fv-lap | fv-full32 | ...     对 bugs/ 里的错误版本做有界检查
# 任何一个 test-/cov- 目标都可以加 DUT=bugs/fifo_xxx.sv 换被测电路，加 PLUS="+seed=3 +n=5000" 改旋钮。
OWN_CHECK = 1
include ../common.mk

FIFO = $(if $(DUT),$(DUT),fifo.sv)
CHKFLAGS = $(if $(CHK),-DCHECKER,)

test-%: | $(B)
	$(IVERILOG) $(IVFLAGS) $(CHKFLAGS) -s tb_$* -o $(B)/tb_$*.vvp $(FIFO) fifo_chk.sv tb_$*.sv
	$(VVP) -n $(B)/tb_$*.vvp $(PLUS)

# 同一个测试台改用 Verilator 仿真；加 SVA=1 打开 fifo_chk.sv 里的并发断言
vtest-%: | $(B)
	$(VERILATOR) --binary --timing --assert -Wno-fatal -Wno-DECLFILENAME $(CHKFLAGS) $(if $(SVA),-DSVA,) --top-module tb_$* -Mdir $(B)/v_$* -o sim $(FIFO) fifo_chk.sv tb_$*.sv > $(B)/v_$*.log 2>&1 || (cat $(B)/v_$*.log; false)
	$(B)/v_$*/sim $(PLUS)

lint:
	$(VERILATOR) $(VLFLAGS) --top-module fifo $(FIFO)
	$(VERILATOR) $(VLFLAGS) --top-module fifo_chk fifo_chk.sv

# 代码覆盖率：Verilator 在每一行、每一位上埋计数器，仿真结束时写出 coverage.dat
cov-%: | $(B)
	$(VERILATOR) --binary --timing --assert --coverage -Wno-fatal -Wno-DECLFILENAME $(CHKFLAGS) --top-module tb_$* -Mdir $(B)/c_$* -o sim cov.vlt $(FIFO) fifo_chk.sv tb_$*.sv > $(B)/c_$*.log 2>&1 || (cat $(B)/c_$*.log; false)
	$(B)/c_$*/sim +verilator+coverage+file+$(B)/$*.cov $(PLUS) > $(B)/c_$*.out
	@grep -E "PASS|FAIL|FATAL" $(B)/c_$*.out
	verilator_coverage --annotate $(B)/annot_$* --annotate-min 1 $(B)/$*.cov

fv-%:
	$(SBY) -f -d $(B)/fv_$* fifo.sby $*

# 练习 8.2：make seq-todo（待完成）| seq-answer（参考答案）| seq-shallow（答案，但归纳深度只有 2）
seq-%:
	$(SBY) -f -d $(B)/seq_$* seq101.sby $*

# ── 并发断言（SVA）：hs_props.sv，用 Verilator 仿真。make sva [PLUS=+bad=hold | +bad=data] ──
sva: | $(B)
	@$(VERILATOR) --binary --timing --assert --coverage-user -Wno-fatal -Wno-DECLFILENAME --top-module tb_sva -Mdir $(B)/v_sva -o sim hs_props.sv tb_sva.sv > $(B)/v_sva.log 2>&1 || (cat $(B)/v_sva.log; false)
	@$(B)/v_sva/sim $(PLUS)

# ── 同一个测试台仿真两遍：RTL（make rtl-NAME），和 Yosys 综合出来的门级网表（make gate-NAME）。设计在 bugs/NAME.sv ──
rtl-%: | $(B)
	@$(IVERILOG) $(IVFLAGS) -s tb_$* -o $(B)/tb_$*_rtl.vvp bugs/$*.sv tb_$*.sv
	@$(VVP) -n $(B)/tb_$*_rtl.vvp
gate-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv bugs/$*.sv; synth -top $*; write_verilog -noattr $(B)/$*_gate.v" > $(B)/$*_gate.log 2>&1 || (cat $(B)/$*_gate.log; false)
	@$(IVERILOG) -g2012 -s tb_$* -o $(B)/tb_$*_gate.vvp $(B)/$*_gate.v tb_$*.sv
	@$(VVP) -n $(B)/tb_$*_gate.vvp

# ── 小项目：串口回显（接收器 → FIFO → 发送器）──
#   make sim-echo [CHK=1]    整个系统的测试；CHK=1 把 fifo_chk 挂到里面的 FIFO 上
#   make lint-echo | synth-echo | fmax-echo
DEPS_echo = ../c06_fsm/solutions/uart_rx.sv ../c06_fsm/uart_tx.sv fifo.sv
sim-echo: | $(B)
	$(IVERILOG) $(IVFLAGS) $(CHKFLAGS) -s tb_echo -o $(B)/tb_echo.vvp $(DEPS_echo) $(if $(CHK),fifo_chk.sv,) echo.sv tb_echo.sv
	$(VVP) -n $(B)/tb_echo.vvp $(PLUS)

check: test-fifo test-random lint sim-echo lint-echo
	@echo "CHECK PASS：fifo（定向 + 随机）、echo"
