# 12 × 13 = 4 × 13 + 8 × 13：自己加自己就是翻倍，不用转圈
        set r1, 13
        add r1, r1, r1      # 2 × 13
        add r1, r1, r1      # 4 × 13
        add r2, r1, r1      # 8 × 13
        add r2, r2, r1      # 12 × 13
        out r2
        set r0, 0
stop:   jne r2, stop
