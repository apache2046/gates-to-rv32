// 最普通的 int8 点积，一条向量指令也没有写：交给编译器，看它怎样用 V 扩展。用法见 rvv.py
#include <stdint.h>

#define N 100                                   // 故意不是 2 的幂：最后一圈是不满的
int8_t x[N], y[N];
int32_t result;

__attribute__((noipa)) int32_t dot(const int8_t *a, const int8_t *b, int n)
{
    int32_t sum = 0;
    for (int k = 0; k < n; k++)
        sum += a[k] * b[k];
    return sum;
}

int main(void)
{
    uint32_t r = 1;
    for (int k = 0; k < N; k++) {
        r = r * 1103515245 + 12345, x[k] = (int8_t)(r >> 16);
        r = r * 1103515245 + 12345, y[k] = (int8_t)(r >> 16);
    }
    result = dot(x, y, N);
    return 0;
}

// 复位以后，向量寄存器是关着的：mstatus 的 VS 是 0，碰一下就是非法指令。先把它打开
__asm__(".text\n"
        ".globl _start, done\n"
        "_start:\n"
        "    la   sp, _stack\n"
        "    li   t0, 1 << 9\n"
        "    csrs mstatus, t0\n"
        "    call main\n"
        "done:\n"
        "    j    done\n");
