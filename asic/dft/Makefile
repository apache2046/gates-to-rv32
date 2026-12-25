# 可测性设计：故障仿真、自动生成测试向量、scan chain、自测试
#
# 电路 X 可以是：mux2 mux2h（四五个门，照代码原样变成门）  alu4 exu（组合电路，综合到 sky130）
#                wdt8 wdt（8 位和 24 位的看门狗）          regs（32 × 32 寄存器堆）  core（单周期处理器，要几分钟）
#   make net-X                    RTL → 网表 build/X.json 和 build/X.v
#   make table-X                  小电路：故障 × 输入的整张表
#   make random-X N=4096          随机输入的覆盖率        make all-X    全部输入都试一遍
#   make atpg-X [N=1024]          先随机、再用 SAT 生成向量，写到 build/X.tests（时序电路另有 build/X.scan）
#   make fault-X F=g17.A1/0       只看一个故障：测得出来就给出一组输入，测不出来就给出证明；SHOW=1 打印整道题
#   make same-X F=g17.A1/0        带着这个故障的芯片，和 RTL 还是不是同一个电路（逻辑等价性检查）
#   make cross-X [FAULTS= N=]     独立核对：把网表真的改坏，用 Icarus 仿真，逐格比较；WRONG=nor2_1 故意弄错一次
#   make flops                    普通触发器和扫描触发器：面积、建立时间、存下的是什么
#   make scan-X                   插 scan chain：build/X_scan.json 和 build/X_scan.v
#   make func-wdt N=10000         没有 scan chain 时，功能测试的覆盖率
#   make cover-wdt                有 scan chain 时，扫描测试的覆盖率（连这条链自己的故障一起算）
#   make gates-wdt8  gates-wdt8_scan       同一份功能测试台，测网表
#   make tester [CHIP=cnt[3]/0]   测试机测一颗芯片；CHIP 是它的缺陷，不写就是好的
#   make lot                      每个故障做一颗坏芯片，一批全部送去测
#   make slow-exu                 同一组向量，固定型故障和过渡故障各测出多少
#   make iddq                     一处短路让电源的静态电流变成多少（要 ngspice 和 sky130 的晶体管模型）
#   make program                  官方指令测试在整颗处理器的网表上跑，能测出多少制造故障
# 自测试：
#   make sim-lfsr                 make bist [CHIP=n3/0]  带自测试的 alu4，自己测自己
#   make sign-alu4 | sign-exu     自测试的覆盖率，以及签名会漏掉多少；CHIPS=1 再真的做出每一颗坏芯片
#   make sim-march                四种存储器测试算法 × 六类毛病
#   make board                    边界扫描查焊接：断线、连锡
# 算账：make quality   make escape Y=良率 T=覆盖率（都写成小数）   make time L=链长 V=向量组数 F=移位频率（MHz）
#   make ex-名字                  检查练习：pick scanreg slowwdt marchx myfsim regs31 testpoint
#   make check                    全部跑一遍（不含 core 和 iddq，约一分钟）
OWN_CHECK := 1
EX := pick scanreg slowwdt marchx myfsim regs31 testpoint
DEPS_march     := march_table.sv ram_bad.sv
DEPS_ex_marchx := march.sv ram_bad.sv
include ../../labs/common.mk

LIBERTY := $(ROOT)/.tools/pdk/sky130_fd_sc_hd/timing/sky130_fd_sc_hd__tt_025C_1v80.lib
# 低功耗设计专用的 lpflow_* 和时钟树专用的 clk* 不拿来当普通逻辑
DONT := -dont_use sky130_fd_sc_hd__lpflow* -dont_use sky130_fd_sc_hd__clk*
CPU  := $(ROOT)/cpu

