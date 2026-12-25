// SPI 和 flash 的驱动，轮询。SPI 是对等交换：每发出去一个字节，一定收回来一个。
#include "spi.h"

void spi_init(uint32_t div)
{
    SPI_CS = 0;
    SPI_CTRL = div & 0xff;
}

uint8_t spi_swap(uint8_t out)
{
    uint32_t in;
    SPI_DATA = out;
    do in = SPI_DATA; while (in & SPI_NONE);
    return (uint8_t)in;
}

// 两头同时进行：有地方就塞进去下一个，有回来的就取走。只塞不取的话，收满 8 个硬件就停下来等了
void spi_transfer(const void *out, void *in, uint32_t n)
{
    const uint8_t *from = out;
    uint8_t *to = in;
    uint32_t sent = 0, got = 0;
    while (got < n) {
        if (sent < n && (SPI_STATUS & SPI_ROOM)) {
            SPI_DATA = from ? from[sent] : 0;
            sent++;
        }
        const uint32_t v = SPI_DATA;
        if (!(v & SPI_NONE)) {
            if (to)
                to[got] = (uint8_t)v;
            got++;
        }
    }
}

// ───────────────────────── flash ─────────────────────────
static void command(uint8_t op, uint32_t addr, int with_addr)      // 选中，送命令（和 3 个字节的地址，高位在前）；不放开
{
    SPI_CS = 1;
    spi_swap(op);
    if (with_addr) {
        spi_swap((uint8_t)(addr >> 16));
        spi_swap((uint8_t)(addr >> 8));
        spi_swap((uint8_t)addr);
    }
}

uint32_t flash_id(void)
{
    uint8_t id[3];
    command(0x9f, 0, 0);
    spi_transfer(0, id, 3);
    SPI_CS = 0;
    return (uint32_t)id[0] << 16 | (uint32_t)id[1] << 8 | id[2];
}

void flash_read(uint32_t addr, void *to, uint32_t n)
{
    command(0x03, addr, 1);
    spi_transfer(0, to, n);
    SPI_CS = 0;
}

static void start_write(uint8_t op, uint32_t addr)                  // 每次写、擦之前都要先说一声“允许”
{
    command(0x06, 0, 0);
    SPI_CS = 0;
    command(op, addr, 1);
}

static void finish_write(void)                                      // 放开片选才真的开始；然后一直问，直到它忙完
{
    SPI_CS = 0;
    command(0x05, 0, 0);
    while (spi_swap(0) & 1) { }
    SPI_CS = 0;
}

void flash_erase(uint32_t addr)
{
    start_write(0x20, addr);
    finish_write();
}

void flash_write(uint32_t addr, const void *from, uint32_t n)
{
    const uint8_t *p = from;
    while (n) {                                                     // 一条命令不能跨过 256 个字节的页
        uint32_t k = 256 - (addr & 255);
        if (k > n)
            k = n;
        start_write(0x02, addr);
        spi_transfer(p, 0, k);
        finish_write();
        addr += k, p += k, n -= k;
    }
}
