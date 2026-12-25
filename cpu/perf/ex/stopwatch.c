// 练习 stopwatch：读出 64 位的周期数。
// RV32 一次只能读 32 位，所以规范把计数器分成两半：mcycle 是低 32 位，mcycleh 是高 32 位。
// 下面这种写法平时都对，偶尔会差出 2 的 32 次方。找到它什么时候错，改对。
// 不许关掉计数器，也不许写它。
#include "rt.h"

uint64_t now64(void) {
    const uint32_t high = rt_csr(mcycleh);
    const uint32_t low = rt_csr(mcycle);
    return (uint64_t)high << 32 | low;
}
