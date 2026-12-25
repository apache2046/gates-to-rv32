# 第三步的小程序：有了 add，就能造出大于 15 的数
        set r1, 9
        set r2, 15
        add r3, r1, r2      # 9 + 15
        add r3, r3, r3      # 自己加自己，翻一倍
        add r3, r3, r1
