# 片上逻辑分析仪：芯片自己录波形，从串口送出来，在电脑上变成 VCD
#   make capture            在仿真的芯片上跑 soc/sw/apps/lascope，收下串口送出来的那一段，变成 build/la.vcd
#   make compare            仿真器也录一份，两份波形逐个周期、逐根信号对
#   make compare BREAK=1    先把收到的样本改错一位（连校验和一起改），检查对照的程序
#   make check              全部，加上 soc/ 里分析仪自己的测试台
# 真的板子上：python3 la2vcd.py --port /dev/… -o la.vcd
OWN_CHECK = 1
include ../../labs/common.mk
.PHONY: capture compare check
SOC = $(MAKE) -s -C ../../soc B=$(abspath $(B))

$(B)/lascope.log: ../../soc/rtl/logic_analyser.sv ../../soc/sw/apps/lascope/lascope.c ../../soc/sw/lib/la.h | $(B)
	@$(SOC) vcd-lascope PLUS="--max 3000000 --to 30000" > $@ 2> $(B)/build.log || { cat $(B)/build.log; tail -5 $@; exit 1; }

capture: $(B)/lascope.log
	@$(PY) la2vcd.py $< -o $(B)/la.vcd --mhz 100

compare: $(B)/lascope.log
	@$(if $(BREAK),$(PY) breakit.py $< $(B)/broken.log)
	@$(PY) compare.py $(if $(BREAK),$(B)/broken.log,$<) $(B)/lascope.vcd

check: | $(B)
	@$(MAKE) -s capture
	@$(MAKE) -s compare
	@if $(MAKE) -s compare BREAK=1 > $(B)/break.log 2>&1; then echo "FAIL  改错了一位，对照的程序没有发现"; exit 1; else grep -q "^FAIL" $(B)/break.log && sed -n 's/^FAIL/抓住 /p' $(B)/break.log; fi
	@echo "CHECK PASS：fpga/la"
