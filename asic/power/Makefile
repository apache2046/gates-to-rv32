# 功耗：综合出来的门级网表 + 程序跑出来的翻转记录 + 工艺库 → OpenSTA 报功耗。时钟 50 MHz，没有连线，存储器不算
#
#   make hand       4 位计数器，每根线自己算一遍，和 OpenSTA 对账
#   make report     交给 OpenSTA 的脚本，和它原样的回答
#   make programs   单周期处理器跑四个程序，功耗花在哪          make modules    按模块分
#   make default    不仿真、只用默认的活动率，差多少              make corners    三个工艺角
#   make bank       寄存器组：不门控、工具门控、手工门控          make gating     整颗处理器加上时钟门控
#   make mul        操作数隔离        make code   三种编码        make glitch     毛刺花了多少
#   make cores      四颗处理器，每条指令多少能量                 make race       门控单元自己的延迟会不会惹事
#   make sim        几个小设计的功能仿真（RTL）
#   make lowbits    练习 slowcnt 的答案里，低位留几位最省
#   make ex-NAME    检查练习：ledger gate graybus slowcnt；加 SOL=1 检查参考答案
#   make check      每个结论抽查一项，故意弄坏的必须被发现，参考答案都要通过
# 产物在 build/：X.vcd 是翻转记录，X.tcl 是交给 OpenSTA 的脚本，可以自己拿去改了再跑：sta -exit build/X.tcl
# 要先装好工艺库和 OpenSTA：在课程根目录运行 python3 tools/setup.py --pdk 和 --sta
OWN_CHECK := 1
EX := ledger gate graybus slowcnt
include ../../labs/common.mk

RUNS := hand report programs modules default corners bank gating mul code glitch cores race
.PHONY: $(RUNS) sim lowbits
$(RUNS):
	@$(PY) power.py $@

sim: | $(B)
	@for m in 0 1 2; do $(IVERILOG) -g2012 -gspecify -DMODE=$$m -s tb_mul_iso -o $(B)/sim.vvp rtl/mul_iso.sv tb/tb_mul_iso.sv && $(VVP) -n $(B)/sim.vvp || exit 1; done
	@for c in 0 1 2; do $(IVERILOG) -g2012 -DCODE=$$c -s tb_count_code -o $(B)/sim.vvp rtl/count_code.sv tb/tb_count_code.sv && $(VVP) -n $(B)/sim.vvp || exit 1; done
	@for g in 0 1; do $(IVERILOG) -g2012 -DGATE=$$g -s tb_bank -o $(B)/sim.vvp ../rtl/icg.sv rtl/bank.sv tb/tb_bank.sv && $(VVP) -n $(B)/sim.vvp || exit 1; done

lowbits:
	@$(PY) judge.py lowbits

ex-ledger: | $(B)
	@$(PY) judge.py ledger $(EXDIR)/ledger.txt
ex-gate ex-slowcnt: ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)/$*.sv
ex-graybus: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/ex_$*.vvp $(EXDIR)/$*.sv ex/tb_$*.sv)
	$(call vv,$(B)/ex_$*.vvp)
	@grep -q "^PASS" $(B)/vvp_$*.log
	@$(PY) judge.py $* $(EXDIR)/$*.sv

check: sim
	@$(PY) check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：power"