SRC_mux2  := mux2.sv
SRC_mux2h := mux2h.sv
SRC_alu4  := alu4.sv
SRC_exu   := $(CPU)/common/alu_pkg.sv $(CPU)/common/alu.sv exu.sv
SRC_wdt   := wdt.sv
SRC_wdt8  := wdt.sv
SRC_regs  := $(CPU)/common/regfile.sv
TOP_regs  := regfile
SRC_core  := $(addprefix $(CPU)/common/,alu_pkg.sv rv_pkg.sv alu.sv regfile.sv decoder.sv lsu.sv) $(CPU)/single/core_single.sv
# 时钟是自己分频出来的看门狗：插 scan chain 的脚本应当拒绝它
SRC_divclk := bugs/wdt_divclk.sv
TOP_divclk := wdt
TOP_wdt8  := wdt
TOP_core  := core_single
PRE_wdt8  := chparam -set N 8 wdt;
# 退休口只给测试台看，流片的处理器没有它
PRE_core  := delete -port core_single/o:ret;
top = $(or $(TOP_$*),$*)

$(LIBERTY):
	@$(PY) py/netlist.py                      # 没有工艺库：说明怎样安装，然后停下

# 每个网表只依赖自己的源文件：$$ 让 make 等到知道 % 是谁之后再展开
.SECONDEXPANSION:
SMALL := mux2 mux2h
CELLS := alu4 exu wdt8 wdt regs core divclk

# 四五个门的小电路：每一行 assign 就是一个门，不让工具改动
$(SMALL:%=$(B)/%.json): $(B)/%.json: $$(SRC_$$*) | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(SRC_$*); hierarchy -top $(top); proc; simplemap; opt_clean -purge; rename -enumerate -pattern x% w:\$$*; rename -enumerate -pattern g% c:*; write_json $@; write_verilog -noattr $(B)/$*.v"

# 其余的综合到标准单元。综合器自己起的名字又长又会变，统一改成 n0、n1 ……（线）和 g0、g1 ……（门）
$(CELLS:%=$(B)/%.json): $(B)/%.json: $$(SRC_$$*) $(LIBERTY) | $(B)
	@$(YOSYS) -q -l $(B)/$*.log -p "read_verilog -sv $(SRC_$*); $(PRE_$*) synth -top $(top) -flatten; dfflibmap -liberty $(LIBERTY) $(DONT); abc -liberty $(LIBERTY) $(DONT); opt_clean -purge; setundef -zero; hilomap -hicell sky130_fd_sc_hd__conb_1 HI -locell sky130_fd_sc_hd__conb_1 LO; rename -enumerate -pattern n% w:*; rename -enumerate -pattern g% c:*; read_liberty -lib $(LIBERTY); tee -q -o $(B)/$*.stat stat -liberty $(LIBERTY); delete =A:blackbox; write_json $@; write_verilog -noattr $(B)/$*.v"

$(CELLS:%=$(B)/%_scan.json): $(B)/%_scan.json: $(B)/%.json py/scan.py
	@$(PY) py/scan.py $< $@
	@$(YOSYS) -q -p "read_json $@; write_verilog -noattr $(B)/$*_scan.v"

# 工艺库里每个单元的仿真模型，由 Yosys 从 Liberty 里的逻辑功能翻译而来
$(B)/cells.v: $(LIBERTY) | $(B)
	@$(YOSYS) -q -p "read_liberty -ignore_miss_func -ignore_miss_data_latch $(LIBERTY); write_verilog -noattr $@"

.SECONDARY:
.PHONY: tester lot program iddq flops bist board quality escape time check
# 先随机多少组：看门狗的扫描向量固定从 64 组起步，几条命令写出来的才是同一份
first = $(or $(N),$(if $(filter wdt%,$*),64,$(if $(filter core,$*),16384,$(if $(filter regs,$*),2048,1024))))

net-%: $(B)/%.json
	@echo "网表写到 $(B)/$*.json 和 $(B)/$*.v"
table-%: $(B)/%.json
	@$(PY) py/fsim.py $< --table
all-%: $(B)/%.json
	@$(PY) py/fsim.py $< --all $(ARGS)
random-%: $(B)/%.json
	@$(PY) py/fsim.py $< --random $(or $(N),4096) $(ARGS)
