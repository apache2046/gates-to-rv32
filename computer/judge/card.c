// card.c —— 从存储卡装程序：列出根目录，敲文件名，读进来，烧进 flash 的 10 号，运行。读文件的那一半是你写的 fat.c。
#include "fat.h"
#include "flash.h"
#include "sd.h"

enum { SLOT_HERE = 10 };
static uint8_t *const TO = (uint8_t *)(PSRAM_BASE + PSRAM_BYTES / 2);        // 文件先读到 PSRAM 的后一半

static int read_sector(uint32_t n, uint8_t *to) { return sd_read(n, to) != 0; }
static void show(const char *name, uint32_t size) { printf("  %s  %u\n", name, (unsigned)size); }

static int install(uint32_t bytes)                                           // 读进来的是一个程序：烧进 flash，运行
{
    if (bytes < 16 || *(uint32_t *)(void *)TO != IMAGE_MAGIC)
        return 0;
    for (uint32_t a = 0; a < bytes; a += 4096) {
        uint8_t page[256];
        qspi_erase(SLOT(SLOT_HERE) + a);
        for (uint32_t b = a; b < bytes && b < a + 4096; b += 256) {
            for (int i = 0; i < 256; i++)                                    // 先搬到自己这边：写的时候，那组线要让给 flash
                page[i] = TO[b + (uint32_t)i];
            qspi_write(SLOT(SLOT_HERE) + b, page, 256);
        }
    }
    ROM_RUN(SLOT_HERE);
    return 1;
}

int main(void)
{
    char line[40];
    uart_puts("\033cPROGRAMS ON THE CARD\n");
    const char *why = sd_start();
    if (!why && fat_open(read_sector))
        why = "no FAT16 file system";
    if (why) {
        printf("SD: %s\n", why);
        for (;;) { }
    }
    fat_list(show);
    for (;;) {
        uart_puts("run which? ");
        read_line(line, sizeof line);
        const int n = fat_load(line, TO, PSRAM_BYTES / 4);
        if (n < 0)
            uart_puts(n == FAT_NONE ? "no such file\n" : n == FAT_NO_ROOM ? "too big\n" : "cannot read it\n");
        else if (!install((uint32_t)n))
            uart_puts("not a program\n");
    }
}
