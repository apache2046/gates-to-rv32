# cpu/tests/ —— 指令测试：官方的 riscv-tests，加上课程自己写的几个
#   make            在 C++ 模拟器上把 hex/ 里的全部测试跑一遍
#   make py         在 Python 模拟器上跑（慢一些）
#   make check      两个模拟器都跑；有 RISC-V 编译器的话，再检查 hex/ 和源文件是否一致
#   make hex        从源文件重新生成 hex/（要有 RISC-V 编译器，见 tools/setup_riscv.py）
#   make fresh      检查 hex/ 和源文件是否一致，不修改任何文件
# 在处理器的 RTL 上跑：见 tools/rvtests.py 开头的说明
PY ?= python3 -B
ROOT := $(abspath ../..)

all:
	@$(MAKE) -s -C $(ROOT)/iss all
	$(PY) $(ROOT)/tools/rvtests.py --iss

py:
	$(PY) $(ROOT)/tools/rvtests.py --py

hex:
	$(PY) build.py

fresh:
	$(PY) build.py --check

check: all py
	@if $(PY) $(ROOT)/tools/setup_riscv.py --check > /dev/null; then $(PY) build.py --check; \
	 else echo "没有装课程的 RISC-V 编译器，跳过 make fresh"; fi

.PHONY: all py hex fresh check
