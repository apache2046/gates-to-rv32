# 第一次：连上，装程序，断点，看看是谁叫的它，走几步，改一个变量和一个寄存器
# elf: scores
# expect: Value returned is $4 = 2104
# expect: total 2104
target extended-remote localhost:3333
load
break total
continue
backtrace
print board
next
next
info locals
print $pc
print n
info registers a0 a1 a2
set variable board[1].score = 1234
set variable $a1 = 2
finish
break exit
continue
