# 程序正跑着，中途连上去看一眼，再放它走。没有复位，也没有重新装程序
# board: forever
# after: 1
# expect: $6 = 1
target extended-remote localhost:3333
backtrace
print found
print latest
print $mcycle
set $before = found
detach
disconnect
shell sleep 2
target extended-remote localhost:3333
print found
print latest
print found > $before
