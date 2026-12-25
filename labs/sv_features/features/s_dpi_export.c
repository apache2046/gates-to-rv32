/* s_dpi_export.sv 里调用的 C 函数；它又回头调用 SystemVerilog 的 sv_square */
#ifdef __cplusplus
extern "C" {
#endif

extern int sv_square(int x);

int c_sum_of_squares(int n) {
    int s = 0;
    for (int i = 1; i <= n; i++) s += sv_square(i);
    return s;
}

#ifdef __cplusplus
}
#endif
