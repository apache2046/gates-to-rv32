// 检查练习 stopwatch：把 mcycle 拨到离进位只差几个周期的地方，再调用 now64()，一个周期一个周期地换。
// 读出来的数必须落在“调用之前”和“调用之后”之间。
#include "rt.h"

uint64_t now64(void);

static void set_clock(uint32_t high, uint32_t low) {
    __asm__ volatile("csrw mcycle, zero; csrw mcycleh, %0; csrw mcycle, %1" :: "r"(high), "r"(low));
}

int main(void) {
    int bad = 0;
    for (uint32_t left = 0; left < 60; left++) {             // 还差 left 个周期进位
        const uint64_t start = (uint64_t)6 << 32 | (0xffffffffu - left);
        set_clock(6, 0xffffffffu - left);
        const uint64_t t = now64();
        if (t < start || t > start + 400) {
            if (!bad++) rt_printf("离进位还有 %u 个周期的时候调用 now64()，读出来差了 %d × 2^32\n", left, (int)((t - start) >> 32));
        }
    }
    rt_printf(bad ? "60 个时刻里有 %d 个读错了\n" : "60 个时刻全都读对了\n", bad);
    return bad != 0;
}
