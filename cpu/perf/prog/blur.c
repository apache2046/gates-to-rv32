// 给一张 128 × 64 的灰度图做模糊：每个点换成它自己和周围八个点的平均值，图的左右、上下首尾相接。
// 同一件事写了几遍，一遍比一遍快；STEP 说的是走到了第几步。每一步为什么这样改，见正文“一次完整的优化”。
//   0  照着定义直接写：先走 x 再走 y，下标用 % 绕回来
//   1  不用 %：每个点的左右邻居、上下邻居先算好，存成两张表
//   2  换循环的次序：先走 y 再走 x，顺着存储器走
//   3  三个一列的和只算一次：往右挪一格，减掉走出去的一列，加上走进来的一列
#include "rt.h"

#ifndef STEP
#define STEP 0
#endif
#define MAXW 128
#define MAXH 64

int W = MAXW, H = MAXH;                              // 图有多大，运行的时候才知道，编译器不许当成常数
static uint8_t in[MAXH][MAXW], out[MAXH][MAXW];

#if STEP == 0
static void blur(void) {
    for (int x = 0; x < W; x++)
        for (int y = 0; y < H; y++) {
            int s = 0;
            for (int dy = -1; dy <= 1; dy++)
                for (int dx = -1; dx <= 1; dx++)
                    s += in[(y + dy + H) % H][(x + dx + W) % W];
            out[y][x] = s / 9;
        }
}
#endif

#if STEP == 1 || STEP == 2
static void blur(void) {
    int xs[MAXW][3], ys[MAXH][3];                    // 左、自己、右；上、自己、下
    for (int x = 0; x < W; x++) xs[x][0] = x ? x - 1 : W - 1, xs[x][1] = x, xs[x][2] = x + 1 < W ? x + 1 : 0;
    for (int y = 0; y < H; y++) ys[y][0] = y ? y - 1 : H - 1, ys[y][1] = y, ys[y][2] = y + 1 < H ? y + 1 : 0;
#if STEP == 1
    for (int x = 0; x < W; x++)
        for (int y = 0; y < H; y++) {
#else
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++) {
#endif
            int s = 0;
            for (int j = 0; j < 3; j++)
                for (int i = 0; i < 3; i++) s += in[ys[y][j]][xs[x][i]];
            out[y][x] = s / 9;
        }
}
#endif

#if STEP == 3
static void blur(void) {
    for (int y = 0; y < H; y++) {
        const uint8_t *up = in[y ? y - 1 : H - 1], *mid = in[y], *down = in[y + 1 < H ? y + 1 : 0];
        int left = up[W - 1] + mid[W - 1] + down[W - 1], here = up[0] + mid[0] + down[0];
        for (int x = 0; x < W; x++) {
            const int r = x + 1 < W ? x + 1 : 0, right = up[r] + mid[r] + down[r];
            out[y][x] = (left + here + right) / 9;
            left = here, here = right;
        }
    }
}
#endif

int main(void) {
    uint32_t r = 1;
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++) r = r * 1664525u + 1013904223u, in[y][x] = r >> 24;
    __asm__ volatile("fence.i");                      // 图是别人送来的，开始时不在 cache 里：core_sys 的 fence.i 会把 D-cache 写回、清空
    rt_start();
    blur();
    rt_stop();
    uint32_t sum = 0;                                // 四种写法的结果必须一个点都不差：核对一个和次序有关的校验值
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++) sum = (sum << 5 | sum >> 27) ^ out[y][x];
    rt_printf("校验值 %08x\n", sum);
    return 0;
}
