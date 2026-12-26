// 板子自检：焊好一块新板子，第一个跑的就是它（在监控程序里敲 r 8）。它把每一根线都用到一次。
//
// 要有人配合：它点亮一只灯，说按哪个键，看见灯亮了就按。每一步都等人，不按时间走，所以在真的板子上、在慢几百倍的仿真里都一样用。
// 按错了键，或者在键盘上按任意键跳过，这一步就算没有通过。
#include "flash.h"
#include "sd.h"

static int steps, passed;

static void result(const char *what, int ok)
{
    steps++;
    passed += ok;
    printf("%s: %s\n", what, ok ? "ok" : "BAD");
}

// ───────────────────────── 灯、按键、声音 ─────────────────────────
static uint32_t pressed(void)                           // 等人按下再松开一个键；返回 0 = 从键盘上跳过了
{
    uint32_t b;
    while (!(b = GPIO_IN & 31))
        if (key() >= 0)
            return 0;
    wait_ms(2);                                         // 触点会弹几下
    while (GPIO_IN & 31) { }
    wait_ms(2);
    return b;
}

// 这个词就用它自己的颜色写：看灯的时候也看一眼屏幕，到显示器的六根颜色线有没有接错，一起就知道了。
// 91 以上是加亮的颜色，低位的三根线都用得到；棕色（33）是唯一一种三根低位线不全一样的
static void ask(const char *what, int color, uint32_t led, const char *name, uint32_t button)
{
    GPIO_OUT = led;
    printf("\033[%dm%s\033[0m? press %s\n", color, what, name);
    const uint32_t b = pressed();
    GPIO_OUT = 0;
    result(name, b == button);
}

// ───────────────────────── 扩展口 ─────────────────────────
// 六根都往外推，先走一个 1，再走一个 0，每次读回来比。两根碰在一起，或者一根接到了电源、地，读回来就不对。
// 走过的样子从 J6 上也看得见：接六只灯，或者示波器
static int walk(void)
{
    int ok = 1;
    for (int k = 0; k < 12; k++) {
        const uint32_t v = k < 6 ? 1u << k : 63u & ~(1u << (k - 6));
        GPIO_OUT = 1u << 31 | 63u << 16 | v << 8;       // 第 31 位：变体 C 上，头四根本来是 JTAG
        for (int i = 0; i < 4; i++)                     // 引脚上的值过两级触发器才到寄存器里
            (void)GPIO_IN;
        ok &= (GPIO_IN >> 8 & 63) == v;
    }
    GPIO_OUT = 0;
    return ok;
}

// ───────────────────────── 存储器 ─────────────────────────
// 每一位地址都单独变一次：线断了或者碰在一起，两个地址就是同一个字，后写的把先写的盖掉。主要用后一半，前一半的开头可能是这个程序自己。
// 只读自己写过的字：没有写过的内存里是什么，谁也不知道
static int psram(void)
{
    const uint32_t base = PSRAM_BASE + PSRAM_BYTES / 2, low = PSRAM_BASE + 0x100000;
    int ok = 1;
    REG32(base) = 0x12345678;
    REG32(low) = 0x87654321;                            // 和下面的 base + 0x100000 只差最高的一位地址
    for (uint32_t a = 4; a < PSRAM_BYTES / 2; a <<= 1)
        REG32(base + a) = a ^ 0x5aa5c33c;
    for (uint32_t a = 4; a < PSRAM_BYTES / 2; a <<= 1)
        ok &= REG32(base + a) == (a ^ 0x5aa5c33c);
    return ok && REG32(base) == 0x12345678 && REG32(low) == 0x87654321;
}

int main(void)
{
    uart_puts("\nG1 board check. Any key skips a step.\n");
    ask("red", 91, LED_RED, "UP", BTN_UP);
    ask("green", 92, LED_GREEN, "DOWN", BTN_DOWN);
    ask("blue", 94, LED_BLUE, "LEFT", BTN_LEFT);
    ask("all three", 97, LED_RED | LED_GREEN | LED_BLUE, "RIGHT", BTN_RIGHT);
    beep(1000);
    ask("sound", 33, 0, "A", BTN_A);
    beep(0);
    result("EXT", walk());
    result("PSRAM", psram());
    const uint32_t id = qspi_id();
    printf("flash %06x\n", id);
    result("flash", id == 0xef4018);
    static uint8_t buf[512];
    const char *why = sd_start();
    if (!why)
        why = sd_read(0, buf);
    if (why)
        printf("%s\n", why);
    result("SD card", !why);
    printf("%d of %d ok. Press a key.\n", passed, steps);
    while (key() < 0) { }
    FINISHER = 0x7777;                                  // 回到启动 ROM，也就回到监控程序
    for (;;) { }
}
