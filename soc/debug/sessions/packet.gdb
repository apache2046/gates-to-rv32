# 看 GDB 和 OpenOCD 之间说了什么：打开 GDB 的 debug remote，再要一个变量
# elf: scores
target extended-remote localhost:3333
load
break total
continue
set debug remote 1
print/x board[1].score
set debug remote 0
