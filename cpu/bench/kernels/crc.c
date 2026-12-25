// CRC-32，每字节查一次表。短循环、规律的访存、几乎没有难猜的分支：看流水线本身有多顺。
#include "rt.h"

static uint32_t table[256];
static uint8_t text[2048];

int main(void) {
    for (uint32_t i = 0; i < 256; i++) {
        uint32_t c = i;
        for (int k = 0; k < 8; k++) c = c & 1 ? 0xedb88320u ^ (c >> 1) : c >> 1;
        table[i] = c;
    }
    for (int i = 0; i < 9; i++) text[i] = (uint8_t)('1' + i);
    uint32_t c = ~0u;                                               // 标准答案：“123456789” 的 CRC 是 cbf43926
    for (int i = 0; i < 9; i++) c = table[(c ^ text[i]) & 0xff] ^ (c >> 8);
    if (~c != 0xcbf43926u) return 1;

    for (int i = 0; i < (int)sizeof text; i++) text[i] = (uint8_t)(i * 7 + (i >> 5));
    uint32_t slow = ~0u, fast = ~0u;
    for (int i = 0; i < (int)sizeof text; i++) {
        slow ^= text[i];
        for (int k = 0; k < 8; k++) slow = slow & 1 ? 0xedb88320u ^ (slow >> 1) : slow >> 1;
    }
    rt_start();
    for (int round = 0; round < 6; round++) {
        fast = ~0u;
        for (int i = 0; i < (int)sizeof text; i++) fast = table[(fast ^ text[i]) & 0xff] ^ (fast >> 8);
        __asm__ volatile("" : "+r"(fast));                          // 不许编译器把六轮合并成一轮
    }
    rt_stop();
    return fast != slow;
}
