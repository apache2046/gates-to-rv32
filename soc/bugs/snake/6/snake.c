// 一份有错的贪吃蛇。先只看验收报告，说出错在哪一块，再来看代码。
#include "gfx.h"
#include "serial.h"
#include "snake.h"

// ───────────────────────── 规则 ─────────────────────────
static uint8_t  grid[ROWS][COLS] __attribute__((aligned(4)));   // 每一格是什么
static uint16_t body[1024];                     // 蛇身，环形，每节是 y × 64 + x
static uint32_t head, len, score, rng = SEED;
static int      dir, alive, running;
static int      queue[2], queued;               // 按了还没有用上的方向键

enum { RIGHT, DOWN, LEFT, UP };                                   // 相反的两个差 2
static const int8_t DX[] = {1, 0, -1, 0}, DY[] = {0, 1, 0, -1};
#define AT(c)  grid[(c) / 64][(c) % 64]

static void place_food(void)
{
    uint32_t x, y;
    do {
        rng ^= rng << 13, rng ^= rng >> 17, rng ^= rng << 5;
        x = 1 + rng % (COLS - 2);
        y = TOP + 1 + (rng >> 16) % (ROWS - TOP - 2);
    } while (grid[y][x] != C_BACK);
    grid[y][x] = C_FOOD;
}

static void new_game(void)
{
    for (int y = 0; y < ROWS; y++)
        for (int x = 0; x < COLS; x++) {
            const int edge = y == TOP || y == ROWS - 1 || x == 0 || x == COLS - 1;
            grid[y][x] = y >= TOP && edge ? C_WALL : C_BACK;
        }
    len = 4, head = 3, score = 0, dir = RIGHT, alive = 1, running = 0, queued = 0;
    for (uint32_t i = 0; i < len; i++) {        // body[head] 是头，往回数是身子
        body[i] = (uint16_t)(START_Y * 64 + START_X - 3 + i);
        AT(body[i]) = i == head ? C_HEAD : C_BODY;
    }
    place_food();
}

static void press(int c)
{
    static const char NAME[] = "dsaw";          // 次序同 RIGHT … UP
    if (c == 'r' && !alive)
        new_game();
    for (int d = 0; d < 4 && alive; d++)
        if (c == NAME[d] && queued < 2 && (running || d != LEFT)) {
            queue[queued++] = d;
            running = 1;
        }
}

static void step(void)                                            // 走一格
{
    while (queued) {
        const int d = queue[0];
        queue[0] = queue[1], queued--;
        if ((d ^ dir) & 1) {                    // 只有拐弯算数，别的扔掉
            dir = d;
            break;
        }
    }
    const uint32_t from = body[head % 1024], tail = body[(head - len + 1) % 1024];
    const uint32_t to = from + (uint32_t)(DY[dir] * 64 + DX[dir]);
    const uint8_t there = AT(to);
    // 尾巴正好在这一步让开，走进去不算撞
    if (there == C_WALL || (there == C_BODY && to != tail)) {
        alive = running = 0;
        return;
    }
    if (there != C_FOOD)
        AT(tail) = C_BACK;
    AT(from) = C_BODY;
    AT(to) = C_HEAD;
    body[++head % 1024] = (uint16_t)to;
    if (there == C_FOOD) {
        len++, score += 10;
        place_food();
    }
}

// ───────────────────────── 画面 ─────────────────────────
static frame_t  frame[2] FRAME_BUFFER;
static uint8_t  drawn[2][ROWS][COLS] __attribute__((aligned(4))); // 每块上画着什么
static uint32_t drawn_score[2] = {~0u, ~0u};
static int      drawn_alive[2];

static void draw_cell(frame_t f, int x, int y, uint8_t what)
{
    gfx_rect(f, x * CELL, y * CELL, CELL, CELL, C_BACK);
    if (what == C_WALL)
        gfx_rect(f, x * CELL, y * CELL, CELL, CELL, what);
    else if (what != C_BACK)                    // 蛇和食物留一个像素的缝
        gfx_rect(f, x * CELL + 1, y * CELL + 1, CELL - 1, CELL - 1, what);
}

static void draw(int b)                         // 把第 b 块补成现在的样子
{
    for (int y = TOP; y < ROWS; y++)
        for (int x = 0; x < COLS; x += 4)       // 四格四格地比，多数时候都一样
            if (*(uint32_t *)&grid[y][x] != *(uint32_t *)&drawn[b][y][x])
                for (int i = x; i < x + 4; i++)
                    if (grid[y][i] != drawn[b][y][i])
                        draw_cell(frame[b], i, y, drawn[b][y][i] = grid[y][i]);
    if (score != drawn_score[b] || alive != drawn_alive[b]) {
        char text[] = "SCORE 0000";
        gfx_number(text + 6, score, 4);
        gfx_rect(frame[b], 0, 0, WIDTH, TOP * CELL, C_BACK);
        gfx_text(frame[b], 4, 1, text, C_TEXT, 2);
        if (!alive)
            gfx_text(frame[b], 160, 1, "GAME OVER", C_FOOD, 2);
        drawn_score[b] = score, drawn_alive[b] = alive;
    }
}

// ───────────────────────── 主循环：一帧一圈 ─────────────────────────
int main(void)
{
    for (int i = 0; i <= C_TEXT; i++)
        VIDEO_PALETTE(i) = COLORS[i];
    serial_init(0, 3);
    irq_on();
    new_game();
    for (int b = 0; b < 2; b++) {
        gfx_rect(frame[b], 0, 0, WIDTH, HEIGHT, C_BACK);  // drawn 一开始也是 0
        draw(b);
    }
    video_flush();
    video_start(frame[0]);
    for (int back = 0, tick = 0;; ) {
        GPIO_OUT = 0;
        video_wait();                           // 换下来的那一块可以动了
        GPIO_OUT = 1;
        for (int c; (c = serial_read()) >= 0; ) {
            if (!running)
                tick = 0;                       // 从开始走的那个键算起
            press(c);
        }
        if (running && ++tick == EVERY) {
            tick = 0;
            step();
        }
        delay(100000);
        gfx_rect(frame[back], 0, 0, WIDTH, HEIGHT, C_BACK);
        __builtin_memset(drawn[back], C_BACK, sizeof drawn[back]);
        draw(back);
        video_flush();
        video_show(frame[back]);
    }
}
