# labs/capstone：毕业设计动手之前，先把一页需求写到能检查。
#
#   make ex-spec                 检查 ex/spec.txt；加 SOL=1 看参考的那一份（SDRAM 控制器）
#   make spec FILE=~/my/spec.txt 检查放在别处的一份
#   make check                   检查这个检查器自己：好的那份要过，坏的那份要被挑出来
ROOT  := $(abspath ../..)
PY    ?= python3 -B
FILE  ?= ex/spec.txt
.PHONY: help spec ex-spec solutions check clean
help:
	@sed -n '1,/^ROOT/p' Makefile | grep '^#'
spec:
	@$(PY) judge.py $(FILE)
ex-spec:
	@$(PY) judge.py $(if $(SOL),sol,ex)/spec.txt
solutions:
	@$(MAKE) -s ex-spec SOL=1
check: solutions
	@if $(PY) judge.py ex/spec.txt > /dev/null; then echo "FAIL  空话也通过了"; exit 1; else echo "PASS  空话被挑出来了"; fi
	@echo "CHECK PASS：labs/capstone"
clean:
include $(ROOT)/tools/grade.mk
