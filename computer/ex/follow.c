// 练习 follow：跟我来。机器亮灯、发声，你照着按；对了，它就在后面再添一个。
//
// 规格
//   信号  四个方向各是一个信号，灯和声音一起开、一起关（表已经写好，在下面）
//   一轮  机器先把次序放一遍：每个信号 80 – 500 毫秒，两个信号之间灯和声音都停一下
//         然后轮到玩的人：板子上的方向键、键盘的方向键都行。每按一下，120 毫秒之内用同一个信号答应一声
//         全部按对，下一轮：原来的次序不变，后面随机添一个
//   按错  屏幕上出现 GAME OVER，还有一行 score N，N 是完整跟上了几轮，十进制
//         按 A 键，或者键盘上随便哪个键，重新开始一局，从一个信号开始
//   随机  每一局的次序都不同。机器里没有随机数，可是人按键的时刻谁也说不准
#include "g1.h"

static const struct { uint8_t button, led; uint16_t key, hz; } SIGNAL[4] = {
    {BTN_UP,    LED_RED,                        KEY_UP,    330},
    {BTN_DOWN,  LED_GREEN,                      KEY_DOWN,  440},
    {BTN_LEFT,  LED_BLUE,                       KEY_LEFT,  554},
    {BTN_RIGHT, LED_RED | LED_GREEN | LED_BLUE, KEY_RIGHT, 659},
};

int main(void)
{
    screen_reset();
    put_text(2, 34, COLOR(0, 15), "FOLLOW ME");

    // 在这里写你的游戏。现在它只会亮一下灯
    GPIO_OUT = SIGNAL[0].led;
    beep(SIGNAL[0].hz);
    wait_ms(200);
    beep(0);
    GPIO_OUT = 0;
    for (;;) { }
}
