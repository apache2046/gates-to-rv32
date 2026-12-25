# 用 GDB 调试（测试台、剧本、练习在 debug/ 里）。三个终端，各开一样：
#   make board                 一块空板子：RAM 里只有一条“原地打转”，在 127.0.0.1:9824 等调试器
#   make openocd               OpenOCD：连上板子，在 127.0.0.1:3333 等 GDB
#   make gdb-scores            编译 sw/apps/scores，用 GDB 打开它，连上去
#   make board-forever         板子上已经在跑一个程序          HW=、SWAP=、PLUS= 和 run-NAME 的一样
# 处理器停着的时候一条指令也不做，所以 --stuck、--max 都放到很大
BOARD = sim=`$(PY) sim/build.py -GHAS_JTAG=1 $(addprefix --swap ,$(SWAP)) $(RAMARG) $(HW)` && $$sim --jtag 9824 --stuck 1000000000000 --max 1000000000000 $(PLUS)
.PHONY: board openocd
board:
	@$(BOARD) debug/park.hex
board-%: elf-%
	@$(BOARD) $(B)/$*.elf
openocd:
	openocd -f debug/openocd.cfg
gdb-%: elf-%
	$(CROSS)gdb -q $(B)/$*.elf -ex "target extended-remote localhost:3333"
