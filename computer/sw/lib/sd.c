// 存储卡，SPI 模式：卡和处理器之间只有四根线，一次读一个 512 字节的扇区。
// 命令是 6 个字节：01 加 6 位编号，4 个字节的参数（高位在前），CRC。卡想好了才回答，没想好之前一直送 ff。
#include "sd.h"
#include "spi.h"

static uint8_t command(int number, uint32_t arg, uint8_t crc)       // 返回第一个不是 ff 的字节；第 7 位是 1 表示没有回答
{
    spi_swap(0xff);
    spi_swap((uint8_t)(0x40 | number));
    for (int i = 24; i >= 0; i -= 8)
        spi_swap((uint8_t)(arg >> i));
    spi_swap(crc);                                                  // 只有头两条命令查 CRC，以后随便给
    uint8_t r = 0xff;
    for (int i = 0; i < 10 && r & 0x80; i++)
        r = spi_swap(0xff);
    return r;
}

static uint8_t tail(uint8_t *extra)                                 // 有些回答后面还跟着 4 个字节，返回其中第一个
{
    uint8_t first = 0;
    for (int i = 0; i < 4; i++) {
        const uint8_t v = spi_swap(0xff);
        if (i == 0)
            first = v;
        if (extra)
            extra[i] = v;
    }
    return first;
}

static void release(void)
{
    SPI_CS = 0;
    spi_swap(0xff);                                                 // 再给 8 个时钟，卡才会放开数据线
}

static int by_byte;                                                 // 老的小卡用字节地址，2 GB 以上的用扇区号

const char *sd_start(void)                                          // 返回 0 = 好了；不然返回哪里不对
{
    SPI_CTRL = ID_CLK_HZ / 800000;                                  // 认卡的时候时钟不许超过 400 kHz
    SPI_CS = 0;
    for (int i = 0; i < 10; i++)                                    // 上电以后先空走至少 74 个时钟，片选是高的
        spi_swap(0xff);
    SPI_CS = 1;
    uint8_t r = 0xff, echo[4];
    for (int i = 0; i < 10 && r != 1; i++)
        r = command(0, 0, 0x95);                                    // CMD0：回到最初的状态，用 SPI 说话
    if (r != 1) {
        release();
        return "no card";
    }
    const int v2 = command(8, 0x1aa, 0x87) == 1;                    // CMD8：问它是不是第二版，顺便让它把 aa 念回来
    if (v2) {
        tail(echo);
        if (echo[3] != 0xaa) {
            release();
            return "card does not echo";
        }
    }
    const uint32_t t0 = MTIME_LO;                                   // ACMD41：开始初始化，一直问到它说好了，最多一秒
    do {
        if (MTIME_LO - t0 > ID_TIME_HZ) {
            release();
            return "card stays busy";
        }
        command(55, 0, 0xff);
        r = command(41, v2 ? 0x40000000 : 0, 0xff);
    } while (r == 1);
    if (r) {
        release();
        return "card refuses";
    }
    by_byte = 1;
    if (v2 && command(58, 0, 0xff) == 0 && tail(0) & 0x40)          // CMD58：读 OCR，第 30 位说明它用扇区号
        by_byte = 0;
    if (by_byte)
        command(16, 512, 0xff);                                     // 一次读写 512 个字节
    release();
    SPI_CTRL = 1;                                                   // 时钟 ÷ 4
    return 0;
}

const char *sd_read(uint32_t sector, uint8_t *to)
{
    SPI_CS = 1;
    const char *why = 0;
    if (command(17, by_byte ? sector << 9 : sector, 0xff))
        why = "card refuses to read";
    else {
        uint8_t r = 0xff;
        for (uint32_t i = 0; i < 100000 && r == 0xff; i++)          // 数据前面有一个 fe
            r = spi_swap(0xff);
        if (r != 0xfe)
            why = "no data";
        else {
            for (int i = 0; i < 512; i++)
                to[i] = spi_swap(0xff);
            spi_swap(0xff);                                         // 两个字节的 CRC，不看
            spi_swap(0xff);
        }
    }
    release();
    return why;
}
