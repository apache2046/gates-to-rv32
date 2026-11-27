// 练习 15.1：补全 dump()，把一段存储器按“偏移: 字节 字节 …”的格式打印出来，每行 8 个字节。
//     make run-ex_hex        正确时输出和 sw/ex_hex.expect 一字不差
#include "soc.h"

static const uint8_t table[] = {0x52, 0x56, 0x33, 0x32, 0x49, 0x00, 0xff, 0x80, 0x7f, 0x10, 0x01};

static void dump(const uint8_t *p, uint32_t n)
{
    // TODO：每行先打印这一行第一个字节的偏移（它是这段数据里的第几个字节，用 uart_hex），再打印冒号，
    //       然后是最多 8 个字节，每个字节两位十六进制、前面一个空格。
    (void)p;
    (void)n;
}

int main(void)
{
    dump(table, sizeof table);
    return 0;
}
