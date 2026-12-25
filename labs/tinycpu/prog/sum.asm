# 1 + 2 + … + 10
        set r0, 10          # 加到几为止
        set r1, 0           # 正在加的数
        set r2, 0           # 和
        set r3, 1           # 常数 1
loop:   add r1, r1, r3      # 下一个数
        add r2, r2, r1      # 加进和里
        jne r1, loop        # 还不是 10，再来一圈
        out r2
stop:   jne r3, stop        # 跳到自己：停机
