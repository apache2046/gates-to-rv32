# 第 6 章 · 状态机
DESIGNS      = seq101 uart_tx mulseq
EXERCISES    = seq101m uart_rx divseq
DEPS_uart_rx = uart_tx.sv
include ../common.mk

# seq101 的状态转移表（网页里状态机小部件的数据来源）
seqtable: | $(B)
	$(IVERILOG) $(IVFLAGS) -s tb_seqtable -o $(B)/tb_seqtable.vvp seq101.sv tb_seqtable.sv
	$(VVP) -n $(B)/tb_seqtable.vvp

# 看 Yosys 怎样识别状态机并给状态重新编码：make fsm-seq101 [ENC=binary|one-hot]
ENC ?= one-hot
fsm-%: | $(B)
	$(YOSYS) -p "read_verilog -sv $*.sv; hierarchy -top $*; proc; opt -nodffe -nosdff; fsm -encoding $(ENC); opt; synth -nofsm" > $(B)/$*.fsm.log
	@grep -E "Found FSM|Recoding FSM|^  [01]+ -> |[0-9] cells$$|^ +[0-9]+ +.._.*DFF" $(B)/$*.fsm.log
