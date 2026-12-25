// 等串口空闲：状态寄存器的第 5 位变成 1 才能发下一个字节。同一段代码写两遍，只差一个词
enum { STATUS = 0x10000005, READY = 0x20 };

void wait_plain(void)
{
    while (!(*(unsigned char *)STATUS & READY))
        ;
}

void wait_volatile(void)
{
    while (!(*(volatile unsigned char *)STATUS & READY))
        ;
}
