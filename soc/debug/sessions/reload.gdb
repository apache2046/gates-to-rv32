# 先 load 再复位：还留在 D-cache 里的那部分程序，一复位就没了
# GDB 记得自己写过的代码，问它看不出来；绕过它，直接问 OpenOCD
# elf: scores
target extended-remote localhost:3333
load
eval "monitor mdw %#x 4", &total
monitor reset halt
eval "monitor mdw %#x 4", &total
