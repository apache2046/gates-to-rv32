// 把一个数组加起来，结果打印到串口
#define UART (*(volatile unsigned char *)0x10000000)
#define N 5

const char text[] = "sum = ";           // 只读的常数
int table[N] = {3, 1, 4, 1, 5};         // 有初值的全局变量
int total;                              // 没有初值的全局变量，C 规定它从 0 开始

int sum(const int *v, int n)
{
    int s = 0;
    for (int i = 0; i < n; i++)
        s += v[i];
    return s;
}

void print(const char *s)
{
    while (*s)
        UART = *s++;
}

int main(void)
{
    total = sum(table, N);
    print(text);
    UART = '0' + total / 10;
    UART = '0' + total % 10;
    UART = '\n';
    return total;
}
