# 每样都用一下，结果和应当的对照。bugs.py --gdb 用它来看：有毛病的调试模块，GDB 用起来看不看得出来
# elf: scores
# time: 40
# expect: 1: pc = 0x80000000
# expect: 2: 870 3
# expect: 3: total = 2549
# expect: 4: Margaret
# expect: 5: 0x04 0x0400
# expect: 6: 1234
# expect: exit in section .text
target extended-remote localhost:3333
monitor reset halt
load
printf "1: pc = %#x\n", $pc
break total
continue
delete
next
next
next
printf "2: %d %d\n", sum, n
finish
printf "3: total = %d\n", $1
printf "4: %s\n", board[1].name
printf "5: 0x%02x 0x%04x\n", ((char *)&board[1].score)[1], *(short *)&board[1].score
set variable board[1].score = 1234
printf "6: %d\n", board[1].score
hbreak exit
continue
info symbol $pc
