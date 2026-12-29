# asic/hand/lib —— “手工打磨”这一篇的公共代码
#   make check       自检：搭网表、比功能、证明等价、算时序；装了版图工具的，再摆一次、布一次线、签核一次
# 别的目录这样用：python3 里先 sys.path.insert(0, ".../asic/hand/lib")，再 import cellnet、judge、pnr、place、signoff、record
# 每个文件开头的说明就是它的用法。
PY ?= python3 -B

.PHONY: help check clean
help:
	@sed -n '/^#/!q;s/^# \{0,1\}//p' Makefile

check:
	@$(PY) selftest.py

clean:
	rm -rf ../build
