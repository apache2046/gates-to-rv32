// 小电脑 G1 的启动 ROM：打个招呼，把程序弄进内存，跳过去。
//   开机时按着 A 键，或者串口那头有人敲门（送字母 U），就等串口送程序来；不然运行 flash 里 0x10_0000 处的那个。
//   两条路收的是同一种映像，soc/sw/image.py 生成，soc/sw/upload.py 送：头 4 个字，后面是程序，从 0x8000_0000 放起。
#include "g1.h"

static uint32_t mix(uint32_t sum, uint32_t word)
{
    return (sum << 5 | sum >> 27) ^ word;
}

// 装得下吗：给栈留 8 KiB
static int fits(uint32_t words)
{
    return words <= (ID_RAM - 8192) / 4;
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
    while (!(UART_LSR & LSR_TEMT)) { }                  // 前面说的话先发完：下一句会清空 FIFO
    uart_init(0);
    for (;;) {
        uart_puts("serial\n?");                         // 问号：准备好了，把程序送来
        uint32_t w = 0;
        while (w != IMAGE_MAGIC)                        // 不管前面有多少别的字节，一直滑到看见 RV32 为止
            w = w >> 8 | (uint32_t)(uint8_t)uart_getc() << 24;
        const uint32_t n = word_from_serial(), entry = word_from_serial(), want = word_from_serial();
        uint32_t sum = 0;
        for (uint32_t i = 0; i < n; i++) {
            const uint32_t v = word_from_serial();
            if (fits(i + 1))
                REG32(RAM_BASE + 4 * i) = v;
            sum = mix(sum, v);
        }
        if (!fits(n))
            uart_puts("too big\n");
        else if (sum != want)
            uart_puts("bad checksum\n");
        else {
            uart_puts("ok\n");
            return entry;
        }
    }
}

// 有没有人在敲门：等 8 毫秒，看有没有字母 U 进来
static int knocking(void)
{
    const uint32_t t0 = MTIME_LO, limit = ID_TIME_HZ / 128;
    while (MTIME_LO - t0 < limit)
        if (uart_poll() == 'U')
            return 1;
    return 0;
}

// ───────────────────────── 从 flash ─────────────────────────
uint32_t flash_boot(uint32_t offset)
{
    const volatile uint32_t *const image = (const volatile uint32_t *)(FLASH_BASE + offset);
    const uint32_t n = image[1], entry = image[2], want = image[3];
    if (image[0] != IMAGE_MAGIC) {
        uart_puts("no program in flash\n");
        return serial_boot();
    }
    if (!fits(n)) {
        uart_puts("program too big\n");
        return serial_boot();
    }
    uint32_t sum = 0;
    for (uint32_t i = 0; i < n; i++) {
        const uint32_t v = image[4 + i];                // 一个字接着一个字读，flash 不用重发命令
        REG32(RAM_BASE + 4 * i) = v;
        sum = mix(sum, v);
    }
    if (sum != want) {
        uart_puts("bad checksum in flash\n");
        return serial_boot();
    }
    uart_putc('\n');
    return entry;
}

uint32_t boot(void)
{
    uart_init(0);                                       // 分频系数复位以后就是对的
    uart_puts(ID_FEATURES & FEATURE_SYS ? "\nG1C  RV32IMAC 25 MHz, 8 MB\n" : "\nG1F  RV32I 12.5 MHz, 128 KB + 8 MB\n");
    if (GPIO_IN & BTN_A || knocking())
        return serial_boot();
    return flash_boot(SLOT(1));
}

// ───────────────────────── 异常（只有变体 C 有）─────────────────────────
static void hex(const char *name, uint32_t v)
{
    uart_puts(name);
    for (int i = 28; i >= 0; i -= 4)
        uart_putc("0123456789abcdef"[v >> i & 15]);
}

void report(uint32_t cause, uint32_t pc, uint32_t value)
{
    hex("\ntrap: mcause ", cause);
    hex("  mepc ", pc);
    hex("  mtval ", value);
    uart_putc('\n');
}
