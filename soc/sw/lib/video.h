// video.h —— 显示控制器：320 × 240，每个像素一个字节，查调色板得到颜色。硬件要带 HAS_VIDEO=1
#pragma once
#include "lib.h"

#define VIDEO_CTRL        REG32(VIDEO_BASE + 0x00)             // 读写 | 第 0 位 EN：开始显示；第 1 位 IE：每次进入垂直消隐就中断
#define VIDEO_FRAME       REG32(VIDEO_BASE + 0x04)             // 读写 | 画面的起点，64 的倍数；下一次进入垂直消隐时换上
#define VIDEO_STATUS      REG32(VIDEO_BASE + 0x08)             // 写 1 清零 | 第 0 位 VBLANK（只读），第 1 位 IP，第 2 位 LATE，第 31 – 16 位帧数（只读）
#define VIDEO_PALETTE(i)  REG32(VIDEO_BASE + 0x400 + 4 * (i))  // 只写 | 第 i 号颜色，0xRRGGBB
#define VIDEO_VBLANK      1u
#define VIDEO_IP          2u
#define VIDEO_LATE        4u

#define WIDTH   320
#define HEIGHT  240
typedef uint8_t frame_t[HEIGHT][WIDTH];                        // 一幅画面，76800 个字节
#define FRAME_BUFFER  __attribute__((aligned(64)))             // 声明画面时加上它

// 处理器写的像素先停在 write-back 的 D-cache 里，显示控制器读的是内存。画完了要调用它，屏幕上才看得见
static inline void video_flush(void)
{
#ifdef __riscv_zifencei
    __asm__ volatile("fence.i" : : : "memory");
#endif
}

static inline void     video_start(const void *frame)  { VIDEO_FRAME = (uint32_t)frame; VIDEO_STATUS = VIDEO_IP | VIDEO_LATE; VIDEO_CTRL = 1; }
static inline void     video_show(const void *frame)   { VIDEO_FRAME = (uint32_t)frame; }
static inline uint32_t video_frames(void)              { return VIDEO_STATUS >> 16; }
static inline void     video_wait(void)                // 等到下一次进入垂直消隐
{
    VIDEO_STATUS = VIDEO_IP;
    while (!(VIDEO_STATUS & VIDEO_IP)) { }
}
