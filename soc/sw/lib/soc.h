// soc.h —— 软件眼里的硬件：每个外设在哪个地址，它的寄存器叫什么。
// 地址和中断编号必须和 rtl/soc_top.sv 里的一致；make map 会把两边读出来逐项核对。
#pragma once
// 这套编译器把 uint32_t 定成 unsigned long，printf("%u", x) 就会招来警告。在 RV32 上它和 unsigned int 一样长，换掉。
#undef  __UINT32_TYPE__
#define __UINT32_TYPE__ unsigned int
#undef  __INT32_TYPE__
#define __INT32_TYPE__  int
#include <stdint.h>

// volatile：每次读写都真的访问那个地址，次序和次数都照代码写的来，编译器不许省、不许合并、不许调换
#define REG32(addr)  (*(volatile uint32_t *)(addr))
#define REG8(addr)   (*(volatile uint8_t *)(addr))

// ───────────────────────── 存储映射 ─────────────────────────
#define ROM_BASE       0x00001000u      // 启动 ROM，4 KiB
#define FINISHER_BASE  0x00100000u      // 关机口（只有仿真里有用）
#define CLINT_BASE     0x02000000u      // 定时器和软件中断
#define PLIC_BASE      0x0c000000u      // 外部中断控制器
#define UART_BASE      0x10000000u      // 串口，16550
#define GPIO_BASE      0x10010000u
#define SPI_BASE       0x10020000u
#define PWM_BASE       0x10030000u
#define DMA_BASE       0x10040000u
#define VIDEO_BASE     0x10050000u
#define ACCEL_BASE     0x10060000u
#define LA_BASE        0x10070000u      // 片上逻辑分析仪
#define FLASH_BASE     0x20000000u      // SPI flash 的只读窗口
#define RAM_BASE       0x80000000u

// ───────────────────────── 外部中断的编号（PLIC 的第几号源）─────────────────────────
#define IRQ_GPIO   1
#define IRQ_SPI    2
#define IRQ_DMA    3
#define IRQ_VIDEO  4
#define IRQ_ACCEL  5
#define IRQ_PWM    6
#define IRQ_UART  10

// ───────────────────────── 寄存器 ─────────────────────────
#define FINISHER       REG32(FINISHER_BASE)          // 0x5555 正常结束；(代码 << 16) | 0x3333 出错

#define MSIP           REG32(CLINT_BASE + 0x0000)    // 第 0 位：请求软件中断
#define MTIMECMP_LO    REG32(CLINT_BASE + 0x4000)    // mtime 走到 mtimecmp，就请求定时器中断
#define MTIMECMP_HI    REG32(CLINT_BASE + 0x4004)
#define MTIME_LO       REG32(CLINT_BASE + 0xbff8)    // 一直往上数的 64 位计数器
#define MTIME_HI       REG32(CLINT_BASE + 0xbffc)

#define PLIC_PRIORITY(n)  REG32(PLIC_BASE + 4 * (n)) // n 号源的优先级，0 – 7；0 = 永远不中断
#define PLIC_PENDING   REG32(PLIC_BASE + 0x001000)
#define PLIC_ENABLE    REG32(PLIC_BASE + 0x002000)   // 第 n 位：允许 n 号源
#define PLIC_THRESHOLD REG32(PLIC_BASE + 0x200000)
#define PLIC_CLAIM     REG32(PLIC_BASE + 0x200004)   // 读：认领，得到编号；写编号：处理完了

#define UART_RBR       REG8(UART_BASE + 0)           // 读：收到的字节
#define UART_THR       REG8(UART_BASE + 0)           // 写：要发送的字节
#define UART_IER       REG8(UART_BASE + 1)           // 允许哪些中断：第 0 位收到了，第 1 位可以再发了
#define UART_IIR       REG8(UART_BASE + 2)           // 读：中断的原因
#define UART_FCR       REG8(UART_BASE + 2)           // 写：FIFO 的设置
#define UART_LCR       REG8(UART_BASE + 3)
#define UART_MCR       REG8(UART_BASE + 4)
#define UART_LSR       REG8(UART_BASE + 5)
#define UART_DLL       REG8(UART_BASE + 0)           // LCR 第 7 位为 1 时，0、1 号是分频系数
#define UART_DLM       REG8(UART_BASE + 1)
#define LSR_DR         0x01                          // 收到了字节，可以读 RBR
#define LSR_THRE       0x20                          // 可以往 THR 写
#define LSR_TEMT       0x40                          // 全部发完，线路空了

#define GPIO_OUT       REG32(GPIO_BASE + 0x00)
#define GPIO_IN        REG32(GPIO_BASE + 0x04)
#define GPIO_IE_RISE   REG32(GPIO_BASE + 0x08)       // 为 1 的位：引脚从 0 变 1 时中断
#define GPIO_IE_FALL   REG32(GPIO_BASE + 0x0c)
#define GPIO_IP        REG32(GPIO_BASE + 0x10)       // 发生过的跳变，写 1 清掉

// ───────────────────────── CSR：C 语言没有对应的写法，只能嵌一条汇编 ─────────────────────────
#define csr_read(csr)         ({ uint32_t v_; __asm__ volatile("csrr %0, " #csr : "=r"(v_)); v_; })
#define csr_write(csr, value) __asm__ volatile("csrw " #csr ", %0" : : "rK"((uint32_t)(value)))
#define csr_set(csr, bits)    __asm__ volatile("csrs " #csr ", %0" : : "rK"((uint32_t)(bits)))
#define csr_clear(csr, bits)  __asm__ volatile("csrc " #csr ", %0" : : "rK"((uint32_t)(bits)))

#ifndef CLOCK_HZ
#define CLOCK_HZ  50000000u     // 时钟频率。仿真里没有真的秒，照 50 MHz 算；上板时由板子的 Makefile 给
#endif
#ifndef MTIME_HZ
#define MTIME_HZ  CLOCK_HZ      // mtime 每秒加多少（soc_top 的 MTIME_TICK 不是 1 时要一起改）
#endif
