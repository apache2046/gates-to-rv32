// 擦写 flash。读它不用这个文件，直接读 0x2000_0000 起的窗口。
//
// 写命令走 qspi_mem.sv 的“原样交换”：往 0x2800_0000 写一个字，八个 4 位依次放到四根线上，同时收回八个 4 位；
// 写到 0x2800_0004 是同一回事，做完放开片选。flash 的单线命令只用 IO0（我们发）和 IO1（它发），IO2、IO3 要一直是 1。
// 所以一个字正好传一个字节：每个 4 位是 1 1 x b，b 是这个字节里的一位，高位先走。
//
// 变体 C 有个麻烦：程序自己也住在同一组线上的 PSRAM 里，发到一半的时候去取一条指令，片选就放开了，命令作废。
// 所以真正交换的那个小循环，连同它要发的东西，都搬到 0x4000_0000 的片上 RAM 里去。变体 F 没有这个问题，也没有那块 RAM。
#include "flash.h"

extern const uint32_t raw_loop[], raw_loop_end[];       // 在 raw.S 里
static uint32_t local[260];                             // 变体 F：要发的东西放在这里

static uint32_t spread(uint8_t b)                       // 一个字节 → 八个 4 位。字里地址低的字节先走，每个字节高 4 位先走
{
    uint32_t w = 0;
    for (int i = 0; i < 8; i++)
        w |= (uint32_t)(0xc | (b >> (7 - i) & 1)) << ((i & ~1) * 4 + (i & 1 ? 0 : 4));
    return w;
}

static uint8_t gather(uint32_t w)                       // 收回来的在每个 4 位的第 1 位（IO1）
{
    uint8_t b = 0;
    for (int i = 0; i < 8; i++)
        b = (uint8_t)(b << 1 | (w >> ((i & ~1) * 4 + (i & 1 ? 0 : 4) + 1) & 1));
    return b;
}

// 选中，换 n 个字节，放开。head 是命令和地址，body 是后面的数据（可以是 0，那就送 0），返回最后一个收到的字节
static uint8_t exchange(const uint8_t *head, int nh, const uint8_t *body, int nb)
{
    static int ready;
    const int moved = ID_FEATURES & FEATURE_SYS;
    uint32_t *const loop = (uint32_t *)0x40000000, *const buf = moved ? loop + 16 : local;
    if (moved && !ready) {
        for (int i = 0; raw_loop + i < raw_loop_end; i++)
            loop[i] = raw_loop[i];
        sync_code();
        ready = 1;
    }
    int n = 0;
    for (int i = 0; i < nh; i++)
        buf[n++] = spread(head[i]);
    for (int i = 0; i < nb; i++)
        buf[n++] = spread(body ? body[i] : 0);
    ((void (*)(uint32_t *, int, uint32_t))(moved ? loop : raw_loop))(buf, n, FLASH_RAW);
    return gather(buf[n - 1]);
}

static void start(uint8_t op, uint32_t addr, const uint8_t *body, int n)
{
    const uint8_t enable = 0x06, head[4] = {op, (uint8_t)(addr >> 16), (uint8_t)(addr >> 8), (uint8_t)addr};
    exchange(&enable, 1, 0, 0);                         // 每次擦、写之前都要先说一声“允许”
    exchange(head, 4, body, n);
    const uint8_t status = 0x05;
    while (exchange(&status, 1, 0, 1) & 1) { }          // 一直问，直到它忙完
}

uint32_t qspi_id(void)                                  // 厂商、种类、容量，三个字节。exchange 只留最后一个，所以问三次
{
    const uint8_t op = 0x9f;
    uint32_t id = 0;
    for (int n = 1; n <= 3; n++)
        id = id << 8 | exchange(&op, 1, 0, n);
    return id;
}

void qspi_erase(uint32_t addr)
{
    start(0x20, addr, 0, 0);                            // 4 KiB 的一个扇区，变成全 ff
}

void qspi_write(uint32_t addr, const uint8_t *from, uint32_t n)
{
    while (n) {                                         // 一条命令不能跨过 256 个字节的页
        uint32_t k = 256 - (addr & 255);
        if (k > n)
            k = n;
        start(0x02, addr, from, (int)k);
        addr += k, from += k, n -= k;
    }
}
