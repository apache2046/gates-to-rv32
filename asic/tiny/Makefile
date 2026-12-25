# asic/tiny/ —— 项目：一颗自己的小芯片，放进 Tiny Tapeout 的一格
#   make new TOPIC=music TOP=tt_um_你的名字_项目名      新建 ex/mychip/；TOPIC：music spimac vga counter
#   make test          RTL 测试
#   make screen UI=0E  VGA 的项目：接一台假的显示器，把画面存成图片；UI 是八个输入脚；make movie 存一段动画
#   make wav           音乐盒：把测试时录下的声音存成 WAV
#   make mutate        往 RTL 里各改坏一处（N=10 处），看测试抓不抓得住；SKIP=测试名 假装没有写那个测试
#   make harden        做成版图
#   make report        sign-off 的数字；make cells 谁占地方；make path 最慢的路径；make view 在浏览器里看版图；make pic 画一张图
#   make check         交出去之前能自己查的：引脚、大小、层、名字、说明
#   make gates         用做完版图的网表把测试再跑一遍；make equiv 证明这份网表和 RTL 等价
#   make accept        验收：上面几样从头到尾做一遍，逐条打勾
#   make spi-wave      SPI 乘加器的参考设计：三条命令的波形，build/spi.vcd
#   make prove         参考项目：用形式验证证明招牌永远不会跑到屏幕外面
#   make grade-mychip  交卷：对 ex/mychip/ 做一遍验收，记下结果
# 上面这些默认对 ex/mychip/ 做。换一个项目用 P=目录，例如 make accept P=bounce（参考项目）。
# J=4  占用几个核
ROOT := ../..
PY   ?= python3 -B
SHELL := /usr/bin/env bash
export PATH := $(abspath $(ROOT))/.tools/oss-cad-suite/bin:$(PATH)
T    := $(ROOT)/tools
P    ?= ex/mychip
N    ?= 10
J    ?= 4
UI   ?= 00
NAME  = $(notdir $(patsubst %/,%,$(P)))

.PHONY: help new test screen movie wav spi-wave pics mutate harden report cells path equiv view pic check gates accept prove clean ex-mychip

help:
	@sed -n 's/^#//p' Makefile

new:
	@$(PY) $(T)/gds_tt.py new $(P) --topic $(or $(TOPIC),music) $(if $(TOP),--top $(TOP))

test:
	@$(PY) $(T)/gds_tt.py test $(P)

screen:
	@$(PY) $(T)/gds_vga.py $(P) --ui $(UI)

movie:
	@$(PY) $(T)/gds_vga.py $(P) --ui $(UI) --movie 150

wav:
	@$(PY) $(T)/gds_tt.py wav $(P)

SPI := sol/spimac
spi-wave: | build
	@iverilog -g2012 -Wall -Wno-timescale -s tb_wave -o build/spi.vvp $(SPI)/src/project.v $(SPI)/src/spimac.sv $(SPI)/test/tb_wave.sv
	@vvp -n build/spi.vvp

build:
	@mkdir -p build

# 页面里的两张画面：都是假显示器从 RTL 仿真里看到的
pics:
	@$(PY) $(T)/gds_vga.py bounce --ui 00,01,02,03 --frame 90 --out asic/tiny/pics/bounce_four.png
	@$(PY) $(T)/gds_vga.py bounce --ui 0E --movie 160 --out asic/tiny/pics/bounce_movie.png

gates:
	@$(PY) $(T)/gds_tt.py test $(P) gates

mutate:
	@$(PY) $(T)/gds_tt.py mutate $(P) --n $(N) --jobs $(J) $(if $(SKIP),--skip $(SKIP))

harden:
	@$(PY) $(T)/gds_tt.py harden $(P) --jobs $(J)

check:
	@$(PY) $(T)/gds_tt.py check $(P)

accept:
	@$(PY) $(T)/gds_tt.py accept $(P) --n $(N) --jobs $(J)

report:
	@$(PY) $(T)/gds_report.py signoff $(NAME)

cells:
	@$(PY) $(T)/gds_report.py cells $(NAME)

path:
	@$(PY) $(T)/gds_report.py path $(NAME)

equiv:
	@$(PY) $(T)/gds_equiv.py $(P)

view:
	@$(PY) $(T)/gds_view.py $(NAME)

pic:
	@$(PY) $(T)/gds_pics.py $(NAME)

prove: | build
	@cd bounce/formal && sby -f --prefix ../../build/fv_bounce bounce.sby

ex-mychip:
	@$(PY) $(T)/gds_tt.py accept $(if $(SOL),bounce,ex/mychip) --n $(if $(SOL),6,$(N)) --jobs $(J)

clean:
	rm -rf build

# make grade-名字：检查一道练习，记下结果；make reset-名字：把骨架恢复成最初的样子
include $(ROOT)/tools/grade.mk
