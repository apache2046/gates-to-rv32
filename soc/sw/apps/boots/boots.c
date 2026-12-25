// 数一数这块板子上电过几次，数字记在 flash 里，断电也不丢。
// 写 flash 只能把 1 变成 0，所以每次上电在后面添一个 0x00，不用擦；一个扇区 4096 个字节全用完了，才擦一次。
#include "spi.h"

#define LOG     0x80000u                                // 记在这个扇区
#define SECTOR  4096u

int main(void)
{
    static const uint8_t mark = 0;
    uint32_t n = 0;

    spi_init(0);
    while (n < SECTOR && FLASH[LOG + n] != 0xff)        // 有几个字节不是 ff，就上电过几次
        n++;
    if (n == SECTOR) {
        flash_erase(LOG);
        n = 0;
    }
    flash_write(LOG + n, &mark, 1);
    printf("power-on number %u\n", n + 1);
    return FLASH[LOG + n] != 0;
}
