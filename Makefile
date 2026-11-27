# SystemVerilog × RV32 实验室 —— 顶层入口
#
#   make setup     把开源 EDA 工具装进 .tools/（约 1.7 GB，不改动系统）
#   make doctor    检查每件工具能否启动
#   make labs      把前九章的实验全部跑一遍（仿真 + lint）
#   make check     全课程回归：实验、练习、三颗处理器、SoC、FPGA 流程（加 QUICK=1 跳过耗时的几项）
#   make book      重新生成教程网页（index.html 与 book/）
PYTHON ?= python3
LABS   := $(sort $(dir $(wildcard labs/c*/Makefile)))

.PHONY: help setup doctor labs check book clean
help:
	@sed -n '2,8p' Makefile

setup:
	$(PYTHON) tools/setup.py

doctor:
	@$(PYTHON) tools/doctor.py

labs:
	@for d in $(LABS); do echo "== $$d"; $(MAKE) -s -C $$d check || exit 1; done
	@echo "全部实验通过"

check:
	$(PYTHON) -B tools/check_labs.py $(if $(QUICK),--quick,)

book:
	$(PYTHON) tools/book/build.py

clean:
	@for d in $(LABS); do $(MAKE) -s -C $$d clean; done
	rm -rf build/cache build/sch
