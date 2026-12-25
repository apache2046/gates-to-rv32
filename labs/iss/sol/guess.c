// 从汇编猜回 C：参考答案。写法不同没有关系，行为相同就对

// 绝对值
int f1(int x)
{
    if (x < 0)
        return -x;
    return x;
}

// 字符串里有几个空格
int f2(const unsigned char *s)
{
    int n = 0;
    while (*s) {
        if (*s == ' ')
            n++;
        s++;
    }
    return n;
}

// 把数组前后倒过来
void f3(int *v, int n)
{
    int *last = v + n - 1;
    while (v < last) {
        int t = *v;
        *v = *last;
        *last = t;
        v++;
        last--;
    }
}
