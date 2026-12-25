# 启动 Linux 那一章（linux/）放在这里的规则。内核、设备树、checkpoint 都在 linux/Makefile 里。
#   make run-two LOCKSTEP=1           两个线程往同一个计数器里加，三种加法各来一遍
#   make run-two HW=-GA_EXT=0         同一个程序，处理器没有 A 扩展
TWO            = linux/two/threads.c linux/two/switch.S
LIBSRC_two     = $(filter-out %/trap.S %/irq.c %/syscalls.c,$(wildcard sw/lib/*.S sw/lib/*.c))
SRC_two        = linux/two/two.c $(TWO)
SRC_addunless  = linux/$(if $(SOL),sol,ex)/addunless.S linux/ex/t_addunless.c $(TWO)
LIBSRC_addunless = $(LIBSRC_two)

# 普通的加法一定丢，后两种一定不丢；丢了多少和处理器的时序有关，不比较
CHECKS    += linux-two
.PHONY: linux-two
linux-two:
	@$(MAKE) -s run-two LOCKSTEP=1 PLUS="--max 20M" > $(B)/check_two.log 2>&1 && grep -q "^lw addi sw  [ 0-9]* [1-9][0-9]* " $(B)/check_two.log \
	  && grep -q "^amoadd.w    40000      0 " $(B)/check_two.log && grep -q "^lr.w sc.w   40000      0 .* [1-9][0-9]*$$" $(B)/check_two.log \
	  && echo "PASS  two，逐条对照" || { cat $(B)/check_two.log; echo "FAIL  two"; exit 1; }
