# SystemVerilog × RV32 自学教程 —— 顶层入口
#
#   make setup     把开源工具装进 .tools/，不改动系统（更多工具见 python3 tools/setup.py --help）
#   make doctor    逐个启动工具，打印版本
#   make progress  看自己的练习进度
#   make labs      把第一到第四篇的实验全部跑一遍
#   make check     全书回归：实验、练习、处理器、片上系统、FPGA 和芯片流程（QUICK=1 跳过耗时的几项）
#   make book      重新生成教程网页（index.html 与 book/）
PYTHON ?= python3

.PHONY: help setup doctor progress labs check book clean
help:
	@sed -n '2,9p' Makefile

setup:
	$(PYTHON) tools/setup.py

doctor:
	@$(PYTHON) tools/doctor.py

progress:
	@$(PYTHON) tools/grade.py

labs:
	$(PYTHON) -B tools/check_all.py labs

check:
	$(PYTHON) -B tools/check_all.py $(if $(QUICK),--quick,)

book:
	$(PYTHON) -B tools/book/build.py

clean:
	$(PYTHON) -B tools/check_all.py --clean
