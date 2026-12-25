// 用秦九韶算法求多项式的值，系数放在 a[] 里，x = 3
int poly(const int *a, int n) {
    int s = 0;
    for (int i = 0; i < n; i++) s = s * 3 + a[i];
    return s;
}
