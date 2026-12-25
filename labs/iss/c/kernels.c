// 四段常见的小程序，用来看看真实的代码里都是些什么指令

// 插入排序
void sort(int *v, int n)
{
    for (int i = 1; i < n; i++) {
        int x = v[i], j = i;
        while (j > 0 && v[j - 1] > x) {
            v[j] = v[j - 1];
            j--;
        }
        v[j] = x;
    }
}

// 一位一位地算 CRC-32 校验码
unsigned crc(const unsigned char *s, int n)
{
    unsigned c = ~0u;
    for (int i = 0; i < n; i++) {
        c ^= s[i];
        for (int k = 0; k < 8; k++)
            c = c & 1 ? c >> 1 ^ 0xEDB88320 : c >> 1;
    }
    return ~c;
}

// 一段文字里有几个单词
int words(const char *s)
{
    int n = 0, inside = 0;
    for (; *s; s++) {
        int letter = *s >= 'a' && *s <= 'z';
        if (letter && !inside)
            n++;
        inside = letter;
    }
    return n;
}

// 矩阵乘法 c = a × b，都是 n 行 n 列
void matmul(int *c, const int *a, const int *b, int n)
{
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) {
            int s = 0;
            for (int k = 0; k < n; k++)
                s += a[i * n + k] * b[k * n + j];
            c[i * n + j] = s;
        }
}
