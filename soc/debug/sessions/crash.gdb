# 程序已经死了：没有输出，也不结束。连上去，看它是怎么死的
# board: lost
# after: 0.3
# expect: next = 0x0
target extended-remote localhost:3333
backtrace
print $mcause
print/x $mtval
source trap.gdb
before-trap
backtrace
info locals
print s
print station
print museum
print harbour
