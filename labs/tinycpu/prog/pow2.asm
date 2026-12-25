# 1 2 4 8 … 128：每一圈翻一倍，翻到 256 时 8 位放不下，剩下 0，正好等于 r0
        set r0, 0
        set r1, 1
loop:   out r1
        add r1, r1, r1      # 自己加自己
        jne r1, loop
        set r1, 1           # 换一个和 r0 不相等的数，好停机
stop:   jne r1, stop
