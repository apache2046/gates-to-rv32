// 往串口写 Hi。地址是对的，程序却少了一个词
#define UART (*(unsigned char *)0x10000000)

int main(void)
{
    UART = 'H';
    UART = 'i';
    UART = '\n';
    return 0;
}
