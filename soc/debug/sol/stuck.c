// 在排好序的表里找“不超过 x 的最后一个”。程序跑着跑着就没有声音了。检查：make grade-stuck
#include "lib.h"

int year[] = {1946, 1957, 1965, 1971, 1980, 1985, 2010, 2015};

// 答案在 lo 和 hi 之间（两头都算），每一轮把范围缩小一半
int last_before(int x)
{
    int lo = 0, hi = 7;
    while (lo < hi) {
        int mid = (lo + hi + 1) / 2;         // 往上取整：lo、hi 相邻的时候，mid 是 hi，范围一定会变小
        if (year[mid] <= x)
            lo = mid;
        else
            hi = mid - 1;
    }
    return lo;
}

int main(void)
{
    printf("1950: %d\n", year[last_before(1950)]);
    printf("1984: %d\n", year[last_before(1984)]);
    printf("2026: %d\n", year[last_before(2026)]);
    printf("1971: %d\n", year[last_before(1971)]);
    return 0;
}
