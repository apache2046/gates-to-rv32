# pcb/flow/ —— 用程序画原理图和电路板：Python 写的描述 -> KiCad 10 -> 给工厂的文件
#   make board B=count4      全做一遍：原理图、仿真、摆放、布线、检查、生产文件、图。B 是 boards/ 里的名字
#   make sch B=count4        只做原理图：画图、ERC、和描述逐只引脚对照、插图
#   make sim B=count4      * 整块板的仿真；SWAP="U2.12 U2.13" 接反两只引脚，WITHOUT=R3 漏焊一个器件，
#                            CUT=U2.2 一只引脚虚焊
#   make pcb B=count4        只做电路板；STEPS=route,finish,drc 只做其中几步
#   make route B=core      * 只布线，从 out/ 里的 board.json 开始
#   make view B=core       * 把布线画成 build/core/view.svg，用浏览器打开；BOX="15 13 33 31" 放大一块（毫米），
#                            RATS=1 不画布好的线，画飞线：哪两只引脚该连，还没有连
#   make pins S=Memory_Flash:W25Q128JVS      一个符号的引脚在哪里，画图时用
#   make parts             * 重写 library/：KiCad 的库里没有的符号和封装
#   make out B=count4      * 把 build/ 里的结果收到 out/
#   make same B=count4       从头重做一遍，看是不是和 out/ 里的一个字节也不差
#   make check             * 自检：布线器、仿真、旋转、故意弄坏的板；没有 KiCad 就只做前两样
#   make breaks              把 count4 故意弄坏九次，看 ERC、对照、DRC 抓不抓得住
#   make orient              12 种朝向的换算；BREAK=1 故意算错一种
#   make stress B=core N=9 * 布线器的压力测试：器件随机挪动一点，布 N 次；X=--no-history 不记账
#   make clean               删掉 build/
#
# 打 * 的不需要 KiCad。别的没有 KiCad 10 就说一句话跳过；做好的结果在 out/ 里，可以直接看。
# KiCad 从 https://www.kicad.org 下载；装在别处就设 KICAD_CLI、KICAD_PYTHON、KICAD_SHARE（见 lib/kicad.py）。
PY ?= python3 -B
B  ?= count4
N  ?= 9

.PHONY: help board sch sim pcb route view pins parts out same check breaks orient stress clean

help:
	@sed -n 's/^#//p' Makefile

board: sch sim pcb

sch:
	@$(PY) sch.py $(B)

sim:
	@$(PY) sim.py $(B) $(if $(SWAP),--swap $(SWAP)) $(if $(WITHOUT),--without $(WITHOUT)) \
	    $(if $(CUT),--cut $(CUT))

pcb:
	@$(PY) pcb.py $(B) $(if $(STEPS),--only $(STEPS))

route:
	@$(PY) pcb.py $(B) --only route --from-out

view:
	@$(PY) view.py $(B) $(if $(BOX),--box $(BOX)) $(if $(RATS),--rats)

pins:
	@$(PY) pins.py $(S)

parts:
	@$(PY) own_parts.py

out:
	@$(PY) publish.py $(B)

same: board
	@$(PY) publish.py $(B) --check

check:
	@$(PY) tests/sims.py
	@$(PY) tests/router.py
	@$(PY) tests/orient.py
	@$(PY) tests/breaks.py

breaks:
	@$(PY) tests/breaks.py

orient:
	@$(PY) tests/orient.py $(if $(BREAK),--break)

stress:
	@$(PY) tests/stress.py $(B) -n $(N) $(X)

clean:
	rm -rf build
