// 监控程序：开机以后第一个出现在屏幕上的东西。没有操作系统的机器，靠它看内存、改内存、装程序、运行程序。
// 1970 年代的单板机都带着一个这样的程序。所有的数都是十六进制，前面的 0x 可写可不写。
#include "flash.h"
#include "sd.h"

static const char HELP[] =
    "  i              what machine is this\n"
    "  d ADDR [N]     dump N bytes of memory (default 80); d alone goes on\n"
    "  w ADDR W W ... write words\n"
    "  e ADDR         edit: Enter keeps a word, a number changes it, . stops\n"
    "  g ADDR         call a function at ADDR\n"
    "  t [ADDR N]     test memory (default 30100000 10000)\n"
    "  f              list the programs in the flash\n"
    "  r N            run program N from the flash\n"
    "  u              receive a program over the serial line and run it\n"
    "  b N            receive a program and burn it into the flash as number N\n"
    "  s N            show sector N of the SD card\n"
    "  x              restart\n";

// ───────────────────────── 读命令 ─────────────────────────
static char line[80];
static const char *p;                                   // 读到哪里了

static int more(void)                                   // 跳过空格，看后面还有没有东西
{
    while (*p == ' ')
        p++;
    return *p != 0;
}

static int number(uint32_t *v)                          // 读一个十六进制数。没有数，或者写错了，返回 0
{
    if (!more())
        return 0;
    if (p[0] == '0' && (p[1] | 32) == 'x')
        p += 2;
    uint32_t x = 0;
    int digits = 0;
    for (;; p++, digits++) {
        const char c = *p;
        const int d = c >= '0' && c <= '9' ? c - '0' : (c | 32) >= 'a' && (c | 32) <= 'f' ? (c | 32) - 'a' + 10 : -1;
        if (d < 0)
            break;
        x = x << 4 | (uint32_t)d;
    }
    *v = x;
    return digits > 0 && (*p == ' ' || *p == 0);
}

// 碰了没有的地址会怎样？变体 C 出异常，回到启动 ROM；变体 F 读出 0，什么也不说
static void dump(uint32_t addr, uint32_t n)
{
    for (uint32_t a = addr & ~15u; a < addr + n; a += 16) {
        printf("%08x ", a);
        uint8_t b[16];
        for (int i = 0; i < 4; i++) {                   // 按字读：外设的寄存器只认整个字
            const uint32_t w = REG32(a + 4 * (uint32_t)i);
            printf(" %08x", w);
            for (int k = 0; k < 4; k++)
                b[4 * i + k] = (uint8_t)(w >> 8 * k);
        }
        uart_puts("  ");
        for (int i = 0; i < 16; i++)
            uart_putc(b[i] >= 32 && b[i] < 127 ? (char)b[i] : '.');
        uart_putc('\n');
    }
}

static void dump_buffer(const uint8_t *b, int n)        // 不在内存里的东西：存储卡的扇区
{
    for (int i = 0; i < n; i += 16) {
        printf("%03x ", i);
        for (int k = 0; k < 16; k++)
            printf(k % 4 ? "%02x" : " %02x", b[i + k]);
        uart_puts("  ");
        for (int k = 0; k < 16; k++)
            uart_putc(b[i + k] >= 32 && b[i + k] < 127 ? (char)b[i + k] : '.');
        uart_putc('\n');
    }
}

static void edit(uint32_t addr)
{
    for (;; addr += 4) {
        printf("%08x  %08x  ", addr, REG32(addr));
        read_line(line, sizeof line);
        p = line;
        uint32_t v;
        if (line[0] == '.')
            return;
        if (number(&v))
            REG32(addr) = v;
        else if (more()) {
            uart_puts("not a number\n");
            addr -= 4;
        }
    }
}

// ───────────────────────── 内存测试 ─────────────────────────
// 三遍：每个字写自己的地址（查地址线），写它的反码（查每一位都能变），写伪随机数（查刷新：写完整片再回头读）
static uint32_t pattern(int pass, uint32_t addr)
{
    if (pass < 2)
        return pass ? ~addr : addr;
    uint32_t x = addr ^ 0x5a5a1234;
    x ^= x << 13, x ^= x >> 17, x ^= x << 5;
    return x;
}

static void test(uint32_t addr, uint32_t n)
{
    static const char *const name[] = {"address", "inverse", "random"};
    for (int pass = 0; pass < 3; pass++) {
        uint32_t wrong = 0, first = 0;
        const uint32_t t0 = MTIME_LO;
        for (uint32_t a = addr; a < addr + n; a += 4)
            REG32(a) = pattern(pass, a);
        for (uint32_t a = addr; a < addr + n; a += 4) {
            const uint32_t got = REG32(a);
            if (got != pattern(pass, a) && !wrong++) {
                first = a;
                printf("%08x: wrote %08x, read %08x\n", a, pattern(pass, a), got);
            }
        }
        printf("%s: %u wrong, %u ms\n", name[pass], wrong, (MTIME_LO - t0) / (ID_TIME_HZ / 1000));
        (void)first;
    }
}

// ───────────────────────── flash 里的程序 ─────────────────────────
static void list(void)
{
    for (int i = 1; i <= SLOTS; i++) {
        const volatile uint32_t *image = (const volatile uint32_t *)(FLASH_BASE + SLOT(i));
        if (image[0] == IMAGE_MAGIC)
            printf("%x  %u bytes, starts at %08x%s\n", i, image[1] * 4, image[2], image[1] * 4 > ID_RAM - 8192 ? ", too big for this machine" : "");
    }
}

