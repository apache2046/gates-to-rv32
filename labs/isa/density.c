// 这一章六道练习的 C 写法。density.py 把它编译到五种指令集，比较代码的大小。
int max(const int *v, int n) {
    int m = v[0];
    for (int i = 1; i < n; i++)
        if (v[i] > m) m = v[i];
    return m;
}

int strlen(const char *s) {
    int n = 0;
    while (s[n]) n++;
    return n;
}

void sort(int *v, int n) {
    for (; n > 1; n--)
        for (int i = 0; i < n - 1; i++)
            if (v[i] > v[i + 1]) {
                int t = v[i];
                v[i] = v[i + 1];
                v[i + 1] = t;
            }
}

void puthex(unsigned x) {
    for (int i = 0; i < 8; i++) {
        unsigned d = x >> 28;
        *(volatile unsigned char *)0x10000000 = d < 10 ? d + '0' : d - 10 + 'a';
        x <<= 4;
    }
}

void map(int (*f)(int), int *v, int n) {
    for (int i = 0; i < n; i++) v[i] = f(v[i]);
}

void *memcpy(void *dst, const void *src, unsigned n) {
    char *d = dst;
    const char *s = src;
    while (n--) *d++ = *s++;
    return dst;
}
