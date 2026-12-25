// 课程自写的最小测试环境，用来替代上游 riscv-test-env 的 p/riscv_test.h。
// 目标 CPU：裸 RV32I 核，没有 CSR、没有陷阱。
//
// 约定：
//   * 平坦 RAM 从地址 0 开始，64 KiB；复位 PC = 0（_start 在地址 0）。
//   * 测试以 ebreak 结束。结束前 gp (x3, TESTNUM) 和 a0 被设好：
//       通过：gp == 1，a0 == 0
//       失败：gp == (失败用例号 << 1) | 1，a0 == gp
//             （TESTNUM == 0 时失败码为 0xFFFFFFFF）
//   * 不访问任何 CSR，不用 ecall / mret / unimp / fence。

#ifndef _COURSE_ENV_RISCV_TEST_H
#define _COURSE_ENV_RISCV_TEST_H

#define TESTNUM gp

//-----------------------------------------------------------------------
// 指令集选择宏：测试源文件里的 RVTEST_RV32U / RVTEST_RV64U。
// 上游用它们定义 init 宏；这里 init 为空，不做任何特权设置。
//-----------------------------------------------------------------------

#define RVTEST_RV32U                                                    \
  .macro init;                                                          \
  .endm

#define RVTEST_RV64U RVTEST_RV32U

//-----------------------------------------------------------------------
// 起始：_start 在 .text.init 的最前面（链接脚本把它放在地址 0）。
// 清零 x1..x31（含 gp，所以 TESTNUM 从 0 开始），然后直接进入测试主体。
//-----------------------------------------------------------------------

#define INIT_XREG                                                       \
  li x1, 0;   li x2, 0;   li x3, 0;   li x4, 0;                         \
  li x5, 0;   li x6, 0;   li x7, 0;   li x8, 0;                         \
  li x9, 0;   li x10, 0;  li x11, 0;  li x12, 0;                        \
  li x13, 0;  li x14, 0;  li x15, 0;  li x16, 0;                        \
  li x17, 0;  li x18, 0;  li x19, 0;  li x20, 0;                        \
  li x21, 0;  li x22, 0;  li x23, 0;  li x24, 0;                        \
  li x25, 0;  li x26, 0;  li x27, 0;  li x28, 0;                        \
  li x29, 0;  li x30, 0;  li x31, 0;

#define RVTEST_CODE_BEGIN                                               \
        .section .text.init;                                            \
        .align  2;                                                      \
        .globl _start;                                                  \
_start:                                                                 \
        INIT_XREG;                                                      \
        init;

//-----------------------------------------------------------------------
// 结束：正常情况下 RVTEST_PASS / RVTEST_FAIL 已经停机；
// 万一执行流越过测试末尾，这里再做一次保险的停机。
//-----------------------------------------------------------------------

#define RVTEST_CODE_END                                                 \
        ebreak;                                                         \
9:      j 9b;

//-----------------------------------------------------------------------
// 通过 / 失败
//-----------------------------------------------------------------------

#define RVTEST_PASS                                                     \
        li TESTNUM, 1;                                                  \
        li a0, 0;                                                       \
        ebreak;                                                         \
1:      j 1b

// TESTNUM == 0 时上游会死循环；这里改为给出 0xFFFFFFFF 的失败码并停机。
#define RVTEST_FAIL                                                     \
        beqz TESTNUM, 2f;                                               \
        sll TESTNUM, TESTNUM, 1;                                        \
        or TESTNUM, TESTNUM, 1;                                         \
        mv a0, TESTNUM;                                                 \
        ebreak;                                                         \
1:      j 1b;                                                           \
2:      li TESTNUM, -1;                                                 \
        mv a0, TESTNUM;                                                 \
        ebreak;                                                         \
3:      j 3b

//-----------------------------------------------------------------------
// 数据段：只保留上游期望的两个签名标号（没有 tohost / fromhost）
//-----------------------------------------------------------------------

#define EXTRA_DATA

#define RVTEST_DATA_BEGIN                                               \
        EXTRA_DATA                                                      \
        .align 4; .global begin_signature; begin_signature:

#define RVTEST_DATA_END .align 4; .global end_signature; end_signature:

#endif
