# 给 GDB 加一条命令 before-trap：回到出异常的那一刻。用法：source trap.gdb，然后 before-trap
#   sw/lib/trap.S 一进来就把 16 个寄存器存进栈里，再去叫 C 函数。GDB 不知道这件事，所以 backtrace 走到 trap_entry 就断了。
#   这里照 trap.S 里的次序把它们一个一个搬回寄存器，sp 退回去 64 字节，pc 换成 mepc。
#   只用来看：寄存器都改过了，之后不要再 continue。
define before-trap
  select-frame function trap_entry
  set $saved = (unsigned *)$sp
  select-frame level 0
  set $ra = $saved[0]
  set $t0 = $saved[1]
  set $t1 = $saved[2]
  set $t2 = $saved[3]
  set $a0 = $saved[4]
  set $a1 = $saved[5]
  set $a2 = $saved[6]
  set $a3 = $saved[7]
  set $a4 = $saved[8]
  set $a5 = $saved[9]
  set $a6 = $saved[10]
  set $a7 = $saved[11]
  set $t3 = $saved[12]
  set $t4 = $saved[13]
  set $t5 = $saved[14]
  set $t6 = $saved[15]
  set $sp = $saved + 16
  set $pc = $mepc
  frame
end
document before-trap
回到出异常的那一刻：把 trap.S 存在栈里的寄存器搬回来。之后不要再 continue。
end
