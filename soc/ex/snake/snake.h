// 贪吃蛇的规格里定死的数。验收程序照这些数来看画面，改了就对不上了
#pragma once
#include <stdint.h>

#define CELL    8                       // 一格 8 × 8 个像素，整个画面 40 × 30 格
#define COLS    40
#define ROWS    30
#define TOP     2                       // 第 0、1 行归你：写分数，写什么都行。场地从第 2 行开始，最外面一圈是墙
#define EVERY   5                       // 每 5 帧走一格
#define START_X 20                      // 开局：蛇头在这一格，朝右，身子在它左边，连头一共 4 节
#define START_Y 24
#define SEED    11u                     // 随机数的种子。上电时用它，按 r 重来的时候不重置

// 每一格正中间那个像素（格子里第 4 行第 4 列，从 0 数）的颜色。格子的其余部分怎么画随你
enum { C_BACK, C_WALL, C_BODY, C_HEAD, C_FOOD, C_TEXT };
static const uint32_t COLORS[] = {0x101820, 0x607080, 0x40c060, 0xf0d040, 0xe04030, 0xffffff};
