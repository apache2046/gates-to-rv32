# pcb/g1/ —— 小电脑 G1 的整块板：90 x 70 mm，四层，133 个要焊的器件。做板的程序在 ../flow/，这里只有这块板的描述
#   make sch               原理图：画图、ERC、和描述逐只引脚对照、插图
#   make pcb               电路板：摆放、布线、铺铜、DRC、给工厂的文件、图；STEPS=finish,drc 只做其中几步
#   make route           * 只布线，从 out/ 里的 board.json 开始，约一分钟
#   make view            * 把布线画成 build/view.svg，用浏览器打开；BOX="35 38 60 60" 放大一块（毫米），RATS=1 画飞线
#   make boot            * 通电：KiCad 的网表变成 SystemVerilog，一步一步开机，一两分钟
#                          SWAP="U2.2 U2.5" 接反两只引脚，WITHOUT=R18 漏焊，CUT=U6.3 一只脚没焊上，
#                          CHIP=c 换成自己的芯片（慢五六倍）
#   make full            * 完整的剧情：每一只引脚都用一遍，约四分钟；CHIP=c 换成自己的芯片，二十多分钟
#   make breaks          * 故意焊错五块板：每一块都要停在该停的那一步，并且说出该看哪几个器件
#   make bodies          * 重写 out/bodies.json：每个器件一个简单的身体，画三维图用
#   make out             * 把 build/ 里的结果收到 out/
#   make same              从头重做一遍，看是不是和 out/ 里的一个字节也不差
#   make check           * 自检：out/ 里的板子重新布线、查间距和连通、对采购清单、对插座的图纸，再通电，再试焊错的板，约五分钟
#   make clean             删掉 build/
#
# 打 * 的不需要 KiCad；通电要有 RISC-V 编译器（python3 tools/setup.py --riscv）。
PY   ?= python3 -B
FLOW  = ../flow
CHIP ?= f

.PHONY: help sch pcb route view boot full breaks bodies out same check clean

help:
	@sed -n 's/^#//p' Makefile

sch:
	@$(PY) $(FLOW)/sch.py g1.py

pcb:
	@$(PY) $(FLOW)/pcb.py g1.py $(if $(STEPS),--only $(STEPS))

route:
	@$(PY) $(FLOW)/pcb.py g1.py --only route --from-out

view:
	@$(PY) $(FLOW)/view.py g1.py $(if $(BOX),--box $(BOX)) $(if $(RATS),--rats)

boot:
	@$(PY) boot.py --chip $(CHIP) $(if $(SWAP),--swap $(SWAP)) \
	    $(if $(WITHOUT),--without $(WITHOUT)) $(if $(CUT),--cut $(CUT))

full:
	@$(PY) boot.py --full --chip $(CHIP)

breaks:
	@$(PY) tests/breaks.py

bodies:
	@$(PY) bodies.py

out:
	@$(PY) $(FLOW)/publish.py g1.py

same: sch pcb
	@$(PY) $(FLOW)/publish.py g1.py --check

check:
	@$(PY) tests/board.py
	@$(PY) tests/breaks.py

clean:
	rm -rf build