static uint32_t mix(uint32_t sum, uint32_t word)
{
    return (sum << 5 | sum >> 27) ^ word;
}

static uint32_t word_from_serial(void)
{
    uint32_t w = 0;
    for (int i = 0; i < 32; i += 8)
        w |= (uint32_t)(uint8_t)uart_getc() << i;
    return w;
}

// 从串口收一个映像，放在 PSRAM 的后一半，查过校验和再动 flash，写完读回来再查一遍
static void burn(uint32_t slot)
{
    uint32_t *const buf = (uint32_t *)(PSRAM_BASE + PSRAM_BYTES / 2);
    uart_puts("serial\n?");                             // 和启动 ROM 说一样的话，电脑那头用同一个 upload.py
    uint32_t w = 0;
    while (w != IMAGE_MAGIC)
        w = w >> 8 | (uint32_t)(uint8_t)uart_getc() << 24;
    buf[0] = w;
    const uint32_t n = buf[1] = word_from_serial();
    buf[2] = word_from_serial();
    buf[3] = word_from_serial();
    if (n + 4 > PSRAM_BYTES / 8) {
        uart_puts("too big\n");
        return;
    }
    uint32_t sum = 0;
    for (uint32_t i = 4; i < n + 4; i++)
        sum = mix(sum, buf[i] = word_from_serial());
    if (sum != buf[3]) {
        uart_puts("bad checksum, flash not touched\n");
        return;
    }
    const uint32_t bytes = 4 * (n + 4);
    for (uint32_t a = 0; a < bytes; a += 4096) {
        uint8_t page[256];
        qspi_erase(SLOT(slot) + a);
        for (uint32_t b = a; b < bytes && b < a + 4096; b += 256) {
            for (int i = 0; i < 256; i += 4)            // 先搬到自己这边：写的时候，那组线要让给 flash
                *(uint32_t *)(void *)(page + i) = buf[(b + (uint32_t)i) / 4];
            qspi_write(SLOT(slot) + b, page, 256);
        }
        uart_putc('.');
    }
    uint32_t wrong = 0;
    for (uint32_t i = 0; i < n + 4; i++)
        if (REG32(FLASH_BASE + SLOT(slot) + 4 * i) != buf[i])
            wrong++;
    printf("\n%u bytes written, %u words wrong\n", bytes, wrong);
}

// ───────────────────────── 存储卡 ─────────────────────────
static void sector(uint32_t n)
{
    static uint8_t buf[512];
    const char *why = sd_start();
    if (!why)
        why = sd_read(n, buf);
    if (why)
        printf("SD: %s\n", why);
    else
        dump_buffer(buf, 512);
}

static void info(void)
{
    const uint32_t name = ID_NAME;
    printf("%c%c%c, version %u: %s\n", (char)name, (char)(name >> 8), (char)(name >> 16), name >> 24,
           ID_FEATURES & FEATURE_SYS ? "our own chip, RV32IMAC, caches, interrupts" : "iCE40UP5K, RV32I");
    printf("clock %u Hz, memory %u KB at 80000000, PSRAM 8 MB at 30000000, flash 16 MB at 20000000\n", ID_CLK_HZ, ID_RAM / 1024);
    printf("running for %u ms\n", (uint32_t)MTIME_LO / (ID_TIME_HZ / 1000));
}

// ───────────────────────── 命令 ─────────────────────────
static void run_command(void)
{
    static uint32_t next = RAM_BASE;
    uint32_t a = 0, n = 0;
    const char c = *p++;
    const int one = number(&a), bad = !one && more(), two = one && number(&n);
    if (bad) {
        uart_puts("? numbers are hexadecimal, without h or $\n");
        return;
    }
    switch (c) {
    case '?':
    case 'h': uart_puts(HELP); break;
    case 'i': info(); break;
    case 'd':
        if (one)
            next = a;
        dump(next, two ? n : 128);
        next = (next & ~15u) + (two ? (n + 15) & ~15u : 128);
        break;
    case 'w':
        for (; two; a += 4) {
            REG32(a & ~3u) = n;
            if (!number(&n))
                break;
        }
        break;
    case 'e': edit(a & ~3u); break;
    case 'g':
        if (one) {
            sync_code();                                // 程序也许是刚才用 w 命令写进去的
            printf("= %08x\n", ((uint32_t (*)(void))a)());
        }
        break;
    case 't': test(one ? a & ~3u : PSRAM_BASE + 0x100000, two ? n & ~3u : 0x10000); break;
    case 'f': list(); break;
    case 'r':
        if (one && a <= SLOTS)
            ROM_RUN(a);
        break;
    case 'u': ROM_SERIAL(); break;
    case 'b':
        if (one && a >= 1 && a <= SLOTS)
            burn(a);
        break;
    case 's': sector(a); break;
    case 'x': FINISHER = 0x7777; break;
    default: uart_puts("? type ? for help\n");
    }
}

int main(void)
{
    uart_puts("G1 monitor. Type ? for help.\n");
    for (;;) {
        uart_puts("> ");
        read_line(line, sizeof line);
        p = line;
        if (more())
            run_command();
    }
}
