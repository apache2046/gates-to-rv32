# 自己写一块最小的 FPGA：16 个逻辑单元，632 个配置位。
#   make mini-cnt4            综合 → 打包成位流 → 装进小 FPGA，和 RTL 一起跑（还有 mini-seq101、mini-add3）
#   make mini-cnt4 FLIP=17    装之前把位流的第 17 位翻过来
#   make sweep-cnt4           把 256 个真值表位各翻一次，数一数哪些是真正用到的
#   make lint                 静态检查
#   make check                全部
OWN_CHECK = 1
include ../../labs/common.mk
CIRCUITS  = cnt4 seq101 add3
circuit   = $(if $(filter cnt4,$*),0,$(if $(filter seq101,$*),1,2))
.PHONY: lint check

# 只许剩下两种单元：四输入的查找表，最普通的触发器（使能、复位都折进查找表里）
bits-%: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $*.sv; synth -top $* -flatten -run :abc; \
	    dfflegalize -cell \$$_DFF_P_ 0; opt_expr; opt_merge; abc -lut 4; opt_lut; clean; write_json $(B)/$*.json"
	@$(PY) pack.py $(B)/$*.json $(B)/$*.bits

$(B)/tb_mini.vvp: tb_mini.sv mini_fpga.sv mini_cell.sv cnt4.sv seq101.sv add3.sv | $(B)
	@$(IVERILOG) $(IVFLAGS) -s tb_mini -o $@ $^ 2> $(B)/iv_mini.log; rc=$$?; grep -v "sorry: constant selects" $(B)/iv_mini.log; exit $$rc

mini-%: bits-% $(B)/tb_mini.vvp
	$(call vv,$(B)/tb_mini.vvp +bits=$(B)/$*.bits +circuit=$(circuit) $(if $(FLIP),+flip=$(FLIP)))
	@! grep -q "^FAIL" $(B)/vvp_$*.log

sweep-%: bits-% $(B)/tb_mini.vvp
	@$(VVP) -n $(B)/tb_mini.vvp +bits=$(B)/$*.bits +circuit=$(circuit) +sweep

lint:
	$(VERILATOR) $(VLFLAGS) --top-module mini_fpga mini_cell.sv mini_fpga.sv
	@for c in $(CIRCUITS); do $(VERILATOR) $(VLFLAGS) --top-module $$c $$c.sv || exit 1; done

# 翻一位真值表，测试台必须看得出来：检查测试台自己有没有用
check: lint $(addprefix mini-,$(CIRCUITS))
	@if $(MAKE) -s mini-cnt4 FLIP=0 > $(B)/flip.log 2>&1; then echo "FAIL  翻了一位居然没有发现"; exit 1; else grep -q "^FAIL" $(B)/flip.log && sed -n 's/^FAIL/抓住 /p' $(B)/flip.log; fi
	@echo "CHECK PASS：fpga/mini"
