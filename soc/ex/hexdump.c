// 练习 hexdump：补全 dump()，把一段存储器按“偏移: 字节 字节 …”打印出来，每行 8 个字节：
//     00000000: 52 56 33 32 49 00 ff 80
//     00000008: 7f 10 01
#include "lib.h"

static const uint8_t table[] = {0x52, 0x56, 0x33, 0x32, 0x49, 0x00, 0xff, 0x80, 0x7f, 0x10, 0x01};

static void dump(const uint8_t *p, uint32_t n)
{
    // TODO：每行先打印这一行第一个字节的偏移（它是这段数据里的第几个字节，8 位十六进制），再打印冒号，
    //       然后是最多 8 个字节，每个字节前面一个空格、两位十六进制；最后换行。
    (void)p;
    (void)n;
}

int main(void)
{
    dump(table, sizeof table);
    dump(table, 8);                         // 正好一行：后面不许多出一个空行
    return 0;
}
