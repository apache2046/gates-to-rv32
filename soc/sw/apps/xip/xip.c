// 直接在 flash 里执行（XIP）：处理器从 flash 窗口取指令，代码一个字节也不占 RAM。慢多少？
#include "spi.h"
#define SPIN_ATTR __attribute__((noinline)) static
#define SPIN spin_in_ram
#include "spin.h"

typedef uint32_t (*spin_t)(uint32_t);

static uint32_t measure(const char *where, spin_t f)
{
    const uint32_t t0 = cycles(), i0 = instructions();
    const uint32_t s = f(100);
    const uint32_t t = cycles() - t0, i = instructions() - i0;
    printf("%s 0x%08x: %6u cycles for %u instructions, %u.%u each\n", where, (uint32_t)f, t, i, t / i, t * 10 / i % 10);
    return s;
}

int main(void)
{
    spi_init(0);
    const uint32_t a = measure("RAM  ", spin_in_ram);
    const uint32_t b = measure("flash", (spin_t)(FLASH_BASE + 0x20000));
    printf(a == b ? "same result\n" : "DIFFERENT results\n");
    return a != b;
}
