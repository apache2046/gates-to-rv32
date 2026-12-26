// 贪吃蛇：方向键、板子上的五个键都行。吃到心形长一截，走得更快；撞墙、撞自己就结束。
//
// 屏幕就是数据结构：前面那一格是什么，去读字符内存，不另外记一张地图。蛇身子的次序才需要自己记，一个首尾相接的数组。
#include "g1.h"

enum { ROWS = 25, COLS = 80, MAX = 1024 };                      // 蛇最长 1023 节
enum { WALL = 0x1f, HEAD = 1, BODY = 5, HEART = 3 };            // 字库里 0 – 31 号是图形
enum { UP, DOWN, RIGHT, LEFT };

static uint8_t row[MAX], col[MAX];                              // 每一节在哪里；head、tail 是头和尾的位置
static int head, tail, dir, score, best;
static uint32_t seed;

static uint8_t at(int r, int c)
{
    return (uint8_t)REG32(TERM_BASE + 4 * (uint32_t)((r << 6) + (r << 4) + c));
}

static uint32_t next_random(void)
{
    seed ^= seed << 13, seed ^= seed >> 17, seed ^= seed << 5;
    return seed;
}

static void put_number(int r, int c, uint8_t color, int v)      // 四位，前面补 0
{
    char s[5] = {'0', '0', '0', '0', 0};
    for (int i = 3; i >= 0; i--, v /= 10)
        s[i] = (char)('0' + v % 10);
    put_text(r, c, color, s);
}

static void put_heart(void)                                     // 随便找一个空格子
{
    int r, c;
    do {
        r = 2 + (int)(next_random() >> 8 & 31);
        c = 1 + (int)(next_random() >> 8 & 127);
    } while (r > ROWS - 2 || c > COLS - 2 || at(r, c) != ' ');
    put_cell(r, c, COLOR(0, 9), HEART);
}

static void play_field(void)
{
    screen_reset();
    put_text(0, 2, 0x0f, "SNAKE");
    put_text(0, 20, 0x07, "score");
    put_text(0, 34, 0x07, "best");
    put_text(0, 54, 0x08, "arrows or buttons");
    for (int c = 0; c < COLS; c++) {
        put_cell(1, c, COLOR(0, 3), WALL);
        put_cell(ROWS - 1, c, COLOR(0, 3), WALL);
    }
    for (int r = 1; r < ROWS; r++) {
        put_cell(r, 0, COLOR(0, 3), WALL);
        put_cell(r, COLS - 1, COLOR(0, 3), WALL);
    }
    put_number(0, 26, 0x0b, score);
    put_number(0, 39, 0x0b, best);
}

static void turn(int d)                                         // 不能掉头
{
    if ((d ^ 1) != dir)
        dir = d;
}

static void read_controls(void)
{
    const uint32_t b = GPIO_IN;
    int k;
    while ((k = key()) >= 0)
        switch (k) {
        case KEY_UP:    turn(UP);    break;
        case KEY_DOWN:  turn(DOWN);  break;
        case KEY_RIGHT: turn(RIGHT); break;
        case KEY_LEFT:  turn(LEFT);  break;
        }
    if (b & BTN_UP)    turn(UP);
    if (b & BTN_DOWN)  turn(DOWN);
    if (b & BTN_RIGHT) turn(RIGHT);
    if (b & BTN_LEFT)  turn(LEFT);
}

static int wait_key(void)
{
    while (GPIO_IN & 31) { }                                    // 先等手松开
    for (;;) {
        const int k = key();
        if (k >= 0)
            return k;
        if (GPIO_IN & BTN_A)
            return ' ';
        next_random();                                          // 人按键的时刻谁也说不准：最好的随机数
    }
}

static void game(void)
{
    score = 0;
    play_field();
    head = 3, tail = 0, dir = RIGHT;
    for (int i = 0; i <= 3; i++) {
        row[i] = 12, col[i] = (uint8_t)(20 + i);
        put_cell(12, 20 + i, COLOR(0, i == 3 ? 10 : 2), i == 3 ? HEAD : BODY);
    }
    put_cell(12, 30, COLOR(0, 9), HEART);                       // 第一颗就在正前方
    uint32_t t = MTIME_LO;
    uint32_t pace = ID_TIME_HZ / 1000 * 130;                    // 一步多久，开始时 130 毫秒
    for (;;) {
        while (MTIME_LO - t < pace)
            read_controls();
        t += pace;
        beep(0);
        GPIO_OUT = 0;
        int r = row[head], c = col[head];
        put_cell(r, c, COLOR(0, 2), BODY);
        r += (dir == DOWN) - (dir == UP);
        c += (dir == RIGHT) - (dir == LEFT);
        const uint8_t ahead = at(r, c);
        if (ahead != HEART) {                                   // 没有吃到：尾巴收一格。先收再看，咬自己的尾巴尖不算撞
            put_cell(row[tail], col[tail], 0x07, ' ');
            tail = (tail + 1) & (MAX - 1);
        }
        if (ahead != HEART && at(r, c) != ' ')
            return;
        head = (head + 1) & (MAX - 1);
        row[head] = (uint8_t)r, col[head] = (uint8_t)c;
        put_cell(r, c, COLOR(0, 10), HEAD);
        if (ahead == HEART) {
            score++;
            put_number(0, 26, 0x0b, score);
            put_heart();
            beep(880);
            GPIO_OUT = LED_GREEN;
            pace -= pace >> 5;                                  // 每次快 3%
        }
    }
}

int main(void)
{
    seed = MTIME_LO | 1;
    for (;;) {
        game();
        GPIO_OUT = LED_RED;
        for (uint32_t hz = 440; hz > 100; hz -= hz >> 2) {
            beep(hz);
            wait_ms(120);
        }
        beep(0);
        GPIO_OUT = 0;
        if (score > best) {
            best = score;
            put_number(0, 39, 0x0b, best);
        }
        put_text(11, 34, COLOR(1, 15), "             ");
        put_text(12, 34, COLOR(1, 15), "  GAME OVER  ");
        put_text(13, 34, COLOR(1, 15), "             ");
        put_text(15, 27, 0x07, "any key: again   q: quit");
        if (wait_key() == 'q')
            break;
    }
    uart_puts("\033c");
    FINISHER = 0x7777;
    for (;;) { }
}
