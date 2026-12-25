// 练习 stopwatch 的参考答案：高半读两次。
// 两次一样，说明中间没有进位，低半和它是一对；不一样就重来。
#include "rt.h"

uint64_t now64(void) {
    uint32_t high, low, again;
    do {
        high = rt_csr(mcycleh);
        low = rt_csr(mcycle);
        again = rt_csr(mcycleh);
    } while (high != again);
    return (uint64_t)high << 32 | low;
}
