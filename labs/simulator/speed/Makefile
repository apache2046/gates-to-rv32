# 量仿真速度和波形文件的大小。数字和电脑有关，慢的一两分钟才跑得完
#   make rate      每秒能仿真多少个周期：minisim、Icarus、Verilator，两种大小，忙和闲
#   make total     把编译的时间也算上，跑多长才划算
#   make dump      记波形让文件多大、仿真慢多少；VCD 和 FST 对比
OWN_CHECK = 1
include ../../common.mk

rate total: | $(B)
	@$(PY) speed.py $@

dump: | $(B)
	@$(PY) dump.py

check: dump
