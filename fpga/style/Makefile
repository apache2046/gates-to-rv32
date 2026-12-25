# 写法与资源：同样的功能，不同的写法，综合到 iCE40、ECP5、Gowin 各用多少东西
#   make table                全部写法的一张表（第一次一两分钟）；make table T="ram mul" 只要文件名里带这些字的
#   make fn                   一个找不出规律的函数，输入从 4 个加到 8 个
#   make use-rom_sync         单独看一个文件综合出来的单元，三个系列各一份；P="-set DEPTH 1024" 改参数
#   make steps                综合器一步一步在做什么（以 tone.sv 为例）
#   make gate                 门级仿真：tone.sv 的 RTL 和它综合出来的网表一起跑；FLIP=1 把网表里一张查找表改错一位
#   make sop                  两个乘积相加，综合到 iCE40，网表和源代码并排仿真；KEEP=1 加上 keep 属性再来；FAM=ecp5 换成 ECP5
#   make short                只装了前六个字的存储器，综合到 iCE40 以后还剩什么；FULL=1 先把整块清零；LOAD=1 那六个字从文件里装；FAM=ecp5 换成 ECP5
#   make merge                触发器放在哪里，存储器才进得了块 RAM
#   make fit N=200            N 只触发器、N 个不同的使能，放得进 iCE40 HX1K 吗；MIN=2 只有够多触发器共用时才用专门的使能脚
#   make check                全部
OWN_CHECK = 1
include ../../labs/common.mk
.PHONY: table fn json fnjson steps gate sop short merge fit check

table: | $(B)
	@$(PY) table.py $(T)

fn: | $(B)
	@$(PY) table.py --fn

# 给网页画图用的同样两份数据
json: | $(B)
	@$(PY) table.py --json
fnjson: | $(B)
	@$(PY) table.py --fn --json

steps: | $(B)
	@$(PY) steps.py tone

FAM = ice40:-device_u_-dsp ecp5: gowin:-family_gw2a
use-%: | $(B)
	@for f in $(FAM); do echo "── $${f%%:*}"; \
	    $(YOSYS) -q -p "read_verilog -sv $*.sv; $(if $(P),chparam $(P) $*;) synth_$${f%%:*} $$(echo $${f#*:} | tr _ ' ') -top $*; tee -q -o $(B)/use.stat stat" || exit 1; \
	    grep -E "^ +[0-9]+ +[A-Z$$]" $(B)/use.stat | grep -v -E "IBUF|OBUF|GND|VCC|scopeinfo"; done

# 综合成网表，把模块改名叫 tone_gate，再和 RTL 放在同一个测试台里。cells_sim.v 是 Yosys 自带的 iCE40 单元模型
SIMLIB = $$(dirname $$(command -v $(YOSYS)))/../share/yosys/ice40/cells_sim.v
gate: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv tone.sv; synth_ice40 -device u -dsp -top tone; rename tone tone_gate; write_verilog -noattr $(B)/tone_gate.v; tee -q -o $(B)/gate.stat stat"
	@grep -E "^ +[0-9]+ +SB_" $(B)/gate.stat
	@$(if $(FLIP),$(PY) flip.py $(B)/tone_gate.v,true)
	@$(IVERILOG) -g2012 -s tb_gate -o $(B)/gate.vvp tone.sv $(B)/tone_gate.v tb_gate.sv $(SIMLIB) 2> $(B)/gate.log || { cat $(B)/gate.log; exit 1; }
	@$(VVP) -n $(B)/gate.vvp | tee $(B)/gate.out; grep -q "^PASS" $(B)/gate.out && ! grep -q FAIL $(B)/gate.out

# 综合器也会错：Yosys 0.71+101 的 synth_ice40 -dsp 把 sop.sv 综合成一个输出全是 x 的电路，一句警告也没有
SYN_ice40 = synth_ice40 -device u -dsp
SYN_ecp5  = synth_ecp5
SHARE     = $$(dirname $$(command -v $(YOSYS)))/../share/yosys
LIB_ice40 = -DNO_ICE40_DEFAULT_ASSIGNMENTS $(SHARE)/ice40/cells_sim.v
LIB_ecp5  = -DNO_INCLUDES -I $(SHARE)/lattice $(SHARE)/lattice/common_sim.vh $(SHARE)/lattice/ccu2c_sim.vh ../soc/ecp5_big.sv
sop short: FAM = ice40
sop: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(if $(KEEP),-DKEEP) sop.sv; $(SYN_$(FAM)) -top sop; rename sop sop_net; write_verilog -noattr $(B)/sop_net.v; tee -q -o $(B)/sop.stat stat"
	@grep -E "^ +[0-9]+ +(SB_|MULT|TRELLIS|CCU2C)" $(B)/sop.stat
	@$(IVERILOG) -g2012 $(if $(KEEP),-DKEEP) -s tb_sop -o $(B)/sop.vvp $(LIB_$(FAM)) sop.sv $(B)/sop_net.v tb_sop.sv 2> $(B)/sop.log || { cat $(B)/sop.log; exit 1; }
	@$(VVP) -n $(B)/sop.vvp > $(B)/sop.out; rc=$$?; grep -E "^(PASS|FAIL)" $(B)/sop.out; exit $$rc

