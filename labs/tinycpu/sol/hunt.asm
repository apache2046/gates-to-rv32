# 每一段专门针对一处平时用不到的地方
        set r0, 0
        set r1, 15
        add r2, r1, r1      # 30：目的寄存器和两个源寄存器都不同（抓 cpu_a）
        out r1              # r1 不许被改掉
        add r2, r2, r2      # 60
        add r2, r2, r2      # 120
        add r2, r2, r2      # 240：第 7 位是 1（抓 cpu_c）
        out r2
        jne r2, far         # 240 和 0 的低 4 位相同，但它们不相等（抓 cpu_b）
        out r0              # 该跳没有跳，才会走到这里
far:    jne r1, far
