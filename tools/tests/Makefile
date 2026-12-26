# tools/tests/ —— 课程工具自己的测试
#   make check      全部跑一遍（汇编器、Python 模拟器、随机程序、覆盖统计、退休记录的核对、下载、网页部件里的算法）
#   make rvasm      只跑一个：rvasm、rvsim、rvgen、rvcheck、rvfetch、models
#   make sail       拿 RISC-V 官方的 Sail 模型核对两个模拟器（先 python3 tools/rv_sail.py --install）
#   make mutate     故意改错 iss 的源代码，看上面那种核对抓不抓得住（要几分钟）
#   make widgets    把网页里每个交互部件随机操作一百多次，看会不会坏；再把每个滑块拧到头，看版面会不会乱（要有 Chrome，几分钟）
#   make scenes     三维图：文件、文字的位置，再把每个能转动的模型随机转动、拆开、开关图层（要有 Chrome）
#   make linux      在 iss 上启动 Linux，执行几条命令，关机；再用逐条对照类核对启动过程的五千万条指令
PY    ?= python3 -B
TESTS := rvasm rvsim rvgen rvcheck rvfetch models

check: $(TESTS)
	@echo "PASS  tools/tests：$(words $(TESTS)) 个测试全部通过"

$(TESTS): iss
	@$(PY) test_$@.py

iss:
	@$(MAKE) -s -C ../../iss all

sail: iss
	@$(MAKE) -s -C ../../iss build/test_lockstep
	@$(PY) ../rv_crosscheck.py

widgets:
	@$(PY) test_widgets.py
	@$(PY) test_corners.py

scenes:
	@$(PY) test_scenes.py

mutate: iss
	@$(MAKE) -s -C ../../iss build/test_lockstep
	@$(PY) ../rv_crosscheck.py --mutate

linux: iss
	@$(MAKE) -s -C ../../iss build/test_lockstep
	@mkdir -p ../../build
	@$(PY) ../setup_linux.py --boot --flat ../../build/linux.bin
	@../../iss/build/test_lockstep long ../../build/linux.bin 0x80400000 50000000
	@rm -f ../../build/linux.bin

.PHONY: check $(TESTS) iss sail mutate linux widgets scenes
