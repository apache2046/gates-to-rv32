# switch (op) { case 0: r = a + b; break;  case 1: r = a - b; break;
#               case 2: r = a & b; break;  default: r = 0; }
        li    a0, 12           # a
        li    a1, 10           # b
        li    a2, 1            # op
        li    t0, 3
        bgeu  a2, t0, other    # op 不是 0 – 2：去 default。按无符号数比，负数也会落到这里
        la    t1, table
        slli  t2, a2, 2        # 表里每一项 4 个字节
        add   t1, t1, t2
        lw    t1, 0(t1)        # 从表里取出这一支的地址
        jr    t1               # 跳到寄存器里的地址
case0:  add   a3, a0, a1
        j     end              # break
case1:  sub   a3, a0, a1
        j     end
case2:  and   a3, a0, a1
        j     end
other:  li    a3, 0
end:    ebreak

        .data
table:  .word case0, case1, case2      # 跳转表：存的是三个地址
