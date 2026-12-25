# 一个逻辑单元里有什么：从代码一直追到位流。芯片用 iCE40 HX1K，因为 Project IceStorm 把它的每一位都弄清楚了
#   make lut                  综合 lut_demo.sv，打印每张查找表的真值表
#   make tile                 布局布线，生成位流，打印用到的逻辑块里各位是什么
#   make back                 从位流读回 Verilog，和源代码一起仿真；FLIP=1 先把位流改错一位
#   make route NET=step[9]    一根信号在芯片上真实走过的路（用 ../style/tone.sv，芯片 iCE40 UP5K）
#   make chips                几种芯片的平面图：各有多少种格子
#   make check                全部
OWN_CHECK = 1
include ../../labs/common.mk
.PHONY: lut tile bits back route chips check

$(B)/lut_demo.json: lut_demo.sv | $(B)
	@$(YOSYS) -q -p "read_verilog -sv lut_demo.sv; synth_ice40 -top lut_demo -json $@"

# 种子 2 碰巧把两个单元放进了同一个逻辑块，好看一些；换成别的，位置和真值表的次序会变，功能不变
$(B)/lut_demo.asc: $(B)/lut_demo.json lut_demo.pcf
	@nextpnr-ice40 --hx1k --package tq144 --json $< --pcf lut_demo.pcf --asc $@ --seed $(or $(SEED),2) --quiet

lut: $(B)/lut_demo.json
	@$(PY) show.py luts $<

tile: $(B)/lut_demo.asc
	@$(PY) show.py tile $<

bits: $(B)/lut_demo.asc
	@$(PY) show.py bits $< --json

# asc 是位流的文本写法；icepack 把它打包成真正下载的二进制文件
back: $(B)/lut_demo.asc
	@cp $< $(B)/pack.asc
	@$(if $(FLIP),$(PY) show.py flip $(B)/pack.asc,true)
	@icepack $(B)/pack.asc $(B)/lut_demo.bin
	@iceunpack $(B)/lut_demo.bin $(B)/back.asc
	@icebox_vlog -p lut_demo.pcf -s $(B)/back.asc > $(B)/back.v
	@$(PY) show.py tidy $(B)/back.v
	@grep -E "LUT|FF" $(B)/back.v
	@$(IVERILOG) -g2012 -s tb_back -o $(B)/back.vvp lut_demo.sv $(B)/back.v tb_back.sv
	@$(VVP) -n $(B)/back.vvp | tee $(B)/back.out; grep -q "^PASS" $(B)/back.out && ! grep -q FAIL $(B)/back.out

NET ?= step[9]
route: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv ../style/tone.sv; synth_ice40 -device u -dsp -top tone -json $(B)/tone.json"
	@ROUTE_OUT=$(B)/route.json nextpnr-ice40 --up5k --package sg48 --json $(B)/tone.json --pcf-allow-unconstrained --seed 1 --post-route route_dump.py --write $(B)/placed.json --quiet > $(B)/route.log 2>&1 || { cat $(B)/route.log; exit 1; }
	@$(PY) route.py $(B)/route.json "$(NET)"

chips:
	@$(PY) chips.py

check: lut tile back route chips
	@if $(MAKE) -s back FLIP=1 > $(B)/flip.log 2>&1; then echo "FAIL  位流改错了一位，测试台没有发现"; exit 1; else grep -q "^FAIL" $(B)/flip.log && sed -n 's/^FAIL/抓住 /p' $(B)/flip.log; fi
	@echo "CHECK PASS：fpga/cell"
