// sd.h —— 存储卡，接在 SPI 的 0 号片选上
#pragma once
#include "g1.h"

const char *sd_start(void);                             // 认卡。返回 0 = 好了，不然是一句话：哪里不对
const char *sd_read(uint32_t sector, uint8_t *to);      // 读一个 512 字节的扇区