# 第二个：没有写满的存储器，已知的字挨着未知的，也跟着变成未知。
# 第三个：先清零，再用 $readmemh 装文件。FULL=1 LOAD=1 两样都做，留下来的是零
SHORT = $(if $(FULL),-DFULL) $(if $(LOAD),-DLOAD)
short: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(SHORT) short_rom.sv; $(SYN_$(FAM)) -top short_rom; rename short_rom short_rom_net; write_verilog -noattr $(B)/short_net.v"
	@$(IVERILOG) -g2012 $(SHORT) -s tb_short_rom -o $(B)/short.vvp $(LIB_$(FAM)) short_rom.sv $(B)/short_net.v tb_short_rom.sv 2> $(B)/short.log || { cat $(B)/short.log; exit 1; }
	@$(VVP) -n $(B)/short.vvp > $(B)/short.out; rc=$$?; grep -E "^(PASS|FAIL|第)" $(B)/short.out; exit $$rc

# 读口异步、旁边有触发器：综合器把触发器并进存储器，凑成块 RAM 要的同步读。消息来自 Yosys 的 memory_dff 这一步
merge: | $(B)
	@for d in ff_after ff_before ff_later; do \
	    $(YOSYS) -p "read_verilog -sv merge.sv; synth_ecp5 -top $$d; tee -q -o $(B)/merge.stat stat" > $(B)/merge.log || exit 1; \
	    printf "%-10s " $$d; grep -o -E "merg[a-z]* (output|address) FF to cell|no (output|address) FF found" $(B)/merge.log | sort -u | tr '\n' ';'; echo; \
	    grep -E "^ +[0-9]+ +(LUT4|TRELLIS|DP16KD)" $(B)/merge.stat | tr -s ' ' | tr '\n' ' '; echo; done

N ?= 200
fit: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv ce_many.sv; chparam -set N $(N) ce_many; synth_ice40 $(if $(MIN),-dffe_min_ce_use $(MIN)) -top ce_many -json $(B)/fit.json; tee -q -o $(B)/fit.stat stat"
	@grep -E "^ +[0-9]+ +SB_" $(B)/fit.stat
	@nextpnr-ice40 --hx1k --package tq144 --pcf-allow-unconstrained --json $(B)/fit.json > $(B)/fit.log 2>&1; rc=$$?; \
	    grep -m1 "ICESTORM_LC:" $(B)/fit.log; grep "^ERROR" $(B)/fit.log; exit $$rc

LINT = fn delay_ff delay_ring mux32 rom_comb rom_sync rom_block ram_async ram_old ram_x ram_norw ram_2r ram_be ram_arst mul mul_reg mul_rst mac \
       mul10 mul10_add div cnt32 lfsr32 eq32 lt32 ce_many tone
check: | $(B)
	@for d in $(LINT); do $(VERILATOR) $(VLFLAGS) --top-module $$d $$d.sv || exit 1; done; echo "静态检查 $(words $(LINT)) 份，没有警告"
	@$(MAKE) -s sim-pairs
	@$(MAKE) -s gate
	@if $(MAKE) -s gate FLIP=1 > $(B)/flip.log 2>&1; then echo "FAIL  网表改错了一位，门级仿真没有发现"; exit 1; else grep -q "^FAIL" $(B)/flip.log && sed -n 's/^FAIL/抓住 /p' $(B)/flip.log; fi
	@$(MAKE) -s sop FAM=ecp5 > /dev/null && $(MAKE) -s sop KEEP=1 > /dev/null && echo "sop：ECP5 的网表对，iCE40 加上 keep 也对"
	@if $(MAKE) -s sop > /dev/null 2>&1; then echo "sop：这个版本的 Yosys 已经修好了"; else echo "sop：这个版本的 Yosys 综合到 iCE40 是错的，和正文说的一样"; fi
	@$(MAKE) -s short FULL=1 > /dev/null && $(MAKE) -s short FAM=ecp5 > /dev/null && echo "short：写满的存储器，网表对；ECP5 不写满也对"
	@if $(MAKE) -s short > /dev/null 2>&1; then echo "short：没有写满的，这个版本的 Yosys 已经修好了"; else echo "short：没有写满的，这个版本的 Yosys 会弄坏，和正文说的一样"; fi
	@if $(MAKE) -s short FULL=1 LOAD=1 FAM=ecp5 > /dev/null 2>&1; then echo "short：先清零再装文件，这个版本的 Yosys 已经修好了"; else echo "short：先清零再装文件，这个版本的 Yosys 会弄错，和正文说的一样"; fi
	@$(PY) table.py cnt32 mac > /dev/null && $(PY) steps.py tone > /dev/null && echo "CHECK PASS：fpga/style"

# 成对的写法功能相同：延迟线的两种、乘以 10 的两种、RAM 的三种（没有撞在一起的时候）
sim-pairs: | $(B)
	$(call iv,$(IVFLAGS) -s tb_pairs -o $(B)/tb_pairs.vvp delay_ff.sv delay_ring.sv mul10.sv mul10_add.sv ram_old.sv ram_x.sv ram_norw.sv rom_comb.sv rom_sync.sv rom_block.sv tb_pairs.sv)
	@$(VVP) -n $(B)/tb_pairs.vvp
