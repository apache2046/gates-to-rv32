# 12 × 13，直着加：头两个 13 一次加好，再加 10 次
        set r0, 0
        set r1, 13
        add r2, r1, r1      # 2 个 13
        add r2, r2, r1      # 3
        add r2, r2, r1      # 4
        add r2, r2, r1      # 5
        add r2, r2, r1      # 6
        add r2, r2, r1      # 7
        add r2, r2, r1      # 8
        add r2, r2, r1      # 9
        add r2, r2, r1      # 10
        add r2, r2, r1      # 11
        add r2, r2, r1      # 12 个 13
        out r2
stop:   jne r1, stop