atpg-%: $(B)/%.json
	@$(PY) py/atpg.py $< --random $(first) --out $(B)/$*.tests $(if $(filter wdt% core,$*),--scan $(B)/$*.scan) $(if $(filter core,$*),--limit 3) $(ARGS)
fault-%: $(B)/%.json
	@$(PY) py/atpg.py $< --fault "$(F)" $(if $(SHOW),--show)
same-%: $(B)/%.json
	@$(PY) py/chip.py $< "$(F)" $(B)/same_$*.v
	@$(PY) $(ROOT)/tools/netcmp.py --top $(top) $(if $(filter $*,$(CELLS)),--lib $(LIBERTY)) --gold "$(SRC_$*)" --gate $(B)/same_$*.v --work $(B)/same_$*
cross-%: $(B)/%.json $(B)/cells.v
	@$(PY) py/crosscheck.py $< $(if $(FAULTS),--faults $(FAULTS)) $(if $(N),--random $(N)) $(if $(WRONG),--break $(WRONG))
flops: $(LIBERTY)
	@$(PY) py/flops.py dfxtp_1 sdfxtp_1 edfxtp_1 sedfxtp_1
scan-%: $(B)/%.json
	@$(PY) py/scan.py $< $(B)/$*_scan.json
	@$(YOSYS) -q -p "read_json $(B)/$*_scan.json; write_verilog -noattr $(B)/$*_scan.v"
func-%: $(B)/%.json
	@$(PY) py/seqsim.py $< --func $(or $(N),10000) $(ARGS)
$(B)/wdt.scan $(B)/wdt8.scan: $(B)/%.scan: $(B)/%.json py/atpg.py
	@$(PY) py/atpg.py $< --random 64 --out $(B)/$*.tests --scan $@ > $(B)/$*.atpg
cover-%: $(B)/%_scan.json $(B)/%.scan
	@$(PY) py/seqsim.py $< --scan $(B)/$*.scan $(ARGS)

# ── 门级仿真 ──
gates-wdt8: $(B)/wdt8.json $(B)/cells.v
	$(call iv,$(IVFLAGS) -DGATES -s tb_wdt -o $(B)/gates.vvp $(B)/cells.v $(B)/wdt8.v tb_wdt.sv)
	$(VVP) -n $(B)/gates.vvp
gates-wdt8_scan: $(B)/wdt8_scan.json $(B)/cells.v
	$(call iv,$(IVFLAGS) -DSCAN -s tb_wdt -o $(B)/gates.vvp $(B)/cells.v $(B)/wdt8_scan.v tb_wdt.sv)
	$(VVP) -n $(B)/gates.vvp
CHIP ?= good
tester: $(B)/wdt8_scan.json $(B)/wdt8.scan $(B)/cells.v
	@$(PY) py/chip.py $(B)/wdt8_scan.json "$(CHIP)" $(B)/chip.v
	@$(IVERILOG) $(IVFLAGS) -DCHAIN=8 -DCOUNT=$$(grep -c . $(B)/wdt8.scan) -s tb_scan -o $(B)/tester.vvp $(B)/cells.v $(B)/chip.v tb_scan.sv
	@$(VVP) -n $(B)/tester.vvp

lot: $(B)/wdt8_scan.json $(B)/wdt8.scan $(B)/cells.v
	@$(PY) py/lot.py $(B)/wdt8_scan.json $(B)/wdt8.scan $(B)/cells.v
slow-%: $(B)/%.json
	@$(MAKE) -s atpg-$* > $(B)/$*.atpg
	@$(PY) py/fsim.py $< --slow $(B)/$*.tests
