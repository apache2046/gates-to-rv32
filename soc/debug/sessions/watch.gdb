# 谁改了 Margaret 的分数？盯住这个变量，等它变
# elf: scores
# expect: New value = 1024
target extended-remote localhost:3333
load
break set_name
continue
delete
watch board[1].score
continue
delete
set can-use-hw-watchpoints 0
watch board[1].score
continue
backtrace
print i
print &p->name[8]
print &p->score
print/x 1234
print/x 1024
