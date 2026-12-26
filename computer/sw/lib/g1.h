// g1.h —— 小电脑 G1 比 soc/ 多出来的硬件，和几个方便的函数。其余的寄存器在 soc/sw/lib/soc.h 里，地址都一样。
//
// 同一份程序要在两种芯片上跑，所以这里的程序按 RV32I 编译，不碰 CSR、不用中断；时钟有多快、内存有多大，开机以后去问铭牌。
#pragma once
#include "lib.h"

// ───────────────────────── 存储映射 ─────────────────────────
#define TERM_BASE    0x10080000u        // 终端的字符内存：第 i 格在 TERM_BASE + 4 × i
#define ID_BASE      0x10090000u        // 铭牌
#define FLASH_RAW    0x28000000u        // 和 flash 原样交换 8 个 4 位，擦写用
#define PSRAM_BASE   0x30000000u        // 8 MiB 的 PSRAM，不经过 cache。变体 C 的 0x8000_0000 和它是同一片内存
#define PSRAM_BYTES  (8u << 20)

// ───────────────────────── 铭牌 ─────────────────────────
#define ID_NAME      REG32(ID_BASE + 0x00)    // 'G' '1' 'F' 1，或者 'G' '1' 'C' 1
#define ID_CLK_HZ    REG32(ID_BASE + 0x04)
#define ID_RAM       REG32(ID_BASE + 0x08)
#define ID_STACK     REG32(ID_BASE + 0x0c)
#define ID_FEATURES  REG32(ID_BASE + 0x10)
#define ID_TIME_HZ   REG32(ID_BASE + 0x14)
#define FEATURE_SYS  1u                       // 处理器有 CSR、中断、cache

// ───────────────────────── GPIO ─────────────────────────
enum { LED_RED = 1, LED_GREEN = 2, LED_BLUE = 4 };                               // GPIO_OUT 的最低三位
enum { BTN_UP = 1, BTN_DOWN = 2, BTN_LEFT = 4, BTN_RIGHT = 8, BTN_A = 16 };      // GPIO_IN 的最低五位，按下是 1

// ───────────────────────── flash 里的程序 ─────────────────────────
// 前 1 MiB 留给 FPGA 的位流。从 0x10_0000 起每 1 MiB 一个位置，1 号是开机时自动运行的那个
#define SLOT(n)      ((uint32_t)(n) << 20)
#define SLOTS        15
#define IMAGE_MAGIC  0x32335652u              // 映像的头：RV32 · 多少个字 · 入口 · 校验和，和 soc/sw/image.py 的一样

// 启动 ROM 开头的三个入口。都不返回：旧程序会被盖掉
#define ROM_RESET()  ((void (*)(void))0x1000)()
#define ROM_RUN(n)   ((void (*)(uint32_t))0x1004)(SLOT(n))                       // 装进 flash 里的第 n 个程序，运行
#define ROM_SERIAL() ((void (*)(void))0x1008)()                                  // 等串口送一个程序来

// ───────────────────────── g1.c ─────────────────────────
enum { KEY_UP = 0x100, KEY_DOWN, KEY_RIGHT, KEY_LEFT };          // 方向键：终端送来的是 ESC [ A 这样的三个字节
int  key(void);                         // 有没有按键：字符、KEY_…，没有就是 −1。不等
int  read_line(char *buf, int size);    // 读一行，边敲边回显，认得退格；返回长度
void wait_ms(uint32_t ms);
void sync_code(void);                   // 刚把指令写进内存，马上要去执行它们之前，调用一次
void beep(uint32_t hz);                 // 开始响；0 = 停
void put_cell(int row, int col, uint8_t color, uint8_t ch);      // 直接写字符内存，先 screen_reset()
void put_text(int row, int col, uint8_t color, const char *s);
void screen_reset(void);                // 让终端复原：清屏，画面从第 0 格开始
#define COLOR(back, fore) ((uint8_t)((back) << 4 | (fore)))      // 0 黑 1 红 2 绿 3 棕 4 蓝 5 品红 6 青 7 白，加 8 是加亮
