// 小电脑 G1 的几个小函数：键盘、声音、屏幕、时间。
#include "g1.h"
#include "pwm.h"

// ── 键盘 ── 方向键是三个字节：ESC [ A。它们挨着来，一个字节 0.26 毫秒；等 2 毫秒没有下文，那就真的是 Esc 键
static int next_byte(void)
{
    const uint32_t t0 = MTIME_LO, limit = ID_TIME_HZ / 500;
    int c;
    do c = uart_poll(); while (c < 0 && MTIME_LO - t0 < limit);
    return c;
}

int key(void)
{
    int c = uart_poll();
    if (c != 0x1b)
        return c;
    if (next_byte() != '[')
        return 0x1b;
    c = next_byte();
    return c >= 'A' && c <= 'D' ? KEY_UP + c - 'A' : 0x1b;
}

int read_line(char *buf, int size)
{
    int n = 0;
    for (;;) {
        const int c = key();
        if (c == '\r' || c == '\n') {
            uart_putc('\n');
            buf[n] = 0;
            return n;
        }
        if ((c == 0x7f || c == '\b') && n > 0) {
            n--;
            uart_puts("\b \b");
        } else if (c >= ' ' && c < 0x7f && n < size - 1) {
            buf[n++] = (char)c;
            uart_putc((char)c);
        }
    }
}

// ── cache ── 变体 C 上，刚写的东西可能还在 D-cache 里，取指令走的是另一条路，看不见它。fence.i 让两边对齐。
// 变体 F 没有 cache，它的处理器也不认识这条指令
void sync_code(void)
{
    if (ID_FEATURES & FEATURE_SYS)
        __asm__ volatile(".option push\n.option arch, +zifencei\nfence.i\n.option pop" : : : "memory");
}

// ── 时间 ──
void wait_ms(uint32_t ms)
{
    const uint32_t t0 = MTIME_LO, ticks = ms * (ID_TIME_HZ / 1000);
    while (MTIME_LO - t0 < ticks) { }
}

// ── 声音 ── 一半时间是 1 的方波，频率就是音高
void beep(uint32_t hz)
{
    if (hz) {
        const uint32_t period = ID_CLK_HZ / hz;
        PWM_PRESCALE = 0;
        PWM_PERIOD = period - 1;
        PWM_DUTY(0) = period / 2;
        PWM_CTRL = 1;
    } else
        PWM_CTRL = 0;
}

// ── 屏幕 ── 每一格一个字：高 8 位颜色，低 8 位字符
void put_cell(int row, int col, uint8_t color, uint8_t ch)
{
    REG32(TERM_BASE + 4 * (uint32_t)((row << 6) + (row << 4) + col)) = (uint32_t)color << 8 | ch;      // 80 = 64 + 16：没有乘法器
}

void put_text(int row, int col, uint8_t color, const char *s)
{
    while (*s)
        put_cell(row, col++, color, (uint8_t)*s++);
}

void screen_reset(void)
{
    uart_puts("\033c\033[?25l");                    // 复原，光标藏起来
    while (!(UART_LSR & LSR_TEMT)) { }              // 等最后一个字节真的发完
    wait_ms(1);                                     // 再等终端擦完
}
