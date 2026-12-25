# cpu/bench/ —— 量性能用的程序（大地图，裸机）。CoreMark、Dhrystone 是原样的第三方源文件，来历见各自的 SOURCE.txt；
# 其余是我们写的小核心，每个只突出一种情形，并且自己检查算出来的结果。
#
#   make all                编译全部，产物在 build/<指令集>/<名字>.elf      I=rv32im 换一种指令集（默认 rv32imac）
#   make check              编译，并在 ISS 上各跑一遍：每个程序自己判断对错
#   make list               有哪些程序，各测什么
#   make coremark-check     核对 CoreMark 的源文件和官方给的校验值一致（改过就不许叫 CoreMark）
#   make clean
# P="sort crc" 只做这几个程序。在处理器上运行：make -C ../sys sim P=../bench/build/rv32imac/sort.elf A="--lat 10 --perf"
SHELL := /usr/bin/env bash
PY    ?= python3 -B
I     ?= rv32imac
P     ?=

.PHONY: help all check list coremark-check clean
help:
	@sed -n '2,10p' Makefile

all:
	$(PY) build.py --isa $(I) $(P)

check: coremark-check
	$(PY) build.py --check --isa $(I) $(P)

list:
	$(PY) build.py --list

coremark-check:
	$(PY) build.py --verify

clean:
	rm -rf build
