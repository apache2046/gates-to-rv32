// fat.h —— 从 FAT16 的存储卡上读文件（练习 fat）。写成和机器无关的 C：同一份程序先在你的电脑上查，再搬到 G1 上跑
#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef int (*sector_reader)(uint32_t sector, uint8_t *to);        // 读一个 512 字节的扇区，返回 0 = 好了
enum { FAT_NONE = -1, FAT_NO_ROOM = -2, FAT_BROKEN = -3 };

int fat_open(sector_reader read);                                   // 认卡：0 = 是 FAT16，FAT_NONE = 不是，FAT_BROKEN = 扇区读不出来
int fat_list(void (*each)(const char *name, uint32_t size));        // 根目录里的文件，按次序一个一个报，返回一共几个
int fat_load(const char *name, uint8_t *to, uint32_t room);         // 把一个文件读到 to，最多 room 个字节，返回它的长度

#ifdef __cplusplus
}
#endif
