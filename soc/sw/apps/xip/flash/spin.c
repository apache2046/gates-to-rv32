// 这一份单独编译，链接到 flash 窗口里的 0x20020000，不进 RAM
#define SPIN_ATTR __attribute__((section(".text.first")))
#define SPIN spin
#include "../spin.h"
