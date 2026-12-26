// flash.h —— 擦写 flash（读它只要读 FLASH_BASE 起的窗口）
#pragma once
#include "g1.h"

uint32_t qspi_id(void);                                            // 它是谁：W25Q128JV-IQ 是 ef4018
void qspi_erase(uint32_t addr);                                    // 擦掉 addr 所在的 4 KiB 扇区
void qspi_write(uint32_t addr, const uint8_t *from, uint32_t n);   // 只能把 1 写成 0，所以写之前先擦
