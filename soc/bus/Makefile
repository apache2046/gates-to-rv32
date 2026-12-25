# 总线与互连。目标的含义见 ../../labs/common.mk 开头。芯片里真正用的部件在 ../rtl，这里给它们配测试台、写错的版本和证明
#   make sim-axil_ticket DUT=bugs/axil_ticket_live.sv PLUS=+polite     换一份写错的设计；给测试台传一个开关
#   make formal-axil_ticket            形式验证，跑 prove 这个任务；T=cover、T=lostb 跑别的任务（名单在 axil_ticket.sby 开头）
#   make matrix                        四个写错的 AXI4-Lite 从设备 × 三种查法，打印一张表
#   make scan                          burst 长度、outstanding 个数对读 512 个字的影响，打印两张表
#   make compare                       同一台取号机换几种插头：多大、多快
#   make proofs                        全部形式验证任务：该通过的都通过，写错的版本都被抓住
DESIGNS = decode decode_sync arb_rr mbus_ram mbus_xbar apb_ticket mbus_apb wb_ticket axil_ticket axil_apb mbus_axi axi_reader
DEMOS   = axi_order share
EX      = mapfix split4k axil_gpio axil_fix axi_writer

RTL    = ../rtl
PKG    = $(RTL)/mbus_pkg.sv
XBAR   = $(PKG) $(RTL)/arb_rr.sv $(or $(PORT),$(RTL)/mbus_port.sv) $(RTL)/mbus_err.sv
TBLIB  = $(RTL)/mbus_rules.sv tb/mbus_watch.sv tb/mbus_master.sv tb/mbus_lazy.sv
AXILIB = tb/axi_mem.sv tb/axi_watch.sv

# DEPS_foo：设计用到的其他文件；TB_foo：只有测试台用的文件
DEPS_mbus_ram  = $(PKG)
TB_mbus_ram    = $(TBLIB)
DEPS_mbus_xbar = $(XBAR)
TB_mbus_xbar   = $(RTL)/mbus_ram.sv $(TBLIB)
TB_share       = $(XBAR) $(RTL)/mbus_xbar.sv $(RTL)/mbus_ram.sv $(TBLIB)
TB_apb_ticket  = $(RTL)/apb_rules.sv
DEPS_mbus_apb  = $(PKG)
TB_mbus_apb    = $(or $(TICKET),apb_ticket.sv) $(RTL)/apb_rules.sv tb/apb_mem.sv $(TBLIB)
TB_axil_ticket = axil_rules.sv tb/axil_master.sv
DEPS_mbus_axi  = $(PKG)
TB_mbus_axi    = $(AXILIB) $(TBLIB)
TB_axi_reader  = $(AXILIB)
TB_axi_order   = $(AXILIB)
DEPS_ex_axil_gpio  = axil_rules.sv tb/axil_master.sv
DEPS_ex_axil_fix   = axil_rules.sv tb/axil_master.sv
DEPS_ex_axi_writer = $(AXILIB)

include ../../labs/common.mk

# 设计先在本目录找，没有就去 ../rtl 找
src = $(if $(DUT),$(DUT),$(firstword $(wildcard $*.sv $(RTL)/$*.sv)))

# 和 common.mk 里的 sim-% 一样，只是多了 TB_foo；P="-Ptb_foo.N=8" 可以改测试台的参数
sim-%: | $(B)
	$(call iv,$(IVFLAGS) $(P) -s tb_$* -o $(B)/tb_$*.vvp $(DEPS_$*) $(src) $(TB_$*) tb_$*.sv)
	$(call vv,$(B)/tb_$*.vvp $(PLUS))

# 桥接上 APB 取号机以后，端口和 axil_ticket 完全一样，所以用同一个测试台
BRIDGED = axil_ticket_apb.sv axil_apb.sv apb_ticket.sv
sim-axil_apb:
	@$(MAKE) sim-axil_ticket DUT="$(BRIDGED)"

# 目标行要和 common.mk 里的写得一模一样（没有先决条件），这条规则才会顶替那一条
formal-%:
	@mkdir -p $(B)
	$(SBY) -f -d $(B)/fv_$*_$(or $(T),prove) $*.sby $(or $(T),prove)

matrix scan compare proofs: | $(B)
	@$(PY) tables.py $@
.PHONY: matrix scan compare proofs
