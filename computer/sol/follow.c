// 参考答案：跟我来。
#include "g1.h"

static const struct { uint8_t button, led; uint16_t key, hz; } SIGNAL[4] = {
    {BTN_UP,    LED_RED,                        KEY_UP,    330},
    {BTN_DOWN,  LED_GREEN,                      KEY_DOWN,  440},
    {BTN_LEFT,  LED_BLUE,                       KEY_LEFT,  554},
    {BTN_RIGHT, LED_RED | LED_GREEN | LED_BLUE, KEY_RIGHT, 659},
};
enum { MAX = 100 };
static uint8_t song[MAX];
static uint32_t seed;

static uint32_t next_random(void)
{
    seed ^= seed << 13, seed ^= seed >> 17, seed ^= seed << 5;
    return seed;
}

// 十进制，前面没有 0
static void number(int row, int col, uint8_t color, int v)
{
    char s[8], *p = s + sizeof s;
    *--p = 0;
    do *--p = (char)('0' + v % 10); while (v /= 10);
    put_text(row, col, color, p);
}

static void show(int i, uint32_t ms)
{
    GPIO_OUT = SIGNAL[i].led;
    beep(SIGNAL[i].hz);
    wait_ms(ms);
    beep(0);
    GPIO_OUT = 0;
}

// 等一个方向；4 = A，或者别的键
static int wait_press(void)
{
    static uint32_t before;             // 上次看的时候，哪些键是按着的
    for (;;) {
        seed += MTIME_LO | 1;           // 什么时候按，机器事先不知道
        const uint32_t now = GPIO_IN & 31;
        const uint32_t fresh = now & ~before;     // 只认新按下的：一直按着不能算两次
        const int k = key();
        before = now;
        for (int i = 0; i < 4; i++)
            if (fresh & SIGNAL[i].button || k == SIGNAL[i].key)
                return i;
        if (fresh & BTN_A || k >= 0)
            return 4;
    }
}

// 返回跟上了几轮
static int game(void)
{
    for (int n = 0; n < MAX; n++) {
        song[n] = next_random() >> 11 & 3;
        number(4, 41, COLOR(0, 11), n + 1);
        wait_ms(300);
        const uint32_t ms = n < 8 ? 200 - 12 * (uint32_t)n : 104;
        for (int i = 0; i <= n; i++) {
            show(song[i], ms);
            wait_ms(60);
        }
        for (int i = 0; i <= n; i++) {
            int k;
            while ((k = wait_press()) == 4) { }
            show(k, 100);
            if (k != song[i])
                return n;
        }
    }
    return MAX;
}

int main(void)
{
    seed = MTIME_LO | 1;
    for (;;) {
        screen_reset();
        put_text(2, 34, COLOR(0, 15), "FOLLOW ME");
        put_text(4, 35, COLOR(0, 7), "round");
        put_text(20, 27, COLOR(0, 8), "arrows or buttons");
        const int score = game();
        put_text(11, 33, COLOR(1, 15), " GAME OVER ");
        put_text(13, 34, COLOR(0, 15), "score");
        number(13, 40, COLOR(0, 15), score);
        put_text(15, 31, COLOR(0, 7), "A: play again");
        wait_press();
    }
}
