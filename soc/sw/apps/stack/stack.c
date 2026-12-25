// 栈用了多少？先把 .bss 和栈之间空着的 RAM 全涂上记号，运行一段程序，再看最深改到了哪里。
#include "lib.h"

#define MARK 0xdeadbeef
extern uint32_t __bss_end[], __stack_top[];             // 链接脚本给的：空着的 RAM 从哪里开始，到哪里为止

static uint32_t samples[512];                           // 别人的数据，在 .bss 里，和栈没有关系

__attribute__((noinline)) static uint32_t walk(uint32_t depth)      // 递归：每一层在栈上占一块
{
    volatile uint32_t local[4];
    local[depth & 3] = depth;
    return depth ? walk(depth - 1) + local[depth & 3] : 0;
}

static void paint(void)
{
    uint32_t *sp;
    __asm__ volatile("mv %0, sp" : "=r"(sp));
    for (uint32_t *p = __bss_end; p < sp; p++)
        *p = MARK;
}

static uint32_t used(void)
{
    uint32_t *p = __bss_end;
    while (*p == MARK)
        p++;
    return (uint32_t)((char *)__stack_top - (char *)p);
}

int main(void)
{
    static const uint32_t depth[] = {1, 50, 100, 150};
    const uint32_t room = (uint32_t)((char *)__stack_top - (char *)__bss_end);
    printf("room for the stack: %u bytes\n", room);
    for (int i = 0; i < 4; i++) {
        for (uint32_t k = 0; k < 512; k++)
            samples[k] = k;
        paint();
        walk(depth[i]);
        uint32_t bad = 0;
        for (uint32_t k = 0; k < 512; k++)
            bad += samples[k] != k;
        printf("depth %3u: %5u bytes used, %u samples damaged\n", depth[i], used(), bad);
    }
    return 0;
}
