// 和 flash 说话：读 ID，用命令读一段，再从窗口读同一段，量一量各要多少个周期。
#include "spi.h"

static uint32_t t0;
static void start(void)          { t0 = cycles(); }
static uint32_t stop(void)       { return cycles() - t0; }

int main(void)
{
    static char text[64];
    static uint32_t ram[16];
    uint32_t sum = 0, same = 1;

    spi_init(0);                                        // SCK = 时钟 ÷ 2
    printf("JEDEC ID %06x\n", flash_id());

    flash_read(0, text, 39);                            // 文件的第一行，连换行一共 39 个字节
    printf("command: %s", text);
    printf("window:  ");
    for (int i = 0; FLASH[i] != '\n'; i++)
        uart_putc((char)FLASH[i]);
    uart_putc('\n');

    static uint32_t block[16];
    start();
    flash_read(256, block, 64);
    printf("16 words by command      %5u cycles\n", stop());
    const volatile uint32_t *w = (const volatile uint32_t *)(FLASH_BASE + 256);
    start();
    for (int i = 0; i < 16; i++)
        same &= w[i] == block[i];
    printf("16 words through window  %5u cycles, %s\n", stop(), same ? "same data" : "DIFFERENT");
    start();
    for (int i = 15; i >= 0; i--)
        sum += w[i];
    printf("the same, backwards      %5u cycles\n", stop());
    start();
    for (int i = 0; i < 16; i++)
        sum += ((volatile uint32_t *)ram)[i];
    printf("16 words from RAM        %5u cycles\n", stop());
    return same && sum ? 0 : 1;
}
