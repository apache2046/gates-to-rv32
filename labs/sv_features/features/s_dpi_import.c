/* s_dpi_import.sv 里调用的几个 C 函数。
 * Verilator 用 C++ 编译器编译所有源文件，连 .c 也不例外，所以要写 extern "C"，否则链接时找不到名字。 */
#include "svdpi.h"

#ifdef __cplusplus
extern "C" {
#endif

int c_popcount(unsigned int x) {
    int n = 0;
    while (x) { n += x & 1; x >>= 1; }
    return n;
}

double c_half(double x) { return x / 2; }

const char *c_name(int k) { return k == 1 ? "one" : "other"; }

void c_swap(int *a, int *b) { int t = *a; *a = *b; *b = t; }

int c_sum(const svOpenArrayHandle d) {
    int s = 0;
    for (int i = svLow(d, 1); i <= svHigh(d, 1); i++) s += *(unsigned char *)svGetArrElemPtr1(d, i);
    return s;
}

#ifdef __cplusplus
}
#endif
