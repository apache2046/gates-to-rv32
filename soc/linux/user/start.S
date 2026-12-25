# start.S —— 用户程序的第一条指令。内核把程序装好以后跳到这里，栈顶依次放着 argc、argv[0]、argv[1] …、0。
    .globl  _start
_start:
    lw      a0, 0(sp)               # main(argc, argv)
    addi    a1, sp, 4
    andi    sp, sp, -16             # 调用约定要求 sp 是 16 的倍数
    call    main
    li      a7, 93                  # exit(main 的返回值)
    ecall
