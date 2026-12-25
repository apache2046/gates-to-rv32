// 快速排序，小段改用插入排序。比较的结果几乎是随机的：分支预测最怕这种程序。
#include "rt.h"

#define N 600
static int data[N];

static void sort(int *a, int lo, int hi) {
    while (hi - lo > 8) {
        const int pivot = a[(lo + hi) / 2];
        int i = lo, j = hi;
        while (i <= j) {
            while (a[i] < pivot) i++;
            while (a[j] > pivot) j--;
            if (i <= j) {
                const int t = a[i];
                a[i++] = a[j];
                a[j--] = t;
            }
        }
        sort(a, lo, j);
        lo = i;
    }
    for (int i = lo + 1; i <= hi; i++) {
        const int v = a[i];
        int j = i - 1;
        for (; j >= lo && a[j] > v; j--) a[j + 1] = a[j];
        a[j + 1] = v;
    }
}

int main(void) {
    uint32_t x = 12345, sum = 0, again = 0;
    for (int i = 0; i < N; i++) {
        x = x * 1103515245u + 12345u;
        data[i] = (int)(x >> 8) - 0x400000;
        sum += (uint32_t)data[i];
    }
    rt_start();
    sort(data, 0, N - 1);
    rt_stop();
    for (int i = 0; i < N; i++) {
        again += (uint32_t)data[i];
        if (i && data[i - 1] > data[i]) return 1;
    }
    return sum != again;
}
