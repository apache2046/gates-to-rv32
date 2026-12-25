// 成块地写和抄：store 特别密。写穿还是写回、有没有写缓冲，差别在这里最明显。
// 两个数组各 4 KiB，合起来是默认 D-cache 的两倍：写回的 cache 也得不停地换出脏行。
#include "rt.h"

#define WORDS  1024
#define ROUNDS 6
static uint32_t from[WORDS], to[WORDS];

static void __attribute__((noinline)) fill(uint32_t *p, uint32_t v, int n) {
    for (int i = 0; i < n; i++) p[i] = v + (uint32_t)i;
}
static void __attribute__((noinline)) copy(uint32_t *d, const uint32_t *s, int n) {
    for (int i = 0; i < n; i += 4) {
        const uint32_t a = s[i], b = s[i + 1], c = s[i + 2], e = s[i + 3];
        d[i] = a, d[i + 1] = b, d[i + 2] = c, d[i + 3] = e;
    }
}

int main(void) {
    rt_start();
    for (uint32_t round = 0; round < ROUNDS; round++) {
        fill(from, round * 5000u, WORDS);
        copy(to, from, WORDS);
    }
    rt_stop();
    for (uint32_t i = 0; i < WORDS; i++) if (to[i] != (ROUNDS - 1) * 5000u + i) return 1;
    return 0;
}
