# 几条 fence。单独一颗核、没有别的主设备时，它应当什么也不做
    li    gp, 1
    li    a0, 0x400
    li    a4, 0x77
    fence                       # 平常的写法
    lw    a5, 0(a0)
    fence rw, rw
    .word 0x0ff0070f            # fence，但是 rd 字段写着 a4：规范说要忽略它
    mv    a6, a4                # 还应当是 0x77
    ebreak
