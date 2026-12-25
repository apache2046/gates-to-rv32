# 网页《RV32 实验台》里的程序：示例 *.s，练习的骨架 ex/*.s，参考答案 sol/*.s
#   make run-fib       汇编 fib.s，在命令行的模拟器里运行，打印停机时的寄存器；trace-fib 打印每一条指令
#   make check         实验台和指令卡都核对一遍：和 rvasm.py、rvsim.py、处理器的 RTL 逐项对照
#                      （这里跑的是快的一档；全部：python3 ../../tools/test_playground.py）
OWN_CHECK = 1
include ../common.mk

run-% trace-%: | $(B)
	@$(PY) $(ROOT)/tools/rvasm.py $*.s -o $(B)/$*.hex
	$(PY) $(ROOT)/tools/rvsim.py $(B)/$*.hex $(if $(filter trace-%,$@),--trace,--regs)

check:
	$(PY) $(ROOT)/tools/test_playground.py --quick || [ $$? -eq 3 ]          # 3：没有 node，跳过
	$(PY) $(ROOT)/tools/isacards.py --check
	@echo "CHECK PASS：playground"
