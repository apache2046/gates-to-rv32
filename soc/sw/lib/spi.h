// spi.h —— SPI 主设备，和接在它 0 号片选上的 flash。硬件要带 HAS_SPI=1
#pragma once
#include "lib.h"

#define SPI_DATA    REG32(SPI_BASE + 0x00)   // 读写 | 写：排进要发的一个字节；读：取走收到的一个字节，第 31 位为 1 表示没有
#define SPI_STATUS  REG32(SPI_BASE + 0x04)   // 只读 | 第 0 位 BUSY，第 1 位 ROOM，第 7 – 4 位：收到了几个没有取
#define SPI_CTRL    REG32(SPI_BASE + 0x08)   // 读写 | 第 7 – 0 位 DIV：SCK = 时钟 ÷ (2 × (DIV + 1))；第 8 位 IE：换完了就中断
#define SPI_CS      REG32(SPI_BASE + 0x0c)   // 读写 | 第 i 位写 1 选中第 i 个设备；0 号是 flash
#define SPI_WIN     REG32(SPI_BASE + 0x10)   // 读写 | flash 窗口用的命令字节（第 7 – 0 位），地址之后空几个字节（第 9 – 8 位）
#define SPI_BUSY    0x01u
#define SPI_ROOM    0x02u
#define SPI_NONE    0x80000000u

// flash 窗口：从这个地址起读，就是读 flash 的内容，不用管 SPI
#define FLASH       ((const volatile uint8_t *)FLASH_BASE)

void     spi_init(uint32_t div);                                    // SCK = 时钟 ÷ (2 × (div + 1))
uint8_t  spi_swap(uint8_t out);                                     // 发一个字节，拿回一个字节
void     spi_transfer(const void *out, void *in, uint32_t n);       // 连着换 n 个；out 或 in 可以是 NULL

uint32_t flash_id(void);                                            // 0xef4018 = 厂商 ef，类型 40，容量 2^0x18 个字节
void     flash_read(uint32_t addr, void *to, uint32_t n);           // 用命令读；窗口见上面的 FLASH
void     flash_erase(uint32_t addr);                                // 擦掉 addr 所在的 4 KiB 扇区，变成全 ff
void     flash_write(uint32_t addr, const void *from, uint32_t n);  // 只能把 1 写成 0，所以写之前先擦
