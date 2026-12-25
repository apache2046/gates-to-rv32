# 用 GDB 调试处理器。芯片里的部件在 ../rtl（jtag_*.sv、dmi_cdc.sv、debug_*.sv），这里是测试台、写错的版本、证明和调试的剧本
# 单个部件
#   make sim-dtm                    TAP、DTM 和过桥，tck 忽快忽慢、走走停停          make sim-dm    Debug Module
#   make sim-dtm SWAP=bugs/dmi_cdc__late.sv    换一份写错的：两个下划线前面是它顶替谁
#   make bugs                       每一份写错的版本，看哪个测试台抓得住
#   make formal-tap formal-cdc      形式验证          make clocks    跨时钟域的检查          make lint
# 真的调试：仿真 + OpenOCD + GDB
#   make session-first              照 sessions/first.gdb 走一遍，打印 GDB 里看到的一切；HW=、SWAP= 和 ../Makefile 里的一样
#   make live-scores                开好板子和 OpenOCD，GDB 交给你自己
#   make fails                      连不上的各种原因，每一种都真的做一次
#   make play-halt                  不用 OpenOCD：照 play/halt.txt 扫描，翻译写到 build/halt.log，波形写到 build/forever.vcd
#   make proofs                     全部形式验证，打印一张表
RTL  = ../rtl
PKGS = ../../cpu/sys/rtl/sys_pkg.sv $(RTL)/mbus_pkg.sv
# 换上写错的版本：文件名里两个下划线前面的部分相同，就顶替
pick = $(foreach f,$(1),$(if $(filter $(basename $(notdir $(f)))__%,$(notdir $(SWAP))),$(SWAP),$(f)))

DTM  = $(call pick,$(RTL)/jtag_tap.sv $(RTL)/jtag_dtm.sv $(RTL)/dmi_cdc.sv)
DM   = $(call pick,$(RTL)/debug_sba.sv $(RTL)/debug_module.sv)
TOP  = $(PKGS) $(RTL)/dbg_sync2.sv $(DTM) $(DM) $(RTL)/jtag_debug.sv
BUS  = $(RTL)/mbus_ram.sv $(RTL)/mbus_rules.sv ../bus/tb/mbus_watch.sv ../bus/tb/mbus_lazy.sv

SESSIONS = first watch crash attach live ebreak
EX       = tap stops stuck peek bridge unwind

OWN_CHECK = 1
include ../../labs/common.mk
.PHONY: bugs clocks lint sessions fails check proofs synth

# 测试台里的同步器会抛硬币（tb/dbg_sync2.sv），顶替芯片里的那一份
sim-dtm: | $(B)
	$(call iv,$(IVFLAGS) -s tb_dtm -o $(B)/tb_dtm.vvp tb/dbg_sync2.sv $(DTM) tb/jtag_host.sv tb/tb_dtm.sv)
	$(call vv,$(B)/tb_dtm.vvp $(PLUS))

sim-dm: | $(B)
	$(call iv,$(IVFLAGS) -s tb_dm -o $(B)/tb_dm.vvp $(PKGS) $(DM) $(BUS) tb/fake_core.sv tb/tb_dm.sv)
	$(call vv,$(B)/tb_dm.vvp $(PLUS))

bugs: | $(B)
	@$(PY) bugs.py $(NAMES)

formal-%:
	@mkdir -p $(B)
	$(SBY) -f -d $(B)/fv_$*_$(or $(T),prove) fv/$*.sby $(or $(T),prove)

lint:
	$(VERILATOR) $(VLFLAGS) --top-module jtag_debug $(RTL)/lint.vlt $(TOP)

clocks: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(TOP); hierarchy -top jtag_debug; proc; flatten; setattr -set keep 1 t:\$$dff; synth -top jtag_debug; write_json $(B)/clocks.json"
	@$(PY) $(ROOT)/tools/cdccheck.py $(B)/clocks.json --top jtag_debug --waive waive/jtag_debug.txt --strict

synth: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(TOP); synth -top jtag_debug -flatten; tee -o $(B)/top.stat stat"
	@cat $(B)/top.stat

# ───────────────────────── 真的调试 ─────────────────────────
SET = $(if $(HW),hw="$(HW)") $(if $(SWAP),swap="$(SWAP)")
session-%:
	@$(PY) session.py $* $(SET) $(SHOW)
live-%:
	@$(PY) session.py --live $* $(SET)
sessions:
	@for s in $(SESSIONS); do $(PY) session.py $$s --check || exit 1; done
fails:
	@$(PY) fails.py
proofs:
	@$(PY) proofs.py
play-%: | $(B)
	@rm -f $(B)/$*.log
	@$(MAKE) -s -C .. vcd-forever B=debug/build HW=-GHAS_JTAG=1 PLUS="--jtag-play debug/play/$*.txt --jtag-log debug/build/$*.log --max 20000" > $(B)/play.log 2>&1; test -s $(B)/$*.log || { cat $(B)/play.log; false; }
	@cat $(B)/$*.log

# ───────────────────────── 练习 ─────────────────────────
# 读者改 ex/ 里的文件；SOL=1 检查 sol/ 里的参考答案
SOC = $(MAKE) -s -C .. B=debug/build
ex-tap: | $(B)
	$(call iv,$(IVFLAGS) -s tb_dtm -o $(B)/ex_tap.vvp tb/dbg_sync2.sv $(EXDIR)/tap.sv $(RTL)/jtag_dtm.sv $(RTL)/dmi_cdc.sv tb/jtag_host.sv tb/tb_dtm.sv)
	$(call vv,$(B)/ex_tap.vvp)
ex-bridge: | $(B)
	$(call iv,$(IVFLAGS) -s tb_dtm -o $(B)/ex_bridge.vvp tb/dbg_sync2.sv $(RTL)/jtag_tap.sv $(RTL)/jtag_dtm.sv $(EXDIR)/bridge.sv tb/jtag_host.sv tb/tb_dtm.sv)
	$(call vv,$(B)/ex_bridge.vvp)
ex-stops ex-unwind: ex-%: | $(B)
	@cp $(EXDIR)/$*$(if $(filter stops,$*),.gdb,.S) $(B)/
	@$(PY) session.py ex/$*.session --check
ex-stuck: | $(B)
	@$(SOC) run-ex_stuck APP=debug/$(EXDIR)/stuck.c OPT=-Og PLUS="--max 2M --expect debug/ex/stuck.txt" && echo "PASS  练习 stuck"
ex-peek: | $(B)
	@$(SOC) run-ex_vault APP=debug/ex/vault.c HW=-GHAS_JTAG=1 PLUS="--max 200K --jtag-play debug/$(EXDIR)/peek.txt --jtag-log debug/build/peek.log --expect debug/ex/vault.txt" \
	  && echo "PASS  练习 peek" || { cat $(B)/peek.log; false; }
# 练习 stuck：板子上已经在跑它，直接连上去看
live-stuck:
	@$(PY) session.py --live stuck board=stuck make="APP=debug/ex/stuck.c OPT=-Og"

check: sim-dtm sim-dm bugs lint clocks sessions solutions
	@echo "CHECK PASS：debug"
