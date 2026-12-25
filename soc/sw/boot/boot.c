// 启动 ROM：把程序弄进 RAM，然后跳过去。先看串口那头有没有人要送一份新的来，没有就用 flash 里的那份。
//
// 两条路收的是同一种格式，由 sw/image.py 生成：
//   4 个字的头    0x32335652（字母 RV32）  程序有多少个字  从哪里开始执行  校验和
//   后面是程序    从 RAM 的第一个字放起
// 校验和：每来一个字，先把旧的循环左移 5 位，再和它异或。
#include "spi.h"

#define MAGIC      0x32335652u
#ifndef FLASH_APP
#define FLASH_APP  0x00100000u                  // 程序放在 flash 的第 1 MiB。前面留给 FPGA 的位流
#endif

static void say(const char *s)                  // ROM 里不放 printf：太大
{
    uart_puts(s);
}

static uint32_t mix(uint32_t sum, uint32_t word)
{
    return (sum << 5 | sum >> 27) ^ word;
}

// ───────────────────────── 从串口 ─────────────────────────
static uint32_t word_from_serial(void)
{
    uint32_t w = 0;
    for (int i = 0; i < 32; i += 8)
        w |= (uint32_t)(uint8_t)uart_getc() << i;       // 低字节先来
    return w;
}

uint32_t serial_boot(void)
{
    uart_init(0);
    for (;;) {
        say("serial\n?");                               // 问号：准备好了，把程序送来
        uint32_t w = 0;
        while (w != MAGIC)                              // 不管前面有多少别的字节，一直滑到看见 RV32 为止
            w = w >> 8 | (uint32_t)(uint8_t)uart_getc() << 24;
        const uint32_t n = word_from_serial(), entry = word_from_serial(), want = word_from_serial();
        uint32_t sum = 0;
        for (uint32_t i = 0; i < n; i++) {
            const uint32_t v = word_from_serial();
            REG32(RAM_BASE + 4 * i) = v;
            sum = mix(sum, v);
        }
        if (sum == want) {
            say("ok\n");
            return entry;
        }
        say("bad checksum\n");
    }
}

// 有没有人在敲门：等大约 100 个字符的时间，看有没有字母 U 进来
static int knocking(void)
{
    UART_LCR = 0x83;
    const uint32_t divisor = UART_DLL | (uint32_t)UART_DLM << 8;
    UART_LCR = 0x03;
    const uint32_t t0 = MTIME_LO, wait = 100 * 160 * divisor;
    while (MTIME_LO - t0 < wait)
        if (uart_poll() == 'U')
            return 1;
    return 0;
}

// ───────────────────────── 从 flash ─────────────────────────
uint32_t boot(void)
{
    uart_init(0);
    say("boot: ");
    if (knocking())
        return serial_boot();

    SPI_CTRL = 1;                                       // SCK = 时钟 ÷ 4。没有装 SPI 的话，这里就会出异常，转去串口
    const volatile uint32_t *const image = (const volatile uint32_t *)(FLASH_BASE + FLASH_APP);
    if (image[0] != MAGIC) {
        say("no program in flash, ");
        return serial_boot();
    }
    const uint32_t n = image[1], entry = image[2], want = image[3];
    uint32_t sum = 0;
    for (uint32_t i = 0; i < n; i++) {
        const uint32_t v = image[4 + i];                // 一个字接着一个字，窗口不用重发命令
        REG32(RAM_BASE + 4 * i) = v;
        sum = mix(sum, v);
    }
    if (sum != want) {
        say("flash checksum is wrong, ");
        return serial_boot();
    }
    say("flash\n");
    return entry;
}
