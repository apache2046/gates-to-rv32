# 布局布线：怎样摆的，报告怎样读，改动到底有没有用
#   make anneal                     六十行的布局工具：随便摆、只许变好、模拟退火，三种比一比
#   make list                       有哪些版本可以比（runs.py 开头那张表）
#   make show V="uart div5"         每个版本各颗种子的最高频率；没有跑过的先跑，N=40 是跑几颗
#   make ab A=uart BB=dff N=40      改动前后的差别，是真的还是运气
#   make power A=uart BB=dff        要看出这么大的差别，得跑几颗种子
#   make path V=now S=1             某一次里最慢的那条路，一段一段
#   make report V=now               报告里的其他东西：布局后的估计、余量的分布
#   make sdc SDC=uart.sdc           把一份约束文件交给布局布线，看它听懂了没有
#   make system                     把整个系统的几个版本各布四颗种子（一次一分钟左右，一共十来分钟）
#   make check
# 结果存在 results/ 里，代码或选项变了会自动重跑。
OWN_CHECK = 1
include ../../labs/common.mk
.PHONY: anneal annealjson sdc list show ab power path report system check
A ?= uart
BB ?= dff
V ?= now
S ?= 1
N ?=

$(B)/serial.json: serial.sv ../../soc/rtl/uart16_tx.sv ../../soc/rtl/uart16_rx.sv | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $^; synth_ice40 -nocarry -top serial -json $@"
anneal: $(B)/serial.json
	@$(PY) anneal.py $<
annealjson: $(B)/serial.json
	@$(PY) anneal.py $< --json

# 约束文件有没有起作用：看“constraining”那一行，再看最后一行括号里的目标
SDC ?= uart.sdc
sdc: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(addprefix ../../soc/rtl/,sfifo.sv uart16_tx.sv uart16_rx.sv uart16550.sv); synth_ice40 -top uart16550 -json $(B)/uart.json"
	@nextpnr-ice40 --hx8k --package ct256 --pcf-allow-unconstrained --json $(B)/uart.json --sdc $(SDC) --timing-allow-fail > $(B)/sdc.log 2>&1; rc=$$?; \
	    grep -E "constraining|ERROR|false_path" $(B)/sdc.log; grep "Max frequency" $(B)/sdc.log | tail -1; exit $$rc

list:
	@$(PY) runs.py list
show:
	@$(PY) runs.py show $(V) $(if $(N),-n $(N))
ab:
	@$(PY) ab.py --runs $(A) $(BB) $(if $(N),-n $(N))
power:
	@$(PY) ab.py --power $(A) $(BB)
path:
	@$(PY) runs.py path $(V) $(S)
report:
	@$(PY) runs.py report $(V)
system:
	@$(PY) runs.py run shift now cmp direct -n 4

check: | $(B)
	@$(PY) selftest.py
	@$(MAKE) -s anneal > $(B)/anneal.log && tail -1 $(B)/anneal.log
	@$(MAKE) -s sdc | grep -q "125.00 MHz" && $(MAKE) -s sdc SDC=typo.sdc | grep -q "at 12.00 MHz" && echo "约束文件：写对了起作用，名字写错了悄悄不起作用"
	@$(PY) runs.py run uart div5 dff -n 3 > $(B)/check.log
	@echo "CHECK PASS：fpga/pnr"
