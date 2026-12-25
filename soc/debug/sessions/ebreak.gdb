# 断点到底是什么：GDB 把那里的指令换成了 ebreak。GDB 自己不说，绕过它，直接问 OpenOCD
# elf: scores
# expect: 9002
target extended-remote localhost:3333
load
set breakpoint always-inserted on
x/2i total
eval "monitor mdh %#x", &total
break total
x/2i total
eval "monitor mdh %#x", &total
continue
print ($dcsr >> 6) & 7
delete
eval "monitor mdh %#x", &total
