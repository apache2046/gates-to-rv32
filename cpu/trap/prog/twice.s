# 两条都有错的指令挨在一起：前一条到 MEM 段才看得出来，后一条在 ID 段就看得出来。
# trap 只该进一次，为的是前一条。handler 看一眼 mstatus：MPIE 应当是 1，因为进来之前中断是开着的
        la    t0, handler
        csrw  mtvec, t0
        csrsi mstatus, 8           # MIE = 1
        la    t2, buf
        lw    a1, 1(t2)            # 地址没对齐
        .word 0xFFFFFFFF           # 非法指令
        ebreak

handler:
        csrr  a0, mstatus          # 0x1880：MPP = 11，MPIE = 1，MIE = 0
        csrr  a1, mcause           # 4
        ebreak

        .data
buf:    .word 0, 0
