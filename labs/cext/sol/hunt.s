# 用一个程序抓住四个错误：参考答案
    .option rvc
begin:
    .balign 4                  # 错误 1：对齐到一个字，先放一条短的，后面那条长的就横跨两个字
    c.nop
    lui  a0, 0x12345

    c.jal next                 # 错误 3：一条短的 jal，存进 ra 的应当是 pc + 2
next:

    li   sp, 0x80010000        # 错误 4：偏移 64 和 128 正好只差那两位，各放一个不同的数
    li   a1, 64
    li   a2, 128
    sw   a1, 64(sp)
    sw   a2, 128(sp)
    c.lwsp a3, 64(sp)

    la   t0, handler           # 错误 2：把一条长指令的前一半放在存储器的最后两个字节，跳过去
    csrw mtvec, t0
    li   s0, 0x800ffffe
    li   t1, 0x0513
    sh   t1, 0(s0)
    fence.i
    jr   s0
    .balign 4
handler:
    csrr t2, mtval             # 应当是 0x80100000
end:
    li   t0, 0x5555
    li   t1, 0x100000
    sw   t0, 0(t1)
stop:
    j    stop
