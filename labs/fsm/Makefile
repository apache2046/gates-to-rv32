# 状态机。目标的含义见 ../common.mk 开头，这里另外有：
#   make table-seq101    打印序列检测器的完整状态转移表（table-vending 是售货机的）
#   make fsm-NAME        看 Yosys 认出了什么状态机、给状态编了什么码（ENC=one-hot、binary 或 none 可以指定）
#   make encodings       随机生成大大小小的状态机，三种编码各量一遍（十秒左右）
#   make same-vending    证明三种写法的售货机输出永远一样（LATE=1 换上一份错的，应当找到反例）
#   make upset-vending   把售货机状态寄存器里的一位翻转，看它回不回得来（GATE=1 改用综合后的网表，ENC= 同上）
#   make hard-uart_tx    七种分频、每个周期都核对的那个测试台（PLUS="+n=5000 +seed=7" 可以加量、换种子）
#   make mutate-uart_tx  把 uart_tx.sv 改坏十几次，看两个测试台各抓得住几处
#   make sim-kiosk SAY=bugs/say_deaf.sv   换一份“说话”的模块
DESIGNS = seq101 vending rise3 uart_tx kiosk
EX      = mealy101 refund traffic det1011 uart_tx_par i2c_wr
DEPS_kiosk = vending.sv $(or $(SAY),say.sv) uart_tx.sv
include ../common.mk

table-seq101: | $(B)
	$(call iv,$(IVFLAGS) -s tb_seqtable -o $(B)/tb_seqtable.vvp seq101.sv tb_seqtable.sv)
	$(call vv,$(B)/tb_seqtable.vvp)

table-vending: | $(B)
	$(call iv,$(IVFLAGS) -s tb_vendtable -o $(B)/tb_vendtable.vvp $(or $(DUT),vending.sv) tb_vendtable.sv)
	$(call vv,$(B)/tb_vendtable.vvp)

fsm-%: | $(B)
	@$(PY) fsmview.py $(src) $* $(ENC)

encodings: | $(B)
	@$(PY) encodings.py

same-vending: | $(B)
	$(SBY) -f -d $(B)/same_vending same_vending.sby $(if $(LATE),late,good)

# 综合成门再写回 Verilog，得到的网表可以和源代码用同一个测试台仿真
$(B)/vending_gate.v: vending.sv FORCE | $(B)
	$(YOSYS) -q -p 'read_verilog -sv vending.sv; $(if $(ENC),setattr -set fsm_encoding "$(ENC)" w:state;) synth -top vending -flatten; write_verilog -noattr $@'
FORCE:

upset-vending: $(if $(GATE),$(B)/vending_gate.v) | $(B)
	$(call iv,$(IVFLAGS) -s tb_upset -o $(B)/tb_upset.vvp $(if $(GATE),$(B)/vending_gate.v,$(or $(DUT),vending.sv)) tb_upset.sv)
	$(call vv,$(B)/tb_upset.vvp)

hard-uart_tx: | $(B)
	$(call iv,$(IVFLAGS) -s tb_uart_hard -o $(B)/tb_uart_hard.vvp $(or $(DUT),uart_tx.sv) tb_uart_hard.sv)
	$(call vv,$(B)/tb_uart_hard.vvp $(PLUS))

mutate-uart_tx: | $(B)
	$(PY) mutate.py uart_tx.sv uart_tx.mut sim-uart_tx hard-uart_tx

# ── make check 除了通常的几项，还要：换一种写法的版本通过同样的测试，写错的版本一个也不放行 ──
ALTS = vending:alt/vending_one vending:alt/vending_three uart_tx:alt/uart_tx_flat
BUGS = seq101:bugs/seq101_back seq101:bugs/seq101_latch vending:bugs/vending_eat vending:bugs/vending_three_late uart_tx:bugs/uart_tx_noshift
.PHONY: alts bugs-caught
check: hard-uart_tx alts bugs-caught

alts: | $(B)
	@for p in $(ALTS); do $(MAKE) -s sim-$${p%%:*} DUT=$${p##*:}.sv > $(B)/alt.log 2>&1 && echo "PASS  $${p##*:}.sv" || { cat $(B)/alt.log; exit 1; }; done

bugs-caught: | $(B)
	@for p in $(BUGS); do if $(MAKE) -s sim-$${p%%:*} DUT=$${p##*:}.sv > $(B)/bug.log 2>&1; then echo "FAIL  测试台放过了 $${p##*:}.sv"; exit 1; else echo "抓住  $${p##*:}.sv"; fi; done
	@if $(MAKE) -s sim-kiosk SAY=bugs/say_deaf.sv > $(B)/bug.log 2>&1; then echo "FAIL  测试台放过了 bugs/say_deaf.sv"; exit 1; else echo "抓住  bugs/say_deaf.sv"; fi
