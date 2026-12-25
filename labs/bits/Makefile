# 位、向量与数。目标的含义见 ../common.mk 开头，这一章用到的有：
#   make sim-fourstate      x 和 z 怎样穿过几种运算
#   make sim-eq             == 和 === 遇到 x
#   make sim-xsource        x 的五种来源；make two-state 把同一个文件交给只认 0 和 1 的 Verilator
#   make two-wire           同一个信号两个驱动者，声明成 wire
#   make two-logic          同上，声明成 logic（编译就过不去）
#   make sim-tripad         双向引脚；make ice40-tripad 看它放进 FPGA 用什么元件
#   make sim-share          芯片内部两个数据源共用一根线；DUT=alt/share_tri.sv 换成三态门的写法，再用 make synth-share 综合
#   make sim-nibbles        切片、拼接、复制；make synth-nibbles 看它用了几个门
#   make sim-digit          下标是变量的切片
#   make sim-widths         同样的 a 和 b，十种结果
#   make rules              位宽和符号的规则，逐条实测
#   make sim-mixed          有符号和无符号混在一起
#   make sim-divmod         除法、取余往哪边取整
#   make tools3             同一份位宽对不上的代码，三个工具各说什么
#   make table4             穷举四种取值的运算结果（网页部件的数据）
#   make ex-sext12          检查练习 ex/sext12.sv（练习的名字在下面的 EX 里）
DESIGNS = fourstate tripad share nibbles digit widths
DEMOS   = eq xsource mixed divmod names
EX      = sext12 bswap32 avg satadd field
include ../common.mk

# 只有测试台、没有被测设计的几个演示
sim-eq sim-xsource sim-mixed sim-divmod sim-names: sim-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/tb_$*.vvp tb_$*.sv)
	$(VVP) -n $(B)/tb_$*.vvp

.PHONY: rules table4 two-wire two-logic tools3 two-state
rules table4: | $(B)
	@$(IVERILOG) $(IVFLAGS) -s tb_$@ -o $(B)/tb_$@.vvp tb_$@.sv
	@$(VVP) -n $(B)/tb_$@.vvp

two-wire: | $(B)
	$(IVERILOG) $(IVFLAGS) -s two_drivers -o $(B)/two_wire.vvp bugs/two_drivers.sv
	$(VVP) -n $(B)/two_wire.vvp
two-logic: | $(B)
	$(IVERILOG) $(IVFLAGS) -DUSE_LOGIC -s two_drivers -o $(B)/two_logic.vvp bugs/two_drivers.sv
	$(VVP) -n $(B)/two_logic.vvp

# 同一个 tb_xsource.sv 交给 Verilator。它只认 0 和 1，所以五行全是“正常”的数，最后的自检也就通不过，这里只看前五行
two-state: | $(B)
	@$(VERILATOR) --binary --timing -Wno-fatal -Wno-lint -Wno-style --top-module tb_xsource -Mdir $(B)/v_xsource -o sim tb_xsource.sv > $(B)/v_xsource.log 2>&1 || (cat $(B)/v_xsource.log; false)
	@$(B)/v_xsource/sim 2>&1 | grep "^[1-5] "

tools3:
	@$(PY) tools3.py $(DUT)

# 综合到 iCE40，只看用了哪些元件
ice40-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(src); synth_ice40 -top $*; tee -o $(B)/$*.ice40.stat stat" > $(B)/$*.ice40.log 2>&1 || (cat $(B)/$*.ice40.log; false)
	@grep -E "SB_|TBUF|MUX" $(B)/$*.ice40.stat