program: $(B)/core.json
	@$(PY) py/program.py $< --sample $(or $(N),2000) $(ARGS) $(CPU)/tests/hex/small/rv32ui/*.hex
iddq: $(B)/exu.json
	@$(PY) py/iddq.py $<

# ── 自测试 ──
GOLDEN ?= efa0
bist: $(B)/alu4.json $(B)/cells.v
	@$(PY) py/chip.py $(B)/alu4.json "$(CHIP)" $(B)/chip_alu4.v
	@$(IVERILOG) $(IVFLAGS) -DGOLDEN="16'h$(GOLDEN)" $(if $(filter good,$(CHIP)),,-DBAD) -s tb_alu4_bist -o $(B)/bist.vvp $(B)/cells.v $(B)/chip_alu4.v lfsr.sv misr.sv alu4_bist.sv tb_alu4_bist.sv
	@$(VVP) -n $(B)/bist.vvp
sign-%: $(B)/%.json $(B)/cells.v
	@$(PY) py/bist.py $< --count $(or $(N),1000) $(if $(CHIPS),--chips)
board: | $(B)
	$(call iv,$(IVFLAGS) -s tb_board -o $(B)/board.vvp $(or $(CELL),bscell.sv) tb_board.sv)
	$(VVP) -n $(B)/board.vvp
quality:
	@$(PY) py/cost.py quality
escape:
	@$(PY) py/cost.py escape $(Y) $(T)
time:
	@$(PY) py/cost.py time $(L) $(V) $(or $(F),50)

# ── 练习 ──
ex-pick ex-testpoint ex-myfsim ex-regs31: ex-%: | $(B)
	@$(PY) py/judge.py $* $(wildcard $(EXDIR)/$*.*)
ex-slowwdt: | $(B)
	$(call iv,$(IVFLAGS) -s tb_slowwdt -o $(B)/ex_slowwdt.vvp $(EXDIR)/slowwdt.sv ex/tb_slowwdt.sv)
	$(VVP) -n $(B)/ex_slowwdt.vvp
	@$(PY) py/judge.py slowwdt $(EXDIR)/slowwdt.sv

# ── 全部检查 ──  caught：写错的版本必须被抓住。要测试自己说出 FAIL 才算，编译不过之类的不算
define caught
	@if $(MAKE) -s $(1) > $(B)/caught.log 2>&1; then echo "FAIL  没有发现错误：make $(1)"; exit 1; \
	elif ! grep -q "FAIL" $(B)/caught.log; then cat $(B)/caught.log; echo "FAIL  出错了，但不是测试发现的：make $(1)"; exit 1; \
	else echo "PASS  抓住了：make $(1)"; fi
endef
LINT = $(VERILATOR) $(VLFLAGS)
check: | $(B)
	@$(MAKE) -s sim-wdt sim-lfsr sim-march board gates-wdt8 gates-wdt8_scan tester bist > $(B)/check.log 2>&1 || (cat $(B)/check.log; false)
	@grep PASS $(B)/check.log
	@$(LINT) --top-module exu $(SRC_exu)
	@$(LINT) --top-module alu4_bist alu4.sv lfsr.sv misr.sv alu4_bist.sv
	@$(LINT) --top-module march march_table.sv march.sv
	@for m in mux2 mux2h maj3 wdt bscell; do $(LINT) --top-module $$m $$m.sv || exit 1; done; echo "PASS  静态检查"
	$(call caught,sim-wdt DUT=bugs/wdt_wrap.sv)
	$(call caught,sim-lfsr DUT=bugs/lfsr_taps.sv)
	$(call caught,sim-march DUT=bugs/march_oneway.sv)
	$(call caught,board CELL=bugs/bscell_ripple.sv)
	$(call caught,scan-divclk)
	$(call caught,same-mux2h F=a/0)
	$(call caught,tester CHIP=cnt[3]/0)
	$(call caught,bist CHIP=n3/0)
	$(call caught,bist GOLDEN=efa1)
	$(call caught,cross-alu4 N=32 WRONG=nor2_1)
	@$(MAKE) -s cross-alu4 N=64
	@$(MAKE) -s same-mux2h F=w/0
	@$(MAKE) -s same-alu4 F=g17.A1/0
	@$(MAKE) -s cover-wdt
	@$(MAKE) -s solutions
	@echo "CHECK PASS：$(notdir $(CURDIR))"
