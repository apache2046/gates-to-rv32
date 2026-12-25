# 断点设在每一圈都要经过的地方。处理器放开之前要是没有清掉 I-cache，它取到的还是旧指令
#   python3 -B session.py stale                                                    好的处理器
#   python3 -B session.py stale swap=../cpu/sys/bugs/core_sys__resumeflush.sv      放开时不清 cache 的处理器
# 一连上就停（init、halt），这时程序还一次也没有调用过 printf
# board: forever
# sim: --jtag-wait
# openocd: -c "riscv set_mem_access sysbus abstract" -c init -c halt
# time: 60
target extended-remote localhost:3333
print n
break is_prime
break printf
continue
print $a1
