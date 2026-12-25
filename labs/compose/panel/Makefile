# 灯控器。在这个目录里运行：
#   make test     仿真，灯数取 1、4、16 各跑一遍
#   make lint     Verilator 静态检查，灯数取两头各查一遍，一条警告也不许有
#   make style    slang-tidy 检查名字和写法，规矩写在 lint/style.conf
#   make synth    Yosys 综合，出一条警告就算失败；打印用了多少触发器和单元
#   make ci       上面四样依次做一遍。提交之前跑它，自动构建跑的也是它
# 要增减设计文件，只改 panel.f。

SHELL := /usr/bin/env bash
# 课程的工具放在 .tools/ 里；把这个目录搬到别处、工具已经在 PATH 里的话，下面这一行可以删掉
export PATH := $(abspath ../../../.tools/oss-cad-suite/bin):$(PATH)

TOP := panel
SRC := $(shell sed -e 's/\#.*//' panel.f)
TB  := tb/tb_panel.sv
B   := build

.PHONY: test lint style synth ci clean
ci: lint style test synth
	@echo "CI PASS：$(TOP)"

$(B):
	@mkdir -p $(B)

# 每种灯数编译一次，跑一次。测试台自己判对错，出错时退出码不是 0，make 就停在那里
test: $(addprefix test-,1 4 16)
test-%: | $(B)
	@iverilog -g2012 -Wall -Wno-timescale -s tb_$(TOP) -P tb_$(TOP).N=$* -o $(B)/$*.vvp -f panel.f $(TB) 2> $(B)/$*.log || (cat $(B)/$*.log; false)
	@vvp -n $(B)/$*.vvp | grep -E "PASS|FAIL|应当|号灯"; exit $${PIPESTATUS[0]}

lint: $(addprefix lint-,1 16)
lint-%:
	verilator --lint-only -Wall -Wno-DECLFILENAME --quiet --top-module $(TOP) -GN_LAMP=$* lint/waive.vlt -f panel.f

# slang-tidy 有意见时退出码也是 0，所以自己看它的输出里有没有 warning
style: | $(B)
	@slang-tidy --config-file lint/style.conf --top $(TOP) -f panel.f > $(B)/style.log || (cat $(B)/style.log; false)
	@if grep "warning:" $(B)/style.log; then echo "FAIL  style"; exit 1; else echo "PASS  style：$$(grep -c PASS $(B)/style.log) 条规矩"; fi

# -e . 的意思是：随便哪条警告，都当成错误
synth: | $(B)
	yosys -q -e . -p "read_verilog -sv $(SRC); synth -top $(TOP) -flatten; \
	                  check -assert; tee -q -o $(B)/stat.txt stat"
	@grep -E " cells$$" $(B)/stat.txt

clean:
	rm -rf $(B)
